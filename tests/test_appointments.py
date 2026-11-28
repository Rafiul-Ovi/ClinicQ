from datetime import date, datetime, timedelta
from unittest.mock import Mock

import pytest

from app.appointments import (
    AppointmentFactory,
    AppointmentService,
    AppointmentType,
    Consultation,
    Emergency,
    FollowUp,
)
from app.config import SLOT_MINUTES
from app.doctors import DoctorService
from app.errors import ConflictError, NotFoundError, ValidationError
from app.patients import PatientService

DAY = datetime(2026, 12, 7)


def at(hour, minute=0):
    return DAY.replace(hour=hour, minute=minute)


# ---------- Factory ----------
def test_factory_creates_each_known_type():
    assert isinstance(AppointmentFactory.create("consultation"), Consultation)
    assert isinstance(AppointmentFactory.create("follow_up"), FollowUp)
    assert isinstance(AppointmentFactory.create("emergency"), Emergency)


def test_factory_rejects_unknown_kind():
    with pytest.raises(ValidationError):
        AppointmentFactory.create("surgery")


def test_factory_is_extensible_without_modifying_service():
    class Telehealth(AppointmentType):
        name = "telehealth"
        duration_minutes = 10
        fee_multiplier = 0.8

    AppointmentFactory.register("telehealth", Telehealth)
    try:
        assert AppointmentFactory.create("telehealth").duration_minutes == 10
    finally:
        AppointmentFactory._registry.pop("telehealth")


def test_type_durations_derive_from_slot_length():
    assert Consultation().duration_minutes == SLOT_MINUTES
    assert FollowUp().duration_minutes == SLOT_MINUTES // 2
    assert Emergency().duration_minutes == SLOT_MINUTES * 2


# ---------- Service ----------
@pytest.fixture
def world(db):
    patients, doctors = PatientService(db), DoctorService(db)
    bus = Mock()
    svc = AppointmentService(db, patients, doctors, bus=bus)
    p = patients.register("Rahim Uddin", "01712345678", 34)
    d = doctors.add("Nusrat Jahan", "Cardiology", 500)
    return svc, p, d, bus


def test_book_stores_times_and_fee(world):
    svc, p, d, _ = world
    a = svc.book(p["id"], d["id"], at(10), "consultation")
    assert a["status"] == "BOOKED"
    assert a["start"] == at(10).isoformat()
    assert a["end"] == (at(10) + timedelta(minutes=SLOT_MINUTES)).isoformat()
    assert a["fee"] == 500


@pytest.mark.parametrize(
    "kind,expected", [("consultation", 500), ("follow_up", 250), ("emergency", 1000)]
)
def test_fee_depends_on_type(world, kind, expected):
    svc, p, d, _ = world
    assert svc.book(p["id"], d["id"], at(10), kind)["fee"] == expected


def test_book_unknown_patient_or_doctor(world):
    svc, p, d, _ = world
    with pytest.raises(NotFoundError):
        svc.book(99, d["id"], at(10))
    with pytest.raises(NotFoundError):
        svc.book(p["id"], 99, at(10))


def test_book_outside_working_hours(world):
    svc, p, d, _ = world
    with pytest.raises(ValidationError):
        svc.book(p["id"], d["id"], at(8))
    with pytest.raises(ValidationError):
        svc.book(p["id"], d["id"], at(16, 50))  # would end after 17:00


def test_double_booking_and_overlap_rejected(world):
    svc, p, d, _ = world
    svc.book(p["id"], d["id"], at(10))
    with pytest.raises(ConflictError):
        svc.book(p["id"], d["id"], at(10))
    with pytest.raises(ConflictError):
        svc.book(p["id"], d["id"], at(10, SLOT_MINUTES - 5))


def test_back_to_back_slots_allowed(world):
    svc, p, d, _ = world
    first = svc.book(p["id"], d["id"], at(10))
    second = svc.book(p["id"], d["id"], datetime.fromisoformat(first["end"]))
    assert second["id"] != first["id"]


def test_book_publishes_event_for_observers(world):
    svc, p, d, bus = world
    svc.book(p["id"], d["id"], at(10))
    topic, payload = bus.publish.call_args.args
    assert topic == "appointment.booked"
    assert payload["patient_phone"] == "01712345678"
    assert payload["doctor_name"] == "Nusrat Jahan"


def test_cancel_frees_slot_and_publishes(world):
    svc, p, d, bus = world
    a = svc.book(p["id"], d["id"], at(10))
    assert svc.cancel(a["id"])["status"] == "CANCELLED"
    assert bus.publish.call_args.args[0] == "appointment.cancelled"
    svc.book(p["id"], d["id"], at(10))  # slot is free again


def test_cancel_twice_conflicts(world):
    svc, p, d, _ = world
    a = svc.book(p["id"], d["id"], at(10))
    svc.cancel(a["id"])
    with pytest.raises(ConflictError):
        svc.cancel(a["id"])


def test_complete_only_from_booked(world):
    svc, p, d, _ = world
    a = svc.book(p["id"], d["id"], at(10))
    assert svc.complete(a["id"])["status"] == "COMPLETED"
    with pytest.raises(ConflictError):
        svc.complete(a["id"])


def test_get_unknown_appointment(world):
    svc, *_ = world
    with pytest.raises(NotFoundError):
        svc.get(404)


def test_list_for_doctor_by_day_sorted(world):
    svc, p, d, _ = world
    svc.book(p["id"], d["id"], at(11))
    svc.book(p["id"], d["id"], at(9))
    svc.book(p["id"], d["id"], at(9) + timedelta(days=1))
    items = svc.list_for_doctor(d["id"], date(2026, 12, 7))
    assert [i["start"] for i in items] == [at(9).isoformat(), at(11).isoformat()]


def test_service_works_without_event_bus(db):
    patients, doctors = PatientService(db), DoctorService(db)
    svc = AppointmentService(db, patients, doctors)  # bus optional
    p = patients.register("A", "01712345678", 20)
    d = doctors.add("B", "ENT", 300)
    assert svc.book(p["id"], d["id"], at(10))["status"] == "BOOKED"
