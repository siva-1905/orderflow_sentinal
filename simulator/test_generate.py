from contracts.models import OrderEvent
from simulator.generate import build


def test_counts_and_unique_ids():
    events, labels = build(rounds=1, seed=7)
    assert len(events) == 19
    assert len(labels) == 7
    assert len({e["event_id"] for e in events}) == len(events)


def test_same_seed_gives_same_output():
    assert build(1, 7) == build(1, 7)


def test_events_match_the_contract():
    events, _ = build(rounds=2, seed=7)
    for event in events:
        OrderEvent(**event)


def test_each_label_points_at_a_real_order():
    events, labels = build(rounds=1, seed=7)
    orders = {e["order_id"] for e in events}
    assert {label["order_id"] for label in labels} == orders