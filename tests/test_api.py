from unittest.mock import Mock

import pytest

from app.api import create_app
from app.errors import PaymentError


@pytest.fixture
def ctx():
    gateway, sms = Mock(), Mock()
    gateway.charge.return_value = "TXAPI"
    app = create_app(":memory:", gateway=gateway, sms_client=sms)
    return app.test_client(), gateway, sms


def seed(client):
    p = client.post("/patients", json={"name": "Rahim", "phone": "01712345678", "age": 34}).get_json()
    d = client.post("/doctors", json={"name": "Nusrat", "specialty": "ENT", "fee": 600}).get_json()
    return p, d


def test_full_booking_and_payment_flow(ctx):
    client, gateway, sms = ctx
    p, d = seed(client)
    r = client.post("/appointments", json={
        "patient_id": p["id"], "doctor_id": d["id"], "start": "2026-12-07T10:00:00"})
    assert r.status_code == 201
    appt = r.get_json()
    sms.send.assert_called_once()  # Observer fired through the bus

    inv = client.post("/invoices", json={"appointment_id": appt["id"]})
    assert inv.status_code == 201 and inv.get_json()["amount"] == 600.0

    paid = client.post(f"/invoices/{inv.get_json()['id']}/pay")
    assert paid.status_code == 200 and paid.get_json()["txn_id"] == "TXAPI"


def test_cancel_endpoint_sends_sms(ctx):
    client, _, sms = ctx
    p, d = seed(client)
    a = client.post("/appointments", json={
        "patient_id": p["id"], "doctor_id": d["id"], "start": "2026-12-07T10:00:00"}).get_json()
    r = client.post(f"/appointments/{a['id']}/cancel")
    assert r.status_code == 200 and r.get_json()["status"] == "CANCELLED"
    assert sms.send.call_count == 2


def test_error_mapping(ctx):
    client, gateway, _ = ctx
    assert client.post("/patients", json={"name": ""}).status_code == 400
    assert client.get("/patients/999").status_code == 404
    p, d = seed(client)
    assert client.post("/patients", json={
        "name": "Dup", "phone": "01712345678", "age": 20}).status_code == 409
    body = {"patient_id": p["id"], "doctor_id": d["id"], "start": "2026-12-07T10:00:00"}
    client.post("/appointments", json=body)
    assert client.post("/appointments", json=body).status_code == 409
    assert client.post("/appointments", json={**body, "start": "not-a-date"}).status_code == 400

    a = client.get("/appointments/1").get_json()
    inv = client.post("/invoices", json={"appointment_id": a["id"]}).get_json()
    gateway.charge.side_effect = PaymentError("declined")
    assert client.post(f"/invoices/{inv['id']}/pay").status_code == 402


def test_doctor_listing_and_filter(ctx):
    client, _, _ = ctx
    seed(client)
    client.post("/doctors", json={"name": "B", "specialty": "Skin", "fee": 400})
    assert len(client.get("/doctors").get_json()) == 2
    assert len(client.get("/doctors?specialty=Skin").get_json()) == 1


def test_get_appointment_endpoint(ctx):
    client, _, _ = ctx
    p, d = seed(client)
    client.post("/appointments", json={
        "patient_id": p["id"], "doctor_id": d["id"], "start": "2026-12-07T10:00:00"})
    assert client.get("/appointments/1").get_json()["status"] == "BOOKED"


def test_index_page_lists_doctors(ctx):
    client, _, _ = ctx
    seed(client)
    html = client.get("/").get_data(as_text=True)
    assert 'id="doctor-list"' in html and "Nusrat" in html


# ---- Swagger / OpenAPI (the self-learned tool) ----
def test_openapi_spec_documents_every_endpoint(ctx):
    client, _, _ = ctx
    spec = client.get("/apispec_1.json").get_json()
    for path in ["/patients", "/patients/{pid}", "/doctors", "/appointments",
                 "/appointments/{aid}", "/appointments/{aid}/cancel",
                 "/invoices", "/invoices/{iid}/pay"]:
        assert path in spec["paths"], path
    assert spec["info"]["title"] == "CliniQ API"


def test_swagger_ui_is_served(ctx):
    client, _, _ = ctx
    assert client.get("/apidocs/").status_code == 200
