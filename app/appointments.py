"""Appointment module - Factory pattern for appointment types.

AppointmentFactory maps a string kind to an AppointmentType object that knows
its own duration and fee multiplier. New kinds are added with register()
without touching AppointmentService (Open/Closed Principle).
"""
from datetime import datetime, timedelta

from .config import SLOT_MINUTES
from .errors import ConflictError, NotFoundError, ValidationError


class AppointmentType:
    name = "base"
    duration_minutes = SLOT_MINUTES
    fee_multiplier = 1.0


class Consultation(AppointmentType):
    name = "consultation"
    duration_minutes = SLOT_MINUTES
    fee_multiplier = 1.0


class FollowUp(AppointmentType):
    name = "follow_up"
    duration_minutes = SLOT_MINUTES // 2
    fee_multiplier = 0.5


class Emergency(AppointmentType):
    name = "emergency"
    duration_minutes = SLOT_MINUTES * 2
    fee_multiplier = 2.0


class AppointmentFactory:
    _registry = {
        "consultation": Consultation,
        "follow_up": FollowUp,
        "emergency": Emergency,
    }

    @classmethod
    def create(cls, kind):
        try:
            return cls._registry[kind]()
        except KeyError:
            raise ValidationError(
                f"unknown appointment type '{kind}'; choose from {sorted(cls._registry)}"
            )

    @classmethod
    def register(cls, kind, type_cls):
        cls._registry[kind] = type_cls


class AppointmentService:
    def __init__(self, db, patients, doctors, bus=None):
        self.db, self.patients, self.doctors, self.bus = db, patients, doctors, bus
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS appointments(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   patient_id INTEGER NOT NULL,
                   doctor_id INTEGER NOT NULL,
                   kind TEXT NOT NULL,
                   start TEXT NOT NULL,
                   end TEXT NOT NULL,
                   fee REAL NOT NULL,
                   status TEXT NOT NULL DEFAULT 'BOOKED')"""
        )

    def book(self, patient_id, doctor_id, start, kind="consultation"):
        patient = self.patients.get(patient_id)
        doctor = self.doctors.get(doctor_id)
        atype = AppointmentFactory.create(kind)
        end = start + timedelta(minutes=atype.duration_minutes)

        day_open = start.replace(hour=doctor["start_hour"], minute=0, second=0, microsecond=0)
        day_close = day_open.replace(hour=0) + timedelta(hours=doctor["end_hour"])
        if start < day_open or end > day_close:
            raise ValidationError("appointment is outside the doctor's working hours")

        clash = self.db.query_one(
            """SELECT id FROM appointments
               WHERE doctor_id=? AND status='BOOKED' AND start < ? AND end > ?""",
            (doctor_id, end.isoformat(), start.isoformat()),
        )
        if clash:
            raise ConflictError("doctor already has an appointment in that time range")

        cur = self.db.execute(
            "INSERT INTO appointments(patient_id, doctor_id, kind, start, end, fee) "
            "VALUES (?,?,?,?,?,?)",
            (patient_id, doctor_id, kind, start.isoformat(), end.isoformat(),
             doctor["fee"] * atype.fee_multiplier),
        )
        appt = self.get(cur.lastrowid)
        self._publish("appointment.booked", appt, patient, doctor)
        return appt

    def get(self, appointment_id):
        row = self.db.query_one("SELECT * FROM appointments WHERE id=?", (appointment_id,))
        if row is None:
            raise NotFoundError(f"appointment {appointment_id} not found")
        return row

    def cancel(self, appointment_id):
        appt = self._require_booked(appointment_id, "cancelled")
        self.db.execute("UPDATE appointments SET status='CANCELLED' WHERE id=?", (appointment_id,))
        appt = self.get(appointment_id)
        self._publish(
            "appointment.cancelled", appt,
            self.patients.get(appt["patient_id"]), self.doctors.get(appt["doctor_id"]),
        )
        return appt

    def complete(self, appointment_id):
        self._require_booked(appointment_id, "completed")
        self.db.execute("UPDATE appointments SET status='COMPLETED' WHERE id=?", (appointment_id,))
        return self.get(appointment_id)

    def list_for_doctor(self, doctor_id, day):
        prefix = day.isoformat()
        return self.db.query_all(
            "SELECT * FROM appointments WHERE doctor_id=? AND start LIKE ? ORDER BY start",
            (doctor_id, prefix + "%"),
        )

    # ---- helpers ----
    def _require_booked(self, appointment_id, verb):
        appt = self.get(appointment_id)
        if appt["status"] != "BOOKED":
            raise ConflictError(f"only BOOKED appointments can be {verb} (is {appt['status']})")
        return appt

    def _publish(self, topic, appt, patient, doctor):
        if self.bus is not None:
            self.bus.publish(topic, {
                "appointment_id": appt["id"],
                "patient_name": patient["name"],
                "patient_phone": patient["phone"],
                "doctor_name": doctor["name"],
                "start": appt["start"],
            })
