from datetime import datetime, timezone

from contracts.enums import Service
from contracts.models import OrderEvent
from detection.ml.baseline import LatencyBaseline
from detection.ml.shadow import compare, early_warnings, run_report
from detection.ml.simulate import make_events
from detection.rules import classify_event


def make_event(service, latency, code=200, n=1):
    return OrderEvent(
        event_id=f"EVT-{n:06d}",
        order_id="ORD-1",
        service=service,
        status_code=code,
        latency_ms=latency,
        timestamp=datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc),
    )


def fitted():
    healthy, _ = make_events(n_orders=200, fault_rate=0.0, seed=1)
    return LatencyBaseline().fit(healthy)


def test_unfitted_service_gets_no_score():
    assert LatencyBaseline().score(make_event(Service.CRM, 100)) is None


def test_normal_latency_is_not_flagged():
    assert not fitted().is_anomaly(make_event(Service.PROVISIONING, 360))


def test_much_slower_than_usual_is_flagged():
    assert fitted().is_anomaly(make_event(Service.PROVISIONING, 2800))


def test_baseline_is_per_service():
    model = fitted()
    assert not model.is_anomaly(make_event(Service.PAYMENT, 900))  # normal for payment
    assert model.is_anomaly(make_event(Service.CRM, 900))          # far too slow for crm


def test_early_warning_below_the_rules_fixed_limit():
    event = make_event(Service.PROVISIONING, 2800)  # under the 5000 ms rule
    assert classify_event(event) is None
    assert fitted().is_anomaly(event)


def test_same_seed_gives_the_same_events():
    a, _ = make_events(10, 0.2, seed=3)
    b, _ = make_events(10, 0.2, seed=3)
    assert [e.latency_ms for e in a] == [e.latency_ms for e in b]


def test_shadow_rows_report_both_systems_and_change_nothing():
    events, labels = make_events(30, 0.2, seed=5)
    rows = compare(events, fitted())
    assert len(rows) == len(events)
    assert all("rules_flag" in r and "model_flag" in r for r in rows)
    assert early_warnings(rows, labels) >= 0


def test_report_says_the_data_is_simulated():
    assert "SIMULATED DATA ONLY" in run_report(seed=7)