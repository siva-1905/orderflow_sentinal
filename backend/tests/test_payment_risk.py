from backend.app.services.payment_risk import classify_payment_risk_from_events as classify
from contracts.enums import RiskLevel


def ev(minute, service="payment", status=504, message=None, retry=0):
    return {
        "service": service,
        "status_code": status,
        "error_message": message,
        "retry_count": retry,
        "timestamp": f"2026-12-06T10:{minute:02d}:00+00:00",
    }


def test_first_failure_is_low():
    assert classify([ev(1)])[0] == RiskLevel.LOW


def test_no_failed_payment_is_low():
    assert classify([ev(1, status=200)])[0] == RiskLevel.LOW


def test_second_failure_is_medium():
    assert classify([ev(1), ev(5)])[0] == RiskLevel.MEDIUM


def test_pending_wording_is_medium():
    assert classify([ev(1, message="Payment pending at gateway")])[0] == RiskLevel.MEDIUM


def test_retry_already_sent_is_medium():
    assert classify([ev(1, retry=1)])[0] == RiskLevel.MEDIUM


def test_third_failure_is_high():
    assert classify([ev(1), ev(5), ev(9)])[0] == RiskLevel.HIGH


def test_duplicate_wording_is_high():
    assert classify([ev(1, message="possible DUPLICATE charge")])[0] == RiskLevel.HIGH


def test_order_that_moved_on_is_high():
    events = [ev(1), ev(2, service="provisioning", status=200)]
    assert classify(events)[0] == RiskLevel.HIGH


def test_reasons_are_returned():
    assert classify([ev(1), ev(5)])[1] == ["second payment failure on this order"]