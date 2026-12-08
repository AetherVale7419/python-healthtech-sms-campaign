import unittest

from healthtech_sms import AppointmentNotification, should_notify


class NotificationDecisionTest(unittest.TestCase):
    def test_missing_phone_is_not_queued(self):
        appointment = AppointmentNotification("p-7", "", "2026-11-04 09:00", "North Clinic")
        self.assertFalse(should_notify(appointment))

    def test_complete_appointment_is_queued(self):
        appointment = AppointmentNotification("p-8", "+15550102", "2026-11-04 09:00", "North Clinic")
        self.assertTrue(should_notify(appointment))


if __name__ == "__main__":
    unittest.main()
