"""Notification module - Observer pattern.

EventBus is the Subject. Services publish domain events; any number of
observers (SMS, audit log, ...) subscribe without the publisher knowing them.
"""
import logging

log = logging.getLogger(__name__)


class EventBus:
    def __init__(self):
        self._subscribers = {}

    def subscribe(self, topic, observer):
        self._subscribers.setdefault(topic, []).append(observer)

    def unsubscribe(self, topic, observer):
        if observer in self._subscribers.get(topic, []):
            self._subscribers[topic].remove(observer)

    def publish(self, topic, payload):
        for observer in list(self._subscribers.get(topic, [])):
            try:
                observer.update(topic, payload)
            except Exception:  # one broken observer must not break booking
                log.exception("observer %r failed on %s", observer, topic)


class ConsoleSmsClient:
    """Default SMS client: logs instead of sending (safe for dev/demo).
    Swap in a real provider client with the same send() signature."""

    def send(self, phone, text):
        log.info("SMS to %s: %s", phone, text)
        return True


class SmsNotifier:
    TEMPLATES = {
        "appointment.booked": "Hi {patient_name}, your appointment with "
        "Dr. {doctor_name} is confirmed for {start}.",
        "appointment.cancelled": "Hi {patient_name}, your appointment with "
        "Dr. {doctor_name} on {start} was cancelled.",
    }

    def __init__(self, sms_client):
        self.sms_client = sms_client

    def update(self, topic, payload):
        template = self.TEMPLATES.get(topic)
        if template:
            self.sms_client.send(payload["patient_phone"], template.format(**payload))


class AuditLogObserver:
    def __init__(self):
        self.entries = []

    def update(self, topic, payload):
        self.entries.append((topic, dict(payload)))
