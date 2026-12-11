"""The demo scenarios in simulator/scenarios.py must produce the incident each one promises.

If a threshold in detection/rules.py changes (for example the SLA limit), this test
shows which scenario stops working, before it fails in front of the mentor.
"""
import re
from datetime import datetime, timezone

import pytest

try:
    from simulator.scenarios import SCENARIOS
except ImportError as err:  # for example a blocked package on one laptop
    pytest.skip(f"simulator.scenarios could not be imported: {err}", allow_module_level=True)

from contracts.enums import FailureType, Service
from detection.detector import detect_all

EXPECTED = {
    "gateway_timeout": (FailureType.GATEWAY_TIMEOUT, Service.PROVISIONING),
    "validation_reject": (FailureType.VALIDATION_REJECT, Service.OMS),
    "uncertain_payment": (FailureType.PAYMENT_UNCERTAIN, Service.PAYMENT),
    "order_delay": (FailureType.SLA_DELAY, Service.PAYMENT),
    "request_timeout": (FailureType.REQUEST_TIMEOUT, Service.INVENTORY),
    "server_error": (FailureType.SERVER_ERROR, Service.PROVISIONING),
}


def build(name, number=1001):
    _, builder = SCENARIOS[name]
    return builder(f"ORD-{number}", number, datetime.now(timezone.utc))


@pytest.mark.parametrize("name", list(EXPECTED))
def test_scenario_produces_exactly_the_expected_incident(name):
    incidents = detect_all(build(name))
    assert len(incidents) == 1
    assert (incidents[0].failure_type, incidents[0].failing_service) == EXPECTED[name]


def test_a_new_order_gives_a_new_incident_key():
    first = detect_all(build("gateway_timeout", 1001))[0]
    second = detect_all(build("gateway_timeout", 1002))[0]
    assert first.order_id != second.order_id


def test_order_delay_is_minutes_old_not_days():
    evidence = detect_all(build("order_delay"))[0].evidence[0]
    waited = int(re.search(r"no event for (\d+) s", evidence).group(1))
    assert 120 < waited < 900