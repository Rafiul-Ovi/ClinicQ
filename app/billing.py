"""Billing module.

Patterns:
  * Strategy  - interchangeable discount rules (DiscountStrategy).
  * Adapter   - BkashAdapter makes a third-party SDK fit our PaymentGateway interface.
"""
from abc import ABC, abstractmethod

from .errors import ConflictError, NotFoundError, PaymentError, ValidationError


# ---------------- Strategy ----------------
class DiscountStrategy(ABC):
    rate = 0.0

    def apply(self, amount):
        return round(amount * (1 - self.rate), 2)


class NoDiscount(DiscountStrategy):
    rate = 0.0


class SeniorCitizenDiscount(DiscountStrategy):
    rate = 0.20


class InsuranceDiscount(DiscountStrategy):
    rate = 0.30


def select_strategy(age, has_insurance):
    if has_insurance:
        return InsuranceDiscount()
    if age >= 60:
        return SeniorCitizenDiscount()
    return NoDiscount()


# ---------------- Adapter ----------------
class PaymentGateway(ABC):
    """Interface our domain code depends on."""

    @abstractmethod
    def charge(self, amount, reference):
        """Charge `amount` (taka). Return a transaction id or raise PaymentError."""


class BkashSdk:
    """Stand-in for a third-party SDK with a different method name and units.
    A real integration would call the provider's HTTP API here."""

    def create_and_execute(self, amount_paisa, merchant_ref):
        raise ConnectionError("bKash credentials/network not configured")


class BkashAdapter(PaymentGateway):
    def __init__(self, sdk):
        self.sdk = sdk

    def charge(self, amount, reference):
        try:
            resp = self.sdk.create_and_execute(int(round(amount * 100)), reference)
        except Exception as exc:  # network, auth, SDK bugs -> one domain error
            raise PaymentError(f"gateway unavailable: {exc}") from exc
        if resp.get("status") != "Completed":
            raise PaymentError(resp.get("message", "payment declined"))
        return resp["trxID"]


# ---------------- Service ----------------
class BillingService:
    def __init__(self, db, appointments, patients, gateway):
        self.db, self.appointments, self.patients, self.gateway = (
            db, appointments, patients, gateway,
        )
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS invoices(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   appointment_id INTEGER NOT NULL UNIQUE,
                   amount REAL NOT NULL,
                   discount_rate REAL NOT NULL,
                   status TEXT NOT NULL DEFAULT 'UNPAID',
                   txn_id TEXT)"""
        )

    def generate_invoice(self, appointment_id, has_insurance=False):
        appt = self.appointments.get(appointment_id)
        if appt["status"] == "CANCELLED":
            raise ValidationError("cannot invoice a cancelled appointment")
        if self.db.query_one("SELECT id FROM invoices WHERE appointment_id=?", (appointment_id,)):
            raise ConflictError("invoice already exists for this appointment")
        patient = self.patients.get(appt["patient_id"])
        strategy = select_strategy(patient["age"], has_insurance)
        cur = self.db.execute(
            "INSERT INTO invoices(appointment_id, amount, discount_rate) VALUES (?,?,?)",
            (appointment_id, strategy.apply(appt["fee"]), strategy.rate),
        )
        return self.get_invoice(cur.lastrowid)

    def get_invoice(self, invoice_id):
        row = self.db.query_one("SELECT * FROM invoices WHERE id=?", (invoice_id,))
        if row is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        return row

    def pay(self, invoice_id):
        inv = self.get_invoice(invoice_id)
        if inv["status"] == "PAID":
            raise ConflictError("invoice already paid")
        try:
            txn = self.gateway.charge(inv["amount"], f"INV-{invoice_id}")
        except PaymentError:
            self.db.execute("UPDATE invoices SET status='FAILED' WHERE id=?", (invoice_id,))
            raise
        self.db.execute(
            "UPDATE invoices SET status='PAID', txn_id=? WHERE id=?", (txn, invoice_id)
        )
        return self.get_invoice(invoice_id)
