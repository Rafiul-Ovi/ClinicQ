import pytest

from app.errors import ConflictError, NotFoundError, ValidationError
from app.patients import PatientService


@pytest.fixture
def svc(db):
    return PatientService(db)


def test_register_returns_patient_with_id(svc):
    p = svc.register("Rahim Uddin", "01712345678", 34)
    assert p == {"id": 1, "name": "Rahim Uddin", "phone": "01712345678", "age": 34}


@pytest.mark.parametrize(
    "name,phone,age",
    [
        ("", "01712345678", 20),
        ("   ", "01712345678", 20),
        ("Karim", "12345", 20),
        ("Karim", "01712345678", -1),
        ("Karim", "01712345678", 121),
        ("Karim", "01712345678", "twenty"),
        ("Karim", "01712345678", True),
    ],
)
def test_register_rejects_invalid_input(svc, name, phone, age):
    with pytest.raises(ValidationError):
        svc.register(name, phone, age)


def test_register_rejects_duplicate_phone(svc):
    svc.register("A", "01712345678", 30)
    with pytest.raises(ConflictError):
        svc.register("B", "01712345678", 31)


def test_get_unknown_patient_raises(svc):
    with pytest.raises(NotFoundError):
        svc.get(999)


def test_search_is_case_insensitive_partial_match(svc):
    svc.register("Rahim Uddin", "01712345678", 34)
    svc.register("Karima Begum", "01812345678", 61)
    assert [p["name"] for p in svc.search("rah")] == ["Rahim Uddin"]
    assert len(svc.search("i")) == 2


def test_update_phone(svc):
    p = svc.register("A", "01712345678", 30)
    updated = svc.update_phone(p["id"], "01999999999")
    assert updated["phone"] == "01999999999"


def test_update_phone_validates_and_checks_existence(svc):
    p = svc.register("A", "01712345678", 30)
    with pytest.raises(ValidationError):
        svc.update_phone(p["id"], "bad")
    with pytest.raises(NotFoundError):
        svc.update_phone(42, "01999999999")


def test_delete_removes_patient(svc):
    p = svc.register("A", "01712345678", 30)
    svc.delete(p["id"])
    with pytest.raises(NotFoundError):
        svc.get(p["id"])
