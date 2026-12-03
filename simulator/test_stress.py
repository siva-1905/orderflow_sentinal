from contracts.models import OrderEvent
from simulator.generate import build
from simulator.score import score


def test_noisy_shuffled_traffic_has_no_misses_or_false_alarms():
    raw, labels = build(20, 7, noisy=True, shuffle=True)
    result = score([OrderEvent.model_validate(e) for e in raw], labels)
    assert result["found"] == result["expected"] == 120
    assert result["false_alarms"] == []