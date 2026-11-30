from enum import Enum


class Service(str, Enum):
    CRM = "crm"
    OMS = "oms"
    INVENTORY = "inventory"
    PAYMENT = "payment"
    PROVISIONING = "provisioning"


class FailureCategory(str, Enum):
    API_ERROR = "api_error"
    ORDER_DELAY = "order_delay"
    ORDER_REJECTION = "order_rejection"


class FailureType(str, Enum):
    GATEWAY_TIMEOUT = "gateway_timeout"
    REQUEST_TIMEOUT = "request_timeout"
    SERVER_ERROR = "server_error"
    RATE_LIMITED = "rate_limited"
    AUTH_ERROR = "auth_error"
    SCHEMA_MISMATCH = "schema_mismatch"
    MALFORMED_RESPONSE = "malformed_response"
    PAYMENT_UNCERTAIN = "payment_uncertain"
    SLA_DELAY = "sla_delay"
    MISSING_EVENT = "missing_event"
    VALIDATION_REJECT = "validation_reject"
    BUSINESS_REJECT = "business_reject"
    DUPLICATE_CONFLICT = "duplicate_conflict"


class IncidentStatus(str, Enum):
    DETECTED = "detected"
    DIAGNOSED = "diagnosed"
    AWAITING_APPROVAL = "awaiting_approval"
    RECOVERING = "recovering"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecoveryAction(str, Enum):
    RETRY = "retry"
    FALLBACK_ROUTE = "fallback_route"
    RESUBMIT = "resubmit"
    ESCALATE = "escalate"


class RecoveryResult(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
