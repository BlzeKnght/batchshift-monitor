"""Compute distribution effect sizes independently of the web and storage layers."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .ingest import Batch, InputError


@dataclass(frozen=True)
class Feature:
    name: str
    kind: str
    metric: str | None
    distance: float | None
    reference_missing: float
    current_missing: float
    reasons: list[str]
    status: str


@dataclass(frozen=True)
class Comparison:
    reference_rows: int
    current_rows: int
    threshold: float
    features: list[Feature]


def as_number(value: str) -> Decimal | None:
    """Keep large integers distinct and exclude non-finite numeric tokens."""
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def ks_distance(left: list[Decimal], right: list[Decimal]) -> float:
    """Largest gap between empirical CDFs, advancing tied values together."""
    a, b = Counter(left), Counter(right)
    cumulative_a = cumulative_b = peak = 0
    for value in sorted(a.keys() | b.keys()):
        cumulative_a += a[value]
        cumulative_b += b[value]
        gap = abs(cumulative_a * len(right) - cumulative_b * len(left))
        peak = max(peak, gap)
    return peak / (len(left) * len(right))


def total_variation(left: list[str], right: list[str]) -> float:
    """Half the L1 distance over the union of category supports."""
    a, b = Counter(left), Counter(right)
    difference = sum(
        abs(a[key] * len(right) - b[key] * len(left)) for key in a.keys() | b.keys()
    )
    return difference / (2 * len(left) * len(right))


def compare_feature(
    name: str, baseline: list[str], incoming: list[str], threshold: float
) -> Feature:
    left = [value for value in baseline if value]
    right = [value for value in incoming if value]
    null_a, null_b = len(baseline) - len(left), len(incoming) - len(right)
    missing_a, missing_b = null_a / len(baseline), null_b / len(incoming)
    missing_gap = abs(null_a * len(incoming) - null_b * len(baseline))
    reasons = []
    if missing_gap / (len(baseline) * len(incoming)) >= threshold:
        reasons.append("Missing rate")
    metric = None
    distance = None
    kind = "unknown"
    if left:
        numbers = [as_number(v) for v in left]
        numeric = [v for v in numbers if v is not None]
        if len(numeric) == len(left):
            kind, metric = "numeric", "KS"
            parsed = [as_number(v) for v in right]
            valid = [v for v in parsed if v is not None]
            if len(valid) < len(right):
                reasons.append("Type mismatch")
            elif valid:
                distance = ks_distance(numeric, valid)
        else:
            kind, metric = "categorical", "TV"
            if right:
                distance = total_variation(left, right)
    if distance is not None and distance >= threshold:
        reasons.append("Distribution")
    if reasons:
        status = "review"
    elif distance is None:
        status = "insufficient"
    else:
        status = "stable"
    return Feature(name, kind, metric, distance, missing_a, missing_b, reasons, status)


def compare(reference: Batch, current: Batch, threshold: float = 0.2) -> Comparison:
    """Match columns by name and prioritize actionable findings in the result."""
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise InputError("Threshold must be a number.")
    if not 0 < threshold <= 1:
        raise InputError("Threshold must be greater than zero and at most one.")
    if reference.columns.keys() != current.columns.keys():
        raise InputError("Both batches must have the same column names.")
    findings = [
        compare_feature(name, values, current.columns[name], threshold)
        for name, values in reference.columns.items()
    ]
    order = {"review": 0, "insufficient": 1, "stable": 2}
    findings.sort(key=lambda f: (order[f.status], -(f.distance or 0), f.name))
    return Comparison(reference.rows, current.rows, threshold, findings)
