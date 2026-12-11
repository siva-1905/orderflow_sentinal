from pathlib import Path

from detection.ml import matcher_shadow
from detection.ml.matcher import Case, FixMatcher, PastFix, case_text
from detection.ml.matcher_eval import run_report


def case(ftype, service, evidence, category="api_error"):
    return Case(ftype, service, category, evidence)


def fix(ftype, service, action, evidence, source="INC-0001"):
    return PastFix(ftype, service, action, source, case_text(case(ftype, service, evidence)))


GATEWAY = ["2026-12-01T10:00:05+00:00 provisioning: HTTP 504 gateway timeout (status=504, latency=30000 ms)"]


def library():
    return FixMatcher([
        fix("gateway_timeout", "provisioning", "retry", GATEWAY, "INC-0001"),
        fix("validation_reject", "oms", "resubmit",
            ["2026-12-01T10:02:00+00:00 oms: HTTP 422 validation rejected (status=422, latency=210 ms)"], "INC-0002"),
    ])


def test_similar_incident_on_another_service_gets_the_past_fix():
    hit = library().suggest(case("gateway_timeout", "oms", [GATEWAY[0].replace("provisioning", "oms")]))
    assert hit and hit[0].action_type == "retry"
    assert hit[0].source_incident_id == "INC-0001"
    assert hit[0].exact_key is False


def test_exact_key_is_flagged_because_the_backend_already_covers_it():
    hit = library().suggest(case("gateway_timeout", "provisioning", GATEWAY))
    assert hit and hit[0].exact_key is True


def test_nothing_similar_gives_no_suggestion():
    unrelated = case("rate_limited", "crm", ["crm: HTTP 429 rate limited (status=429, latency=90 ms)"])
    assert library().suggest(unrelated) == []


def test_payment_uncertain_is_never_matched():
    m = FixMatcher([fix("payment_uncertain", "payment", "retry", ["payment timed out"])])
    assert m.fixes == []
    assert m.suggest(case("payment_uncertain", "payment", ["payment timed out"])) == []


def test_payment_service_is_only_matched_to_payment_fixes():
    m = FixMatcher([fix("gateway_timeout", "provisioning", "retry", GATEWAY)])
    other = case("gateway_timeout", "payment", [GATEWAY[0].replace("provisioning", "payment")])
    assert m.suggest(other) == []


def test_empty_library_gives_no_suggestion():
    assert FixMatcher([]).suggest(case("gateway_timeout", "oms", GATEWAY)) == []


def test_offline_report_states_that_it_is_simulated_and_assumed():
    report = run_report()
    assert "SIMULATED DATA AND ASSUMED FIXES" in report
    assert "Experiment 1" in report and "Experiment 2" in report


def test_shadow_run_skips_incidents_the_exact_lookup_covers():
    incidents = [
        {"incident_id": "INC-0001", "order_id": "ORD-1", "category": "api_error", "failure_type": "gateway_timeout",
         "failing_service": "provisioning", "status": "resolved", "evidence": GATEWAY},
        {"incident_id": "INC-0002", "order_id": "ORD-2", "category": "api_error", "failure_type": "gateway_timeout",
         "failing_service": "oms", "status": "awaiting_approval", "evidence": [GATEWAY[0].replace("provisioning", "oms")]},
        {"incident_id": "INC-0003", "order_id": "ORD-3", "category": "api_error", "failure_type": "gateway_timeout",
         "failing_service": "provisioning", "status": "detected", "evidence": GATEWAY},
    ]
    resolutions = [{"failure_type": "gateway_timeout", "failing_service": "provisioning",
                    "action_type": "retry", "notes": None, "source_incident_id": "INC-0001", "times_used": 0}]
    rows = matcher_shadow.shadow_rows(incidents, resolutions)
    assert [r["incident_id"] for r in rows] == ["INC-0002"]   # INC-0003 is covered by the exact lookup
    assert rows[0]["suggestion"]["action_type"] == "retry"
    assert rows[0]["suggestion"]["from_incident"] == "INC-0001"


def test_shadow_module_never_writes_to_the_backend():
    source = Path(matcher_shadow.__file__).read_text(encoding="utf-8")
    for call in (".post(", ".put(", ".patch(", ".delete("):
        assert call not in source