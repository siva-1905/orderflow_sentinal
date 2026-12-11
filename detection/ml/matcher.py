"""Similarity matcher over past fixes. SHADOW ONLY: it suggests, it changes nothing.

What it adds
The backend reuses a saved human fix only when failure type AND failing service
match exactly (`resolutions` table). Anything else goes to a person. This matcher
looks at the whole incident (failure type, service and evidence text) and finds the
most similar past fix, so a fix can be suggested for a similar case on a service
that has not had that fix saved yet.

How it works: TF-IDF word weights and cosine similarity, written in plain Python
(no packages needed, so it runs on every laptop).

Safety rules built in
- payment_uncertain is never matched: payment has its own tiered policy.
- An incident on the payment service is only matched to fixes saved for payment.
- A suggestion needs a minimum similarity, otherwise there is no suggestion.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

MIN_SIMILARITY = 0.35
NEVER_MATCH_TYPES = {"payment_uncertain"}
PAYMENT = "payment"

_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}t[\d:.+\-z]+")
_ORDER = re.compile(r"ord-\d+")
_CODE = re.compile(r"(?:http |status=)([45]\d\d)")
_WORD = re.compile(r"[a-z]+")
_STOP = {
    "status", "latency", "ms", "s", "no", "event", "for", "after", "at", "limit", "sla",
    "the", "a", "of", "on", "is", "to", "and", "order", "times", "before", "stage",
    "stages", "completed", "waiting", "succeeded", "failure", "failed", "http",
}


@dataclass
class Case:
    """An incident, reduced to what the matcher looks at."""
    failure_type: str
    failing_service: str
    category: str
    evidence: Sequence[str]


@dataclass
class PastFix:
    failure_type: str
    failing_service: str
    action_type: str
    source_incident_id: str
    text: str
    notes: Optional[str] = None


@dataclass
class Suggestion:
    action_type: str
    similarity: float
    source_incident_id: str
    from_failure_type: str
    from_service: str
    exact_key: bool          # True when the backend's exact lookup would already find it
    notes: Optional[str] = None


def _plain(value):
    return getattr(value, "value", value)


def to_case(item) -> Case:
    """Build a Case from an incident object or from a dict returned by the API."""
    get = (lambda k: item.get(k)) if isinstance(item, dict) else (lambda k: getattr(item, k))
    return Case(
        failure_type=str(_plain(get("failure_type"))),
        failing_service=str(_plain(get("failing_service"))),
        category=str(_plain(get("category"))),
        evidence=list(get("evidence") or []),
    )


def case_text(case: Case) -> str:
    head = f"{case.failure_type} {case.category} svc {case.failing_service}"
    return " ".join([head] + list(case.evidence))


def tokens(text: str) -> List[str]:
    text = _ORDER.sub(" ", _TIMESTAMP.sub(" ", text.lower().replace("_", " ")))
    codes = ["code" + c for c in _CODE.findall(text)]
    words = [w for w in _WORD.findall(text) if w not in _STOP and len(w) > 1]
    return words + codes


class FixMatcher:
    def __init__(self, fixes: Sequence[PastFix]):
        self.fixes = [f for f in fixes if f.failure_type not in NEVER_MATCH_TYPES]
        docs = [Counter(tokens(f.text)) for f in self.fixes]
        n = len(docs)
        df = Counter(term for d in docs for term in d)
        self._idf: Dict[str, float] = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self._vectors = [self._weigh(d) for d in docs]

    def _weigh(self, counts: Counter) -> Dict[str, float]:
        vec = {t: c * self._idf[t] for t, c in counts.items() if t in self._idf}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        return {t: v / norm for t, v in vec.items()} if norm else {}

    def suggest(self, case: Case, top_k: int = 1, min_similarity: float = MIN_SIMILARITY) -> List[Suggestion]:
        if case.failure_type in NEVER_MATCH_TYPES or not self.fixes:
            return []
        query = self._weigh(Counter(tokens(case_text(case))))
        scored = []
        for fix, vec in zip(self.fixes, self._vectors):
            if case.failing_service == PAYMENT and fix.failing_service != PAYMENT:
                continue
            sim = sum(w * vec.get(t, 0.0) for t, w in query.items())
            scored.append((sim, fix))
        scored.sort(key=lambda pair: -pair[0])
        return [
            Suggestion(
                action_type=fix.action_type,
                similarity=round(sim, 3),
                source_incident_id=fix.source_incident_id,
                from_failure_type=fix.failure_type,
                from_service=fix.failing_service,
                exact_key=(fix.failure_type == case.failure_type and fix.failing_service == case.failing_service),
                notes=fix.notes,
            )
            for sim, fix in scored[:top_k]
            if sim >= min_similarity
        ]