"""Typed errors. Services raise these; routes map them to responses."""


class AuthenticationFailed(Exception):
    """Login failed. Carries no detail, so the response cannot reveal why (R-SEC-01)."""


class PermissionDenied(Exception):
    """The signed-in user's role does not allow the action (R-SEC-02)."""


class ValidationFailed(Exception):
    """Input was rejected by a service. The message is safe to show the operator.

    problems lists each separate problem when a service collects several, so a
    form can show them together; it holds the message alone otherwise.
    """

    def __init__(self, message: str, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.problems = list(problems) if problems else [message]


class CaseNotFound(Exception):
    """No complaint has the requested id. Routes map this to a 404 (SC-07)."""


class DuplicateReference(Exception):
    """A complaint reference already exists (D-3). The caller can try again."""


class HolidayCalendarUnavailable(Exception):
    """The stored holiday calendar cannot be trusted for date calculations (R-DATE-02)."""


class HolidayCalendarEmpty(HolidayCalendarUnavailable):
    """The holiday table has no rows. The operator must run load-holidays."""


class HolidayCalendarIncomplete(HolidayCalendarUnavailable):
    """A year in the holiday table lacks dataset rows (SC-02). Run load-holidays."""
