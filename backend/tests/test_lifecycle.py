import pytest

from backend.app.errors import ApiError
from backend.app.services.lifecycle import can_transition, ensure_transition
from contracts.enums import IncidentStatus as S


def test_normal_path_is_allowed():
    assert can_transition(S.DETECTED, S.DIAGNOSED)
    assert can_transition(S.DIAGNOSED, S.RECOVERING)
    assert can_transition(S.RECOVERING, S.RESOLVED)


def test_cannot_skip_diagnosis():
    assert not can_transition(S.DETECTED, S.RESOLVED)
    assert not can_transition(S.DETECTED, S.RECOVERING)


def test_finished_incidents_cannot_change():
    for final in (S.RESOLVED, S.ESCALATED):
        for target in S:
            assert not can_transition(final, target)


def test_ensure_transition_raises_409():
    with pytest.raises(ApiError) as info:
        ensure_transition(S.DETECTED, S.RESOLVED)
    assert info.value.status_code == 409
    assert info.value.code == "illegal_transition"
