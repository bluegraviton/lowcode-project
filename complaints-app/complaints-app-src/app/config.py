"""All enumerations and tunables for the Complaints App.

Enumerated values are validated text (Core Spec Section 7) and are defined
here only. Code elsewhere must use these names, never string literals.
"""

# --- Roles (Core Spec Section 3) ---------------------------------------------
ROLE_HANDLER = "handler"
ROLE_COMPLIANCE = "compliance"
ROLE_LABELS = {
    ROLE_HANDLER: "Handler",
    ROLE_COMPLIANCE: "Compliance reviewer",
}
ROLES = tuple(ROLE_LABELS)

# --- Complaint lifecycle (Core Spec Section 4) -------------------------------
STATUS_LOGGED = "logged"
STATUS_INVESTIGATING = "investigating"
STATUS_PENDING_APPROVAL = "pending_approval"
STATUS_APPROVED = "approved"
STATUS_CLOSED = "closed"

# Display text for each status, in lifecycle order.
STATUS_LABELS = {
    STATUS_LOGGED: "Logged",
    STATUS_INVESTIGATING: "Investigating",
    STATUS_PENDING_APPROVAL: "Pending approval",
    STATUS_APPROVED: "Approved",
    STATUS_CLOSED: "Closed",
}
STATUSES = tuple(STATUS_LABELS)

# --- Receipt channels (Core Spec Section 7) ----------------------------------
CHANNEL_EMAIL = "email"
CHANNEL_PHONE = "phone"
CHANNEL_LETTER = "letter"
CHANNEL_IN_PERSON = "in_person"
CHANNEL_OTHER = "other"
CHANNELS = (
    CHANNEL_EMAIL,
    CHANNEL_PHONE,
    CHANNEL_LETTER,
    CHANNEL_IN_PERSON,
    CHANNEL_OTHER,
)

# --- Products and categories --------------------------------------------------
# ASSUMPTION: the Core Spec says these are "validated enumerations" but does
# not list the values. These are placeholders for the project owner to confirm.
PRODUCT_MOTOR = "motor"
PRODUCT_HOME = "home"
PRODUCT_TRAVEL = "travel"
PRODUCT_HEALTH = "health"
PRODUCT_LABELS = {
    PRODUCT_MOTOR: "Motor insurance",
    PRODUCT_HOME: "Home insurance",
    PRODUCT_TRAVEL: "Travel insurance",
    PRODUCT_HEALTH: "Health insurance",
}
PRODUCTS = tuple(PRODUCT_LABELS)

CATEGORY_SERVICE = "service_quality"
CATEGORY_CLAIMS = "claims_handling"
CATEGORY_PREMIUMS = "premiums_and_charges"
CATEGORY_POLICY_ADMIN = "policy_administration"
CATEGORY_ADVICE = "advice_and_sales"
CATEGORY_LABELS = {
    CATEGORY_SERVICE: "Service quality",
    CATEGORY_CLAIMS: "Claims handling",
    CATEGORY_PREMIUMS: "Premiums and charges",
    CATEGORY_POLICY_ADMIN: "Policy administration",
    CATEGORY_ADVICE: "Advice and sales",
}
CATEGORIES = tuple(CATEGORY_LABELS)

# --- Investigation outcome (values from Core Spec Section 7) -----------------
OUTCOME_UPHELD = "upheld"
OUTCOME_PARTIALLY_UPHELD = "partially_upheld"
OUTCOME_NOT_UPHELD = "not_upheld"
OUTCOMES = (OUTCOME_UPHELD, OUTCOME_PARTIALLY_UPHELD, OUTCOME_NOT_UPHELD)

# ASSUMPTION: Core Spec Section 7 names root_cause_category but lists no
# values. Placeholders for the project owner to confirm.
ROOT_CAUSE_PROCESS = "process_error"
ROOT_CAUSE_COMMUNICATION = "communication"
ROOT_CAUSE_SYSTEM = "system_issue"
ROOT_CAUSE_NONE_FOUND = "no_fault_found"
ROOT_CAUSES = (
    ROOT_CAUSE_PROCESS,
    ROOT_CAUSE_COMMUNICATION,
    ROOT_CAUSE_SYSTEM,
    ROOT_CAUSE_NONE_FOUND,
)

OUTCOME_LABELS = {
    OUTCOME_UPHELD: "Upheld",
    OUTCOME_PARTIALLY_UPHELD: "Partially upheld",
    OUTCOME_NOT_UPHELD: "Not upheld",
}
ROOT_CAUSE_LABELS = {
    ROOT_CAUSE_PROCESS: "Process error",
    ROOT_CAUSE_COMMUNICATION: "Communication",
    ROOT_CAUSE_SYSTEM: "System issue",
    ROOT_CAUSE_NONE_FOUND: "No fault found",
}
CURRENCY_SYMBOL = "\u20ac"  # ASSUMPTION: redress is shown in euro; the Core Spec names no currency

# --- Day-40 outcome (values from Core Spec R-CLOSE-02) ------------------------
DAY40_ANSWERED_IN_TIME = "answered_in_time"
DAY40_NOTIFIED_BEFORE_OUTCOME = "notified_before_outcome"
DAY40_BREACHED = "breached"
DAY40_OUTCOMES = (
    DAY40_ANSWERED_IN_TIME,
    DAY40_NOTIFIED_BEFORE_OUTCOME,
    DAY40_BREACHED,
)


# --- Working-day offsets (Core Spec Section 5; Section 11 V-02 to V-06) --------
ACKNOWLEDGEMENT_WORKING_DAYS = 5
PROGRESS_UPDATE_INTERVAL_WORKING_DAYS = 20
UNRESOLVED_NOTIFICATION_WORKING_DAYS = 40
FINAL_RESPONSE_WORKING_DAYS = 5
# Calendar name stored with each holiday row; must match app/deadlines/holiday_data.py.
HOLIDAY_CALENDAR_IE = "IE"


# --- Audit actions (Core Spec Section 10.2) ----------------------------------
ACTION_LOGIN_FAILED = "login_failed"
ACTION_PERMISSION_DENIED = "permission_denied"
ACTION_USER_PROVISIONED = "user_provisioned"
ACTION_COMPLAINT_CREATED = "complaint_created"
ACTION_HOLIDAYS_LOADED = "holidays_loaded"

# Reason carried by a permission_denied event when a handler asks for a case
# that is not assigned to them (SC-07, R-SEC-02).
DENIAL_NOT_ASSIGNED = "not_assigned"

# The change_details keys each action may carry. The audit service rejects any
# other key, and any value that is not a bool, an int, a short string or a
# short list of those. It checks keys, types and lengths only: it cannot tell a
# short narrative from a short code, so callers must pass codes and counts.
AUDIT_DETAIL_KEYS = {
    ACTION_LOGIN_FAILED: ("reason",),
    ACTION_PERMISSION_DENIED: ("required_roles", "actor_role", "reason"),
    ACTION_USER_PROVISIONED: ("user_id", "role"),
    ACTION_COMPLAINT_CREATED: ("reference",),
    ACTION_HOLIDAYS_LOADED: ("calendar", "inserted", "already_present"),
}
AUDIT_ACTIONS = tuple(AUDIT_DETAIL_KEYS)
AUDIT_VALUE_MAX_LENGTH = 100  # longest string an audit detail value may hold
AUDIT_LIST_MAX_ITEMS = 10  # longest list an audit detail value may hold

# --- Login (R-SEC-01) ----------------------------------------------------------
LOGIN_FAIL_UNKNOWN_EMAIL = "unknown_email"
LOGIN_FAIL_BAD_PASSWORD = "bad_password"
LOGIN_FAIL_INACTIVE = "inactive_user"
LOGIN_FAILED_MESSAGE = "Email or password is incorrect."

# Endpoints reachable without login. Everything else is denied by default.
PUBLIC_ENDPOINTS = ("auth.login", "health.health")

# Minutes without a request before a signed-in session ends (R-SEC-01).
IDLE_TIMEOUT_MINUTES = 30
PASSWORD_MIN_LENGTH = 12
EMAIL_MAX_LENGTH = 254  # used by the login form and by provisioning

# --- Milestones (Core Spec Section 5.1) ---------------------------------------
MILESTONE_ACKNOWLEDGEMENT = "acknowledgement"
MILESTONE_PROGRESS_UPDATE = "progress_update"
MILESTONE_UNRESOLVED_NOTIFICATION = "unresolved_notification"
MILESTONE_FINAL_RESPONSE = "final_response"
MILESTONE_LABELS = {
    MILESTONE_ACKNOWLEDGEMENT: "Acknowledgement",
    MILESTONE_PROGRESS_UPDATE: "Progress update",
    MILESTONE_UNRESOLVED_NOTIFICATION: "Day-40 notification",
    MILESTONE_FINAL_RESPONSE: "Final response",
}
MILESTONE_TYPES = tuple(MILESTONE_LABELS)
# Shown once a milestone is completed: "<done label> <date> - within deadline".
MILESTONE_DONE_LABELS = {
    MILESTONE_ACKNOWLEDGEMENT: "Acknowledged",
    MILESTONE_PROGRESS_UPDATE: "Progress update sent",
    MILESTONE_UNRESOLVED_NOTIFICATION: "Day-40 notification sent",
    MILESTONE_FINAL_RESPONSE: "Final response sent",
}
# What the handler should do next for an open milestone. The notification text
# follows the R-CLOSE-02 wording: still required unless the final response is
# sent by day 40.
MILESTONE_NEXT_ACTIONS = {
    MILESTONE_ACKNOWLEDGEMENT: "Send the acknowledgement.",
    MILESTONE_PROGRESS_UPDATE: "Send a progress update.",
    MILESTONE_UNRESOLVED_NOTIFICATION: (
        "Day-40 notification still required: send it unless the final response is sent by day 40."
    ),
    MILESTONE_FINAL_RESPONSE: "Send the approved final response.",
}
MILESTONE_FIRST_SEQUENCE = 1

WAIVER_NOT_APPLICABLE = "not_applicable"
WAIVER_MISSED = "missed"
WAIVER_LABELS = {
    WAIVER_NOT_APPLICABLE: "Not applicable: the final response was sent before this was due",
    WAIVER_MISSED: "Missed: this was due before the final response was sent",
}
WAIVER_REASONS = tuple(WAIVER_LABELS)

# Countdown status of one milestone (Core Spec 5.1 Display). Shown as text and colour.
COUNTDOWN_OPEN = "open"
COUNTDOWN_DUE_TODAY = "due_today"
COUNTDOWN_OVERDUE = "overdue"
COUNTDOWN_DONE_ON_TIME = "done_on_time"
COUNTDOWN_DONE_LATE = "done_late"
COUNTDOWN_WAIVED = "waived"
COUNTDOWN_STATUS_LABELS = {
    COUNTDOWN_OPEN: "Open",
    COUNTDOWN_DUE_TODAY: "Due today",
    COUNTDOWN_OVERDUE: "Overdue",
    COUNTDOWN_DONE_ON_TIME: "Done on time",
    COUNTDOWN_DONE_LATE: "Done late",
    COUNTDOWN_WAIVED: "Waived",
}

# English month names, so dates print the same on every platform and locale.
MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

# --- Correspondence (Core Spec Section 6) -------------------------------------
MESSAGE_ACKNOWLEDGEMENT = "acknowledgement"
MESSAGE_PROGRESS_UPDATE = "progress_update"
MESSAGE_UNRESOLVED_NOTIFICATION = "unresolved_notification"
MESSAGE_FINAL_RESPONSE = "final_response"
MESSAGE_TYPES = (
    MESSAGE_ACKNOWLEDGEMENT,
    MESSAGE_PROGRESS_UPDATE,
    MESSAGE_UNRESOLVED_NOTIFICATION,
    MESSAGE_FINAL_RESPONSE,
)
RECIPIENT_COMPLAINANT = "complainant"
RECIPIENT_TYPES = (RECIPIENT_COMPLAINANT,)
MESSAGE_STATUS_DRAFT = "draft"
MESSAGE_STATUS_SENT = "sent"
MESSAGE_STATUSES = (MESSAGE_STATUS_DRAFT, MESSAGE_STATUS_SENT)
TRANSPORT_LOG = "log"
TRANSPORT_EMAIL = "email"
TRANSPORTS = (TRANSPORT_LOG, TRANSPORT_EMAIL)
# Only the acknowledgement template exists in S2b; S4 adds the other three.
TEMPLATE_VERSIONS = {MESSAGE_ACKNOWLEDGEMENT: "acknowledgement-v1"}
DRAFT_STATUS_LABEL = "Draft \u2014 not sent"
DEMONSTRATION_NOTICE = "DEMONSTRATION \u2014 wording not legally reviewed"
# Financial Services and Pensions Ombudsman contact details (Core Spec V-13).
FSPO_NAME = "Financial Services and Pensions Ombudsman (FSPO)"
FSPO_ADDRESS = "Lincoln House, Lincoln Place, Dublin 2, D02 VH29"
FSPO_PHONE = "+353 1 567 7000"
FSPO_WEBSITE = "fspo.ie"

# --- Complaint intake (Core Spec Sections 5, 7; R-SEC-01, SC-03) --------------
CHANNEL_LABELS = {
    CHANNEL_EMAIL: "Email",
    CHANNEL_PHONE: "Phone",
    CHANNEL_LETTER: "Letter",
    CHANNEL_IN_PERSON: "In person",
    CHANNEL_OTHER: "Other",
}
NAME_MAX_LENGTH = 120
PHONE_MAX_LENGTH = 30
RECEIPT_NOTE_MAX_LENGTH = 500
DESCRIPTION_MAX_LENGTH = 2000
REFERENCE_PREFIX = "CMP"
REFERENCE_SEQUENCE_DIGITS = 4
TIMEZONE_LOCAL = "Europe/Dublin"  # R-DATE-02: due dates use the local date

# --- Environment variable names (values are never stored in code) -------------
ENV_SECRET_KEY = "SECRET_KEY"
ENV_DATABASE_URL = "DATABASE_URL"
ENV_COOKIE_SECURE = "SESSION_COOKIE_SECURE"


class Config:
    """Default configuration. SECRET_KEY and DATABASE_URL come from the environment."""

    TESTING = False
    PROTOTYPE_BANNER = "Prototype S2b: all data is synthetic. Do not enter real personal data."

    # R-SEC-01: session cookie settings. The Secure flag is off unless this
    # class or the SESSION_COOKIE_SECURE environment variable turns it on,
    # because local development runs over plain http. It must be on at D1.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False


class TestConfig(Config):
    """Configuration used by the automated tests."""

    __test__ = False  # not a pytest test class, despite the name
    TESTING = True
    SECRET_KEY = "test-only-key-not-a-secret"
