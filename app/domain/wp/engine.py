"""Pure, dynamic Weighted Product ranking; no persistence or executable policies."""
from collections import Counter
from decimal import Decimal
from collections.abc import Mapping
from numbers import Real
import math


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise ValueError(f"{name} must be a positive finite number")
    try:
        value = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} is not representable") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return value


def _records(records, name, required):
    if not isinstance(records, list) or not records:
        raise ValueError(f"{name} must be a nonempty list")
    ids, codes = set(), set()
    for row in records:
        if not isinstance(row, Mapping) or not required <= row.keys():
            raise ValueError(f"{name} rows require {', '.join(sorted(required))}")
        identifier, code = row['id'], row['code']
        if isinstance(identifier, bool) or not isinstance(identifier, (str, int)) or (isinstance(identifier, str) and not identifier.strip()):
            raise ValueError(f"{name} id must be a nonempty string or integer")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"{name} code must be a nonempty string")
        if identifier in ids or code in codes:
            raise ValueError(f"{name} ids and codes must be unique")
        ids.add(identifier)
        codes.add(code)


def _exp(value, name):
    try:
        result = math.exp(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is not representable as a positive finite float") from exc
    if not math.isfinite(result) or result <= 0:
        raise ValueError(f"{name} is not representable as a positive finite float")
    return result


def calculate(criteria, alternatives, quota_percent, tie_policy="income_dependents_code"):
    """Return weights and ranked rows. Labels are binary quota membership.

    Ranking uses unrounded log(S). Every row in an exact log(S) tie is marked
    ``tie_break_applied``; sequential ranks are assigned after the policy sort.
    Feature order follows the supplied criteria, not a fixed criterion count.
    """
    if not isinstance(tie_policy, str) or tie_policy not in ("income_dependents_code", "code"):
        raise ValueError("tie_policy must be income_dependents_code or code")
    _records(criteria, "criteria", {"id", "code", "weight", "kind"})
    _records(alternatives, "alternatives", {"id", "code", "scores"})
    codes = [c["code"] for c in criteria]
    if tie_policy == "income_dependents_code" and not {"C2", "C3"} <= set(codes):
        raise ValueError("income_dependents_code requires C2 and C3; use code policy otherwise")
    if isinstance(quota_percent, bool) or not isinstance(quota_percent, (Real, Decimal)):
        raise ValueError("quota_percent must be a finite number between 0 and 100")
    percent = Decimal(str(quota_percent))
    if not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("quota_percent must be a finite number between 0 and 100")
    raw_weights = {}
    for c in criteria:
        if c["kind"] not in ("benefit", "cost"):
            raise ValueError("criterion kind must be benefit or cost")
        raw_weights[c["code"]] = _positive(c["weight"], f"weight {c['code']}")
    scale = max(raw_weights.values())
    scaled = {code: weight / scale for code, weight in raw_weights.items()}
    total = math.fsum(scaled[code] for code in sorted(codes))
    weights = {code: scaled[code] / total for code in codes}
    if any(value <= 0 for value in weights.values()):
        raise ValueError("normalised weight is not representable as a positive float")
    signed = {c["code"]: weights[c["code"]] * (-1 if c["kind"] == "cost" else 1) for c in criteria}
    rows = []
    for a in alternatives:
        if not isinstance(a["scores"], Mapping) or set(a["scores"]) != set(codes):
            raise ValueError(f"scores for {a['code']} must contain exactly the criterion codes")
        scores = {c: _positive(a["scores"][c], f"score {a['code']}/{c}") for c in codes}
        log_s = math.fsum(signed[c] * math.log(scores[c]) for c in sorted(codes))
        rows.append(dict(id=a["id"], code=a["code"], scores=scores, log_s=log_s, vektor_s=_exp(log_s, "vektor_s")))
    peak = max(r["log_s"] for r in rows)
    scaled_s = {r["code"]: _exp(r["log_s"] - peak, "vektor_v") for r in rows}
    denominator = math.fsum(scaled_s[code] for code in sorted(scaled_s))
    ties = Counter(r["log_s"] for r in rows)
    if tie_policy == "income_dependents_code":
        rows.sort(key=lambda r: (-r["log_s"], r["scores"]["C2"], -r["scores"]["C3"], r["code"]))
    else:
        rows.sort(key=lambda r: (-r["log_s"], r["code"]))
    numerator, denominator_quota = percent.as_integer_ratio()
    quota = len(rows) * numerator // (denominator_quota * 100)
    for rank, row in enumerate(rows, 1):
        v = scaled_s[row["code"]] / denominator
        if not math.isfinite(v) or v <= 0:
            raise ValueError("vektor_v is not representable as a positive finite float")
        row.update(vektor_v=v, ranking=rank,
                   label=int(rank <= quota), tie_break_applied=ties[row["log_s"]] > 1)
    if not math.isclose(math.fsum(r["vektor_v"] for r in rows), 1.0, rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError("vektor_v values do not sum to one")
    return dict(normalised_weights=weights, signed_weights=signed, quota=quota,
                results=rows, feature_order=codes)
