import pytest

from app.doctors import DoctorService
from app.errors import NotFoundError, ValidationError


@pytest.fixture
def svc(db):
    return DoctorService(db)


def test_add_doctor_defaults_working_hours(svc):
    d = svc.add("Nusrat Jahan", "Cardiology", 800)
    assert d["id"] == 1
    assert (d["start_hour"], d["end_hour"]) == (9, 17)


def test_add_requires_name_and_specialty(svc):
    with pytest.raises(ValidationError):
        svc.add("", "Cardiology", 800)
    with pytest.raises(ValidationError):
        svc.add("Dr X", " ", 800)


# Added after code review on PR #2 (reviewer: fee and hours were unchecked)
@pytest.mark.parametrize("fee", [0, -100, "free", None, True])
def test_add_rejects_non_positive_or_non_numeric_fee(svc, fee):
    with pytest.raises(ValidationError):
        svc.add("Dr X", "Cardiology", fee)


@pytest.mark.parametrize("start,end", [(17, 9), (9, 9), (-1, 10), (8, 25)])
def test_add_rejects_bad_working_hours(svc, start, end):
    with pytest.raises(ValidationError):
        svc.add("Dr X", "Cardiology", 500, start_hour=start, end_hour=end)


def test_get_unknown_doctor(svc):
    with pytest.raises(NotFoundError):
        svc.get(5)


def test_list_filters_by_specialty(svc):
    svc.add("A", "Cardiology", 800)
    svc.add("B", "Dermatology", 600)
    assert [d["name"] for d in svc.list(specialty="Dermatology")] == ["B"]
    assert len(svc.list()) == 2
