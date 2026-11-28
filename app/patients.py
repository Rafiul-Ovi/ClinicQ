"""Patient module: registration, lookup, update, delete."""
import re
import sqlite3

from .errors import ConflictError, NotFoundError, ValidationError

PHONE_RE = re.compile(r"^01\d{9}$")  # Bangladeshi mobile number, 11 digits


def _validate_phone(phone):
    if not isinstance(phone, str) or not PHONE_RE.match(phone):
        raise ValidationError("phone must be an 11-digit number starting with 01")


class PatientService:
    def __init__(self, db):
        self.db = db
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS patients(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   name TEXT NOT NULL,
                   phone TEXT NOT NULL UNIQUE,
                   age INTEGER NOT NULL)"""
        )

    def register(self, name, phone, age):
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("name is required")
        _validate_phone(phone)
        if isinstance(age, bool) or not isinstance(age, int) or not 0 <= age <= 120:
            raise ValidationError("age must be an integer between 0 and 120")
        try:
            cur = self.db.execute(
                "INSERT INTO patients(name, phone, age) VALUES (?,?,?)",
                (name.strip(), phone, age),
            )
        except sqlite3.IntegrityError:
            raise ConflictError("a patient with this phone already exists")
        return self.get(cur.lastrowid)

    def get(self, patient_id):
        row = self.db.query_one("SELECT * FROM patients WHERE id=?", (patient_id,))
        if row is None:
            raise NotFoundError(f"patient {patient_id} not found")
        return row

    def search(self, fragment):
        return self.db.query_all(
            "SELECT * FROM patients WHERE name LIKE ? ORDER BY id", (f"%{fragment}%",)
        )

    def update_phone(self, patient_id, phone):
        self.get(patient_id)
        _validate_phone(phone)
        self.db.execute("UPDATE patients SET phone=? WHERE id=?", (phone, patient_id))
        return self.get(patient_id)

    def delete(self, patient_id):
        self.get(patient_id)
        self.db.execute("DELETE FROM patients WHERE id=?", (patient_id,))
