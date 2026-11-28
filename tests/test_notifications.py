from unittest.mock import Mock

from app.notifications import (
    AuditLogObserver,
    ConsoleSmsClient,
    EventBus,
    SmsNotifier,
)

PAYLOAD = {
    "appointment_id": 1,
    "patient_name": "Rahim",
    "patient_phone": "01712345678",
    "doctor_name": "Nusrat",
    "start": "2026-12-07T10:00:00",
}


def test_subscribers_receive_published_events():
    bus = EventBus()
    obs = Mock()
    bus.subscribe("appointment.booked", obs)
    bus.publish("appointment.booked", PAYLOAD)
    obs.update.assert_called_once_with("appointment.booked", PAYLOAD)


def test_subscribers_only_get_their_topic():
    bus = EventBus()
    obs = Mock()
    bus.subscribe("appointment.booked", obs)
    bus.publish("appointment.cancelled", PAYLOAD)
    obs.update.assert_not_called()


def test_unsubscribe_stops_delivery():
    bus = EventBus()
    obs = Mock()
    bus.subscribe("t", obs)
    bus.unsubscribe("t", obs)
    bus.publish("t", {})
    obs.update.assert_not_called()


def test_failing_observer_does_not_block_others():
    bus = EventBus()
    bad, good = Mock(), Mock()
    bad.update.side_effect = RuntimeError("boom")
    bus.subscribe("t", bad)
    bus.subscribe("t", good)
    bus.publish("t", {"x": 1})
    good.update.assert_called_once_with("t", {"x": 1})


def test_sms_notifier_sends_booking_text_through_injected_client():
    client = Mock()
    SmsNotifier(client).update("appointment.booked", PAYLOAD)
    phone, text = client.send.call_args.args
    assert phone == "01712345678"
    assert "Rahim" in text and "Nusrat" in text and "2026-12-07T10:00:00" in text


def test_sms_notifier_sends_cancellation_text():
    client = Mock()
    SmsNotifier(client).update("appointment.cancelled", PAYLOAD)
    assert "cancel" in client.send.call_args.args[1].lower()


def test_sms_notifier_ignores_unknown_topics():
    client = Mock()
    SmsNotifier(client).update("something.else", PAYLOAD)
    client.send.assert_not_called()


def test_audit_log_records_events_in_order():
    log = AuditLogObserver()
    log.update("a", {"n": 1})
    log.update("b", {"n": 2})
    assert [t for t, _ in log.entries] == ["a", "b"]


def test_console_sms_client_returns_true(caplog):
    with caplog.at_level("INFO"):
        assert ConsoleSmsClient().send("01712345678", "hello") is True
    assert "01712345678" in caplog.text
