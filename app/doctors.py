"""Doctor module: profiles, specialties, working hours and consultation fee."""
from .errors import NotFoundError, ValidationError


class DoctorService:
    def __init__(self, db):
        self.db = db
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS doctors(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   name TEXT NOT NULL,
                   specialty TEXT NOT NULL,
                   fee REAL NOT NULL,
                   start_hour INTEGER NOT NULL,
                   end_hour INTEGER NOT NULL)"""
        )

    def add(self, name, specialty, fee, start_hour=9, end_hour=17):
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("name is required")
        if not isinstance(specialty, str) or not specialty.strip():
            raise ValidationError("specialty is required")
        if isinstance(fee, bool) or not isinstance(fee, (int, float)) or fee <= 0:
            raise ValidationError("fee must be a positive number")
        if not (0 <= start_hour < end_hour <= 24):
            raise ValidationError("working hours must satisfy 0 <= start < end <= 24")
        cur = self.db.execute(
            "INSERT INTO doctors(name, specialty, fee, start_hour, end_hour) VALUES (?,?,?,?,?)",
            (name.strip(), specialty.strip(), fee, start_hour, end_hour),
        )
        return self.get(cur.lastrowid)

    def get(self, doctor_id):
        row = self.db.query_one("SELECT * FROM doctors WHERE id=?", (doctor_id,))
        if row is None:
            raise NotFoundError(f"doctor {doctor_id} not found")
        return row

    def list(self, specialty=None):
        if specialty:
            return self.db.query_all(
                "SELECT * FROM doctors WHERE specialty=? ORDER BY id", (specialty,)
            )
        return self.db.query_all("SELECT * FROM doctors ORDER BY id")
