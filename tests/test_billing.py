from datetime import datetime
from unittest.mock import Mock

import pytest

from app.appointments import AppointmentService
from app.billing import (
    BillingService,
    BkashAdapter,
    BkashSdk,
    InsuranceDiscount,
    NoDiscount,
    SeniorCitizenDiscount,
    select_strategy,
)
from app.doctors import DoctorService
from app.errors import ConflictError, NotFoundError, PaymentError, ValidationError
from app.patients import PatientService


# ---------- Strategy ----------
@pytest.mark.parametrize(
    "strategy,expected",
    [(NoDiscount(), 1000.0), (SeniorCitizenDiscount(), 800.0), (InsuranceDiscount(), 700.0)],
)
def test_strategies_apply_their_rate(strategy, expected):
    assert strategy.apply(1000) == expected


def test_select_strategy_rules():
    assert isinstance(select_strategy(30, False), NoDiscount)
    assert isinstance(select_strategy(60, False), SeniorCitizenDiscount)
    assert isinstance(select_strategy(30, True), InsuranceDiscount)
    assert isinstance(select_strategy(70, True), InsuranceDiscount)  # best single discount


# ---------- Adapter (SDK is mocked: no network in tests) ----------
def test_adapter_converts_taka_to_paisa_and_returns_txn_id():
    sdk = Mock()
    sdk.create_and_execute.return_value = {"status": "Completed", "trxID": "TX123"}
    assert BkashAdapter(sdk).charge(400.5, "INV-1") == "TX123"
    sdk.create_and_execute.assert_called_once_with(40050, "INV-1")


def test_adapter_raises_payment_error_on_declined():
    sdk = Mock()
    sdk.create_and_execute.return_value = {"status": "Failed", "message": "no balance"}
    with pytest.raises(PaymentError, match="no balance"):
        BkashAdapter(sdk).charge(100, "INV-1")


def test_adapter_wraps_network_failures():
    sdk = Mock()
    sdk.create_and_execute.side_effect = ConnectionError("timeout")
    with pytest.raises(PaymentError):
        BkashAdapter(sdk).charge(100, "INV-1")


def test_real_sdk_stub_refuses_without_credentials():
    with pytest.raises(ConnectionError):
        BkashSdk().create_and_execute(100, "x")


# ---------- BillingService (gateway mocked, DB real in-memory) ----------
@pytest.fixture
def world(db):
    patients, doctors = PatientService(db), DoctorService(db)
    appts = AppointmentService(db, patients, doctors)
    gateway = Mock()
    gateway.charge.return_value = "TX999"
    billing = BillingService(db, appts, patients, gateway)
    senior = patients.register("Old Timer", "01700000001", 65)
    young = patients.register("Young One", "01700000002", 25)
    doc = doctors.add("Dr D", "General", 1000)
    return billing, appts, gateway, senior, young, doc


def book(appts, p, d, hour):
    return appts.book(p["id"], d["id"], datetime(2026, 12, 7, hour))


def test_invoice_applies_senior_discount(world):
    billing, appts, _, senior, _, doc = world
    inv = billing.generate_invoice(book(appts, senior, doc, 10)["id"])
    assert inv["amount"] == 800.0 and inv["discount_rate"] == 0.2
    assert inv["status"] == "UNPAID"


def test_invoice_insurance_flag(world):
    billing, appts, _, _, young, doc = world
    inv = billing.generate_invoice(book(appts, young, doc, 10)["id"], has_insurance=True)
    assert inv["amount"] == 700.0


def test_invoice_for_cancelled_appointment_rejected(world):
    billing, appts, _, _, young, doc = world
    a = book(appts, young, doc, 10)
    appts.cancel(a["id"])
    with pytest.raises(ValidationError):
        billing.generate_invoice(a["id"])


def test_one_invoice_per_appointment(world):
    billing, appts, _, _, young, doc = world
    a = book(appts, young, doc, 10)
    billing.generate_invoice(a["id"])
    with pytest.raises(ConflictError):
        billing.generate_invoice(a["id"])


def test_pay_success_marks_paid_and_stores_txn(world):
    billing, appts, gateway, _, young, doc = world
    inv = billing.generate_invoice(book(appts, young, doc, 10)["id"])
    paid = billing.pay(inv["id"])
    assert (paid["status"], paid["txn_id"]) == ("PAID", "TX999")
    gateway.charge.assert_called_once_with(1000.0, f"INV-{inv['id']}")


def test_pay_failure_marks_failed_and_can_retry(world):
    billing, appts, gateway, _, young, doc = world
    inv = billing.generate_invoice(book(appts, young, doc, 10)["id"])
    gateway.charge.side_effect = PaymentError("declined")
    with pytest.raises(PaymentError):
        billing.pay(inv["id"])
    assert billing.get_invoice(inv["id"])["status"] == "FAILED"
    gateway.charge.side_effect = None
    assert billing.pay(inv["id"])["status"] == "PAID"


def test_cannot_pay_twice(world):
    billing, appts, gateway, _, young, doc = world
    inv = billing.generate_invoice(book(appts, young, doc, 10)["id"])
    billing.pay(inv["id"])
    with pytest.raises(ConflictError):
        billing.pay(inv["id"])
    assert gateway.charge.call_count == 1


def test_unknown_invoice(world):
    billing, *_ = world
    with pytest.raises(NotFoundError):
        billing.get_invoice(77)
