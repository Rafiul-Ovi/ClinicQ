"""REST API (Flask) documented with Swagger/OpenAPI via flasgger.

Interactive docs: /apidocs/    Machine-readable spec: /apispec_1.json
Each route's docstring after '---' is the OpenAPI definition for that endpoint.
"""
from datetime import datetime
from html import escape

from flasgger import Swagger
from flask import Flask, jsonify, request

from .appointments import AppointmentService
from .billing import BillingService, BkashAdapter, BkashSdk
from .db import Database
from .doctors import DoctorService
from .errors import (ClinicError, ConflictError, NotFoundError, PaymentError,
                     ValidationError)
from .notifications import AuditLogObserver, ConsoleSmsClient, EventBus, SmsNotifier
from .patients import PatientService

STATUS = {ValidationError: 400, NotFoundError: 404, ConflictError: 409, PaymentError: 402}


def _field(data, key):
    if key not in data:
        raise ValidationError(f"'{key}' is required")
    return data[key]


def create_app(db_path=":memory:", gateway=None, sms_client=None):
    app = Flask(__name__)
    Swagger(app, template={"info": {
        "title": "CliniQ API", "version": "1.0.0",
        "description": "Clinic appointments, patients, doctors and billing."}})

    db = Database(db_path)
    bus = EventBus()
    notifier = SmsNotifier(sms_client or ConsoleSmsClient())
    audit = AuditLogObserver()
    for topic in ("appointment.booked", "appointment.cancelled"):
        bus.subscribe(topic, notifier)
        bus.subscribe(topic, audit)

    patients = PatientService(db)
    doctors = DoctorService(db)
    appointments = AppointmentService(db, patients, doctors, bus=bus)
    billing = BillingService(db, appointments, patients, gateway or BkashAdapter(BkashSdk()))
    app.extensions["audit"] = audit

    @app.errorhandler(ClinicError)
    def handle_domain_error(err):
        return jsonify(error=str(err)), STATUS.get(type(err), 400)

    @app.get("/")
    def index():
        items = "".join(
            f"<li>{escape(d['name'])} - {escape(d['specialty'])}</li>" for d in doctors.list()
        )
        return (f"<html><body><h1>CliniQ</h1><ul id=\"doctor-list\">{items}</ul>"
                "<a href=\"/apidocs/\">API docs</a></body></html>")

    @app.post("/patients")
    def register_patient():
        """Register a patient
        ---
        tags: [Patients]
        parameters:
          - in: body
            name: body
            required: true
            schema:
              type: object
              required: [name, phone, age]
              properties:
                name: {type: string, example: Rahim Uddin}
                phone: {type: string, example: "01712345678"}
                age: {type: integer, example: 34}
        responses:
          201: {description: Patient created}
          400: {description: Validation error}
          409: {description: Phone already registered}
        """
        d = request.get_json(silent=True) or {}
        p = patients.register(d.get("name"), d.get("phone"), d.get("age"))
        return jsonify(p), 201

    @app.get("/patients/<int:pid>")
    def get_patient(pid):
        """Get a patient by id
        ---
        tags: [Patients]
        parameters:
          - {in: path, name: pid, type: integer, required: true}
        responses:
          200: {description: The patient}
          404: {description: Not found}
        """
        return jsonify(patients.get(pid))

    @app.post("/doctors")
    def add_doctor():
        """Add a doctor
        ---
        tags: [Doctors]
        parameters:
          - in: body
            name: body
            required: true
            schema:
              type: object
              required: [name, specialty, fee]
              properties:
                name: {type: string}
                specialty: {type: string}
                fee: {type: number}
                start_hour: {type: integer, default: 9}
                end_hour: {type: integer, default: 17}
        responses:
          201: {description: Doctor created}
          400: {description: Validation error}
        """
        d = request.get_json(silent=True) or {}
        doc = doctors.add(d.get("name"), d.get("specialty"), d.get("fee"),
                          d.get("start_hour", 9), d.get("end_hour", 17))
        return jsonify(doc), 201

    @app.get("/doctors")
    def list_doctors():
        """List doctors, optionally filtered by specialty
        ---
        tags: [Doctors]
        parameters:
          - {in: query, name: specialty, type: string, required: false}
        responses:
          200: {description: List of doctors}
        """
        return jsonify(doctors.list(request.args.get("specialty")))

    @app.post("/appointments")
    def book_appointment():
        """Book an appointment
        ---
        tags: [Appointments]
        parameters:
          - in: body
            name: body
            required: true
            schema:
              type: object
              required: [patient_id, doctor_id, start]
              properties:
                patient_id: {type: integer}
                doctor_id: {type: integer}
                start: {type: string, example: "2026-12-07T10:00:00"}
                kind:
                  type: string
                  enum: [consultation, follow_up, emergency]
                  default: consultation
        responses:
          201: {description: Appointment booked, patient notified by SMS}
          400: {description: Validation error or outside working hours}
          404: {description: Patient or doctor not found}
          409: {description: Doctor already booked in that time range}
        """
        d = request.get_json(silent=True) or {}
        try:
            start = datetime.fromisoformat(str(_field(d, "start")))
        except ValueError:
            raise ValidationError("start must be an ISO datetime, e.g. 2026-12-07T10:00:00")
        appt = appointments.book(_field(d, "patient_id"), _field(d, "doctor_id"),
                                 start, d.get("kind", "consultation"))
        return jsonify(appt), 201

    @app.get("/appointments/<int:aid>")
    def get_appointment(aid):
        """Get an appointment
        ---
        tags: [Appointments]
        parameters:
          - {in: path, name: aid, type: integer, required: true}
        responses:
          200: {description: The appointment}
          404: {description: Not found}
        """
        return jsonify(appointments.get(aid))

    @app.post("/appointments/<int:aid>/cancel")
    def cancel_appointment(aid):
        """Cancel an appointment
        ---
        tags: [Appointments]
        parameters:
          - {in: path, name: aid, type: integer, required: true}
        responses:
          200: {description: Cancelled, patient notified}
          409: {description: Not in BOOKED state}
        """
        return jsonify(appointments.cancel(aid))

    @app.post("/invoices")
    def create_invoice():
        """Generate an invoice for an appointment
        ---
        tags: [Billing]
        parameters:
          - in: body
            name: body
            required: true
            schema:
              type: object
              required: [appointment_id]
              properties:
                appointment_id: {type: integer}
                has_insurance: {type: boolean, default: false}
        responses:
          201: {description: Invoice created with discount applied}
          409: {description: Invoice already exists}
        """
        d = request.get_json(silent=True) or {}
        inv = billing.generate_invoice(_field(d, "appointment_id"), bool(d.get("has_insurance")))
        return jsonify(inv), 201

    @app.post("/invoices/<int:iid>/pay")
    def pay_invoice(iid):
        """Pay an invoice through the payment gateway
        ---
        tags: [Billing]
        parameters:
          - {in: path, name: iid, type: integer, required: true}
        responses:
          200: {description: Paid}
          402: {description: Gateway declined or unavailable}
          409: {description: Already paid}
        """
        return jsonify(billing.pay(iid))

    return app


if __name__ == "__main__":  # pragma: no cover
    create_app("cliniq.db").run(debug=True)
