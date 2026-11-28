# CliniQ - Clinic Appointment & Billing System

Course project for **CSE 3206 Software Engineering Sessional** (RUET CSE, 22 Series).
Python 3 / Flask / SQLite, documented with **Swagger (OpenAPI)**.

## Modules (6)
| Module | File | Purpose |
|---|---|---|
| Patients | `app/patients.py` | register, search, update, delete (validated, unique phone) |
| Doctors | `app/doctors.py` | profiles, specialty, fee, working hours |
| Appointments | `app/appointments.py` | booking, overlap detection, cancel/complete |
| Billing | `app/billing.py` | invoices, discounts, payment |
| Notifications | `app/notifications.py` | event bus, SMS + audit observers |
| REST API / UI | `app/api.py` | Flask routes, Swagger docs, home page |

Data is stored persistently in SQLite (`cliniq.db`).

## Design patterns
| Pattern | Category | Where | Rejected alternative |
|---|---|---|---|
| Factory (registry) | Creational | `AppointmentFactory` | `if/elif` chain on type name |
| Strategy | Behavioral | `DiscountStrategy` | Discount flags/branches inside `generate_invoice` |
| Observer | Behavioral | `EventBus` + `SmsNotifier` | Direct SMS call inside `book()` |
| Adapter | Structural | `BkashAdapter` | Calling the SDK directly from `BillingService` |

## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.api            # http://127.0.0.1:5000/  and  /apidocs/
pytest --cov=app --cov-report=term-missing
```

## Extending
* New appointment type: subclass `AppointmentType`, call `AppointmentFactory.register("name", Cls)`.
* New discount: subclass `DiscountStrategy`, add a rule in `select_strategy`.
* New notification channel: any object with `update(topic, payload)`, `bus.subscribe(...)`.
* New payment provider: implement `PaymentGateway.charge`.

## Git workflow
Branches: `feature/<module>`; Conventional-Commit messages (`feat:`, `test:`, `fix:`, `ci:`, `docs:`).
TDD: every feature branch starts with a failing `test:` commit followed by a `feat:` commit.
See `docs/GIT_WORKFLOW.md` and `docs/PULL_REQUESTS.md`.

## New tool learned: Swagger / OpenAPI (flasgger)
Every endpoint is documented in its docstring; a test asserts the generated spec contains all paths.
Open `/apidocs/` to try the API in the browser.

## AI-assistance statement
An AI assistant (Claude) was used to help generate parts of this project. See the project report.
