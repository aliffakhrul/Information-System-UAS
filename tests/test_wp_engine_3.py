"""Technical synthetic fixtures only; no student or research observations."""
from decimal import Decimal
import math
from copy import deepcopy
import pytest


def calculate(*args, **kwargs):
    # Defer import so a missing implementation is an ordinary RED test failure.
    try:
        from app.domain.wp.engine import calculate as engine
    except ImportError:
        pytest.fail("Weighted Product engine has not been implemented")
    return engine(*args, **kwargs)


def criteria(n=6):
    return [dict(id=i, code=f"C{i}", weight=i, kind="cost" if i == 2 else "benefit") for i in range(1, n + 1)]


def alternative(code, values, id=None):
    return dict(id=id if id is not None else code, code=code,
                scores={f"C{i}": x for i, x in enumerate(values, 1)})


def test_dynamic_six_criteria_exact_api_and_identity():
    cs = criteria()
    xs = [alternative("TECH-A", [1] * 6), alternative("TECH-B", [1] * 6)]
    result = calculate(cs, xs, Decimal("50"))
    assert set(result) == {"normalised_weights", "signed_weights", "quota", "results", "feature_order"}
    assert result["feature_order"] == [f"C{i}" for i in range(1, 7)]
    assert result["normalised_weights"] == pytest.approx({f"C{i}": i / 21 for i in range(1, 7)})
    assert result["signed_weights"]["C2"] == -result["normalised_weights"]["C2"]
    assert result["quota"] == 1
    for rank, row in enumerate(result["results"], 1):
        assert set(row) == {"id", "code", "scores", "log_s", "vektor_s", "vektor_v", "ranking", "label", "tie_break_applied"}
        assert row["log_s"] == 0
        assert row["vektor_s"] == 1
        assert row["vektor_v"] == .5
        assert row["ranking"] == rank
        assert row["label"] == int(rank == 1)
        assert row["tie_break_applied"] is True


@pytest.mark.parametrize("field,value", [("weight", x) for x in [0, -1, float("nan"), float("inf"), True, "1", None]] + [("kind", "other"), ("code", ""), ("id", None)])
def test_rejects_bad_criterion(field, value):
    cs = criteria()
    cs[0][field] = value
    with pytest.raises(ValueError):
        calculate(cs, [alternative("TECH", [1]*6)], 50)


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf"), -float("inf"), True, "1", None])
def test_rejects_nonpositive_nonfinite_or_nonnumeric_scores(value):
    a = alternative("TECH", [value] + [1]*5)
    with pytest.raises(ValueError):
        calculate(criteria(), [a], 50)


@pytest.mark.parametrize("case", ["criteria_empty", "alternatives_empty", "criterion_id", "criterion_code", "alternative_id", "alternative_code", "missing_score", "extra_score", "missing_field", "bad_alternative_code"])
def test_rejects_structurally_invalid_input(case):
    cs = criteria()
    xs = [alternative("TECH-A", [1]*6), alternative("TECH-B", [1]*6)]
    if case == "criteria_empty": cs = []
    elif case == "alternatives_empty": xs = []
    elif case == "criterion_id": cs[1]["id"] = cs[0]["id"]
    elif case == "criterion_code": cs[1]["code"] = cs[0]["code"]
    elif case == "alternative_id": xs[1]["id"] = xs[0]["id"]
    elif case == "alternative_code": xs[1]["code"] = xs[0]["code"]
    elif case == "missing_score": del xs[0]["scores"]["C1"]
    elif case == "extra_score": xs[0]["scores"]["C7"] = 1
    elif case == "missing_field": del cs[0]["kind"]
    elif case == "bad_alternative_code": xs[0]["code"] = None
    with pytest.raises(ValueError):
        calculate(cs, xs, 50)


@pytest.mark.parametrize("percent", [-1, 101, float("nan"), float("inf"), True, "50", None])
def test_quota_rejects_invalid_percent(percent):
    with pytest.raises(ValueError):
        calculate(criteria(), [alternative("TECH", [1]*6)], percent)


@pytest.mark.parametrize("policy", ["__import__('os').system('echo BAD')", "other", None, {}, []])
def test_only_structured_allowed_policies(policy):
    with pytest.raises(ValueError, match="tie_policy"):
        calculate(criteria(), [alternative("TECH", [1]*6)], 50, tie_policy=policy)


def test_income_policy_requires_named_criteria_but_code_policy_is_dynamic():
    cs = [dict(id=1, code="ONLY", weight=1, kind="benefit")]
    xs = [dict(id=1, code="TECH", scores={"ONLY": 2})]
    with pytest.raises(ValueError, match="C2.*C3"):
        calculate(cs, xs, 50)
    assert calculate(cs, xs, 50, tie_policy="code")["results"][0]["vektor_s"] == 2


def test_weight_scaling_handles_large_finite_weights():
    cs = criteria()
    for c in cs: c["weight"] = 1e308
    result = calculate(cs, [alternative("TECH", [1]*6)], 50)
    assert math.fsum(result["normalised_weights"].values()) == pytest.approx(1)


def test_unrepresentable_s_is_rejected_not_clipped():
    cs = [dict(id=i, code=f"C{i}", weight=1, kind="cost") for i in range(1, 4)]
    with pytest.raises(ValueError, match="represent"):
        calculate(cs, [alternative("TECH", [5e-324]*3)], 50)


@pytest.mark.parametrize("percent,expected", [(0, 0), (100, 7), (Decimal("28.57142857142857142857142857"), 1), (Decimal("28.57142857142857142857142858"), 2), (33.3, 2)])
def test_quota_floor_is_exact_even_at_decimal_boundary(percent, expected):
    xs = [alternative(f"TECH-{i}", [1]*6) for i in range(7)]
    result = calculate(criteria(), xs, percent)
    assert result["quota"] == expected
    assert sum(row["label"] for row in result["results"]) == expected


def test_cost_and_benefit_monotonicity():
    cs = criteria()
    xs = [alternative("TECH-BASE", [2]*6), alternative("TECH-COST", [2, 1, 2, 2, 2, 2]),
          alternative("TECH-BENEFIT", [2, 2, 2, 2, 2, 3])]
    rows = {r["code"]: r for r in calculate(cs, xs, 100)["results"]}
    for code in ("TECH-COST", "TECH-BENEFIT"):
        assert rows[code]["log_s"] > rows["TECH-BASE"]["log_s"]
        assert rows[code]["vektor_v"] > rows["TECH-BASE"]["vektor_v"]


def test_income_dependents_then_code_tie_order():
    cs = criteria(3)
    for c in cs: c["weight"] = 1
    xs = [alternative("TECH-D", [1, 2, 2]), alternative("TECH-C", [.5, 2, 4]),
          alternative("TECH-B", [.5, 2, 4]), alternative("TECH-A", [1, 1, 1])]
    result = calculate(cs, xs, 50)
    assert [r["code"] for r in result["results"]] == ["TECH-A", "TECH-B", "TECH-C", "TECH-D"]
    assert all(r["tie_break_applied"] for r in result["results"])


def test_ranking_never_rounds_small_score_differences_into_ties():
    cs = criteria(3)
    xs = [alternative("TECH-A", [1, 1, 1]), alternative("TECH-Z", [1 + 1e-12, 1, 1])]
    rows = calculate(cs, xs, 50)["results"]
    assert rows[0]["code"] == "TECH-Z"
    assert rows[0]["log_s"] > rows[1]["log_s"]
    assert not any(r["tie_break_applied"] for r in rows)


def test_reordering_inputs_is_bitwise_deterministic_without_mutation():
    cs = criteria(6)
    xs = [alternative(f"TECH-{i:03}", [1 + ((i*j) % 13) for j in range(1, 7)]) for i in range(17)]
    original = deepcopy((cs, xs))
    first = calculate(cs, xs, Decimal("50"))
    second = calculate(list(reversed(cs)), list(reversed(xs)), Decimal("50"))
    assert first["results"] == second["results"]
    assert first["normalised_weights"] == second["normalised_weights"]
    assert (cs, xs) == original
    first["results"][0]["scores"]["C1"] = 999
    assert (cs, xs) == original


def test_log_space_normalization_avoids_sum_s_overflow():
    cs = [dict(id=1, code="C1", weight=1, kind="benefit")]
    xs = [alternative(f"TECH-{i}", [1e308]) for i in range(5)]
    rows = calculate(cs, xs, 100, tie_policy="code")["results"]
    assert all(math.isfinite(r["vektor_s"]) for r in rows)
    assert all(r["vektor_v"] == pytest.approx(.2) for r in rows)


def test_150_synthetic_alternatives_have_finite_normalized_outputs():
    cs = criteria(6)
    xs = [alternative(f"TECH-{i:03}", [1 + ((i*j) % 19) for j in range(1, 7)]) for i in range(150)]
    result = calculate(cs, xs, Decimal("33.3"))
    assert result["quota"] == 49
    assert len(result["results"]) == 150
    assert math.fsum(r["vektor_v"] for r in result["results"]) == pytest.approx(1, abs=1e-15)
    assert all(math.isfinite(r["vektor_v"]) and r["vektor_v"] > 0 for r in result["results"])
    assert [r["ranking"] for r in result["results"]] == list(range(1, 151))


def test_weight_underflow_is_rejected_instead_of_silently_discarding_criterion():
    cs = criteria(3)
    cs[0]["weight"] = 5e-324
    cs[1]["weight"] = 1e308
    with pytest.raises(ValueError, match="represent"):
        calculate(cs, [alternative("TECH", [1]*3)], 50)


def test_underflowed_v_is_rejected_not_zeroed():
    cs = [dict(id=1, code="C1", weight=1, kind="benefit")]
    xs = [alternative("TECH-A", [1e-300]), alternative("TECH-B", [1e300])]
    with pytest.raises(ValueError, match="represent"):
        calculate(cs, xs, 50, tie_policy="code")
