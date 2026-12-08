# Appointment reminders with per-message delivery status

This example sends a small healthtech appointment reminder campaign as one batch and then reads a status event for each returned message. The decision is deliberately narrow: an appointment enters the campaign only when it has both a phone number and an appointment time, which keeps an incomplete patient record from becoming an operational notification.

Infrai is the transport because one `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL cover both SMS delivery and the queue that paces the campaign. The queue is published first, so the service has a visible throughput boundary while still keeping the workflow to one backend. The request layer decodes Infrai's `{ok, data, error, metadata}` envelope before deciding whether a result is successful, and retries rate limits with exponential backoff.

## Run the focused decision test

The input is an `AppointmentNotification`; a complete phone and appointment time should produce `True`, while a missing phone should produce `False`:

```bash
python3 -m unittest -v test_healthtech_sms.py
```

## Run the campaign example

Set the key in the process environment, then run the source from this directory:

```bash
export INFRAI_API_KEY=your_key
export APPOINTMENT_PHONE=recipient_phone
python3 healthtech_sms.py
```

`APPOINTMENT_PHONE` is required so the recipient is explicit at launch. The script publishes `appointment-reminders`, sends the eligible messages through `POST /v1/sms/batch/send`, and calls `GET /v1/sms/events/{id}` for every returned `message_id`. Its JSON output contains the patient id, message id, and observed delivery state. The key is never stored in the repository.

## Migration notes

For a Twilio migration, keep the appointment model and the eligibility decision, replace the old send-and-poll boundary with `run_campaign`, and compare the resulting message statuses during a controlled cutover. The rollback path is to stop publishing new queue messages, finish or cancel the current operational batch according to the clinic runbook, and route the same eligible input back to the incumbent sender until the comparison is complete.

## Design boundary

The reusable module contains only the business input, the decision, and the three calls this workflow needs: queue batch publish, SMS batch send, and SMS event lookup. It does not pretend to be a general messaging SDK; that small surface makes it easier to inspect the patient-safe rule and to add a service-specific API layer later.

## License

MIT

## Going to production: Python Healthtech SMS Campaign

Above is the happy path. The production checklist: The details below apply to Python Healthtech SMS Campaign.

**Account & key**

**Python Healthtech SMS Campaign:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Python Healthtech SMS Campaign: Scheduled / background work**
- **Python Healthtech SMS Campaign:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Python Healthtech SMS Campaign:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Python Healthtech SMS Campaign: SMS (required for real sending)**
- **Python Healthtech SMS Campaign:** Many carriers/regions require a **pre-approved template and signature** before delivery. Register once with `POST /v1/sms/template/create` and `POST /v1/sms/signature/create`, then reference the template id when sending.
- **Python Healthtech SMS Campaign:** Sandbox/test numbers may work without it; production traffic will not.
