"""Errors raised by services. Controllers turn them into a flash message or a JSON error."""


class ServiceError(Exception):
    """Base class: the message is safe to show to the user."""

    status_code = 400


class ValidationError(ServiceError):
    status_code = 400


class NotFoundError(ServiceError):
    status_code = 404


class ConflictError(ServiceError):
    status_code = 409


class ForbiddenError(ServiceError):
    status_code = 403
