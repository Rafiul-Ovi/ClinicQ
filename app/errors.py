"""Domain exceptions. The API layer maps each one to an HTTP status code."""


class ClinicError(Exception):
    """Base class for all domain errors."""


class ValidationError(ClinicError):
    """Input failed validation."""


class NotFoundError(ClinicError):
    """Requested record does not exist."""


class ConflictError(ClinicError):
    """Operation conflicts with existing state (duplicate, double-booking...)."""


class PaymentError(ClinicError):
    """Payment gateway rejected or failed the charge."""
