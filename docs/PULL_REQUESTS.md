# Pull request log

> Replace the review wording below with the actual comments from your reviewer (teammate/friend/instructor) on GitHub, and link each PR.

| PR | Branch | Outcome | Notes |
|---|---|---|---|
| #1 | `feature/patients` | Accepted | Reviewer approved: validation tests cover edge cases |
| #2 | `feature/doctors` | **Changes requested, then accepted** | See below |
| #3 | `feature/notifications` | Accepted | Observer pattern; failure isolation test praised |
| #4 | `feature/appointments` | Accepted after **merge-conflict resolution** | Conflict in `app/config.py` - see `GIT_WORKFLOW.md` |
| #5 | `feature/billing` | Accepted | Strategy + Adapter, gateway mocked |
| #6 | `feature/api-swagger` | Accepted | New tool: Swagger/OpenAPI |
| #7 | `feature/ci-github-actions` | Accepted | Coverage gate 85% |
| #8 | `feature/sms-direct` | **Rejected (closed, not merged)** | See below |

## PR #2 - revised
Review comment: *"`DoctorService.add` accepts a fee of 0, negative or a string, and working hours like 17-9. Please add tests first, then validate."*
Revision: commit `test: cover fee and working-hours validation` (red) followed by `fix: validate fee and working hours` (green). Approved afterwards.

## PR #8 - rejected
Review comments: (1) API key hard-coded in source - must come from an environment variable; (2) bypasses the `EventBus`, duplicating the `SmsNotifier` Observer; (3) no timeout, no tests; (4) phone/text placed in the URL unescaped.
Decision: closed without merging. The existing `SmsNotifier` + injectable `sms_client` already covers the need; a real provider only needs a new client class with a `send()` method.
The branch `feature/sms-direct` is kept as evidence.
