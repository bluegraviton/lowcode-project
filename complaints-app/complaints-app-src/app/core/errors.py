"""Typed errors. Services raise these; routes map them to responses."""


class AuthenticationFailed(Exception):
    """Login failed. Carries no detail, so the response cannot reveal why (R-SEC-01)."""


class PermissionDenied(Exception):
    """The signed-in user's role does not allow the action (R-SEC-02)."""


class ValidationFailed(Exception):
    """Input was rejected by a service. The message is safe to show the operator."""
