from backend.app.services.payment_policy import automation_unlocked, threshold
from contracts.enums import RiskLevel


def test_low_needs_one_human_resolution():
    assert not automation_unlocked(RiskLevel.LOW, 0)
    assert automation_unlocked(RiskLevel.LOW, 1)


def test_medium_needs_three_human_resolutions():
    assert not automation_unlocked(RiskLevel.MEDIUM, 2)
    assert automation_unlocked(RiskLevel.MEDIUM, 3)


def test_high_is_never_automatic():
    assert threshold(RiskLevel.HIGH) is None
    assert not automation_unlocked(RiskLevel.HIGH, 100)


def test_undiagnosed_is_never_automatic():
    assert not automation_unlocked(None, 100)


def test_threshold_can_be_changed_by_setting(monkeypatch):
    monkeypatch.setenv("PAYMENT_MEDIUM_THRESHOLD", "4")
    assert threshold(RiskLevel.MEDIUM) == 4
    assert not automation_unlocked(RiskLevel.MEDIUM, 3)