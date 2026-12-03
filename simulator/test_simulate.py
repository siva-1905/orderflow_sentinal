from contracts.models import OrderEvent
from simulator.score import score
from simulator.simulate import run


def as_events(raw):
    return [OrderEvent.model_validate(e) for e in raw]


def test_injected_faults_are_all_found():
    raw, labels = run(100, 0.5, 3)
    result = score(as_events(raw), labels)
    assert result["expected"] == 45
    assert result["found"] == 45
    assert result["missed"] == []
    assert result["false_alarms"] == []


def test_no_faults_means_no_alarms():
    raw, labels = run(100, 0.0, 3)
    result = score(as_events(raw), labels)
    assert result["expected"] == 0
    assert result["false_alarms"] == []


def test_same_seed_gives_same_output():
    assert run(50, 0.5, 9) == run(50, 0.5, 9)