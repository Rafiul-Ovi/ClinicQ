# Git workflow

## Branch naming
`feature/<module>` for new work (e.g. `feature/billing`), `fix/<topic>` for bug fixes, `docs/<topic>` for documentation.
`main` is always releasable; nothing is committed to it directly except merge commits made by pull requests.

## Commit messages (Conventional Commits)
`test:` failing tests (TDD red) - `feat:` implementation (green) - `fix:` review fixes - `ci:` pipeline - `docs:` documentation - `chore:` housekeeping.

## TDD rhythm in history
Every feature branch begins with a `test:` commit that fails (ImportError / assertion failures), then a `feat:` commit that makes it pass.
`git log --oneline feature/billing` shows this order.

## Merge conflict (PR #4)
`feature/notifications` (merged first, PR #3) and `feature/appointments` both edited the same line in `app/config.py`:

```
<<<<<<< HEAD
SLOT_MINUTES = 30
REMINDER_HOURS = 24
=======
SLOT_MINUTES = 20
>>>>>>> feature/appointments
```
**How it was resolved:** the appointment types derive their durations from `SLOT_MINUTES`, and the appointment tests assert those durations, so 20 minutes was kept. `REMINDER_HOURS = 24` from the notification branch was also kept, because nothing contradicts it. The resolved file was committed as the merge commit, and the full suite (57 tests) was re-run before pushing.
**Lesson:** shared constants in one file are a conflict hotspot; both branches should have agreed on `SLOT_MINUTES` before diverging.
