from contracts.models import OrderEvent
from simulator.generate import build
from simulator.score import score


def as_events(raw):
    return [OrderEvent(**e) for e in raw]


def test_detection_finds_every_labelled_fault():
    events, labels = build(rounds=1, seed=7)
    result = score(as_events(events), labels)
    assert result["expected"] == 6
    assert result["found"] == 6
    assert result["missed"] == []
    assert result["false_alarms"] == []


def test_a_missing_fault_is_reported_as_missed():
    events, labels = build(rounds=1, seed=7)
    kept = [e for e in events if e["order_id"] != "ORD-2002"]
    result = score(as_events(kept), labels)
    assert result["missed"] == ["ORD-2002"]