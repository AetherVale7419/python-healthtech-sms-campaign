"""Typed appointment notifications backed by Infrai SMS and queue calls."""

from dataclasses import dataclass
import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


@dataclass(frozen=True)
class AppointmentNotification:
    patient_id: str
    phone: str
    appointment_time: str
    clinic_name: str


@dataclass(frozen=True)
class DeliveryStatus:
    patient_id: str
    message_id: str
    state: str


def should_notify(item: AppointmentNotification) -> bool:
    """Only send a reminder when the appointment has a destination and time."""
    return bool(item.phone.strip() and item.appointment_time.strip())


class InfraiClient:
    def __init__(self, key: str, base_url: str = BASE_URL):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None,
                query: str = "", request_id: str | None = None) -> Any:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        if request_id:
            headers["Idempotency-Key"] = request_id
        payload = json.dumps(body).encode() if body is not None else None
        for attempt in range(3):
            request = Request(self.base_url + path + query, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
                if status == 429 and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                if status >= 500:
                    raise InfraiError("HTTP_ERROR", envelope, status) from error
            except URLError as error:
                raise InfraiError("TRANSPORT_ERROR", str(error), 0) from error
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            return envelope.get("data")
        raise InfraiError("RATE_LIMITED", "request retry budget exhausted", 429)

    def publish_campaign(self, queue: str, messages: list[dict[str, Any]], request_id: str) -> Any:
        return self.request("POST", "/v1/queue/publish_batch", {"queue": queue, "messages": messages}, request_id)

    def send_sms(self, messages: list[dict[str, Any]], request_id: str) -> Any:
        return self.request("POST", "/v1/sms/batch/send", {"messages": messages}, request_id)

    def sms_status(self, message_id: str) -> Any:
        return self.request("GET", f"/v1/sms/events/{message_id}")


def run_campaign(client: InfraiClient, queue: str,
                 appointments: list[AppointmentNotification]) -> list[DeliveryStatus]:
    eligible = [item for item in appointments if should_notify(item)]
    messages = [{"to": item.phone,
                 "body": f"{item.clinic_name}: appointment reminder for {item.appointment_time}"}
                for item in eligible]
    client.publish_campaign(queue, [{"payload": message} for message in messages], "campaign-appointments")
    sent = client.send_sms(messages, "campaign-appointments-sms")
    results: list[DeliveryStatus] = []
    for item, record in zip(eligible, sent or []):
        message_id = str(record["message_id"])
        event_data = client.sms_status(message_id)
        state = str(event_data.get("status", "queued")) if isinstance(event_data, dict) else "queued"
        results.append(DeliveryStatus(item.patient_id, message_id, state))
    return results


def main() -> None:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise SystemExit("INFRAI_API_KEY is required")
    phone = os.environ.get("APPOINTMENT_PHONE")
    if not phone:
        raise SystemExit("APPOINTMENT_PHONE is required")
    appointments = [AppointmentNotification("p-104", phone, "2026-11-04 09:00", "North Clinic")]
    statuses = run_campaign(InfraiClient(key), "appointment-reminders", appointments)
    print(json.dumps([status.__dict__ for status in statuses]))


if __name__ == "__main__":
    main()
