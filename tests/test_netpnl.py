"""The cost engine against docs/cost_model.md's worked example and basic invariants."""

import numpy as np
import pandas as pd
import pytest

from kpgap.netpnl import PM_V2_START, Scenario, costs, divergence_rates, kalshi_fee, leg_prices, pm_fee, pm_fee_start


def test_fees_match_worked_example():
    # 100 contracts: Kalshi YES ask 0.40 -> ceil_cent(1.68); Polymarket NO at 0.55, economics 0.05 -> 1.2375.
    assert kalshi_fee(np.array([0.40]), 100)[0] == pytest.approx(0.0168)
    assert pm_fee(np.array([0.55]), 0.05)[0] == pytest.approx(0.012375)


def test_kalshi_fee_rounds_up_per_order():
    # One contract at 0.50: 0.07 * 0.25 = 0.0175 -> 2 cents; 100 contracts -> 1.75 -> 1.75 dollars (exact).
    assert kalshi_fee(np.array([0.5]), 1)[0] == pytest.approx(0.02)
    assert kalshi_fee(np.array([0.5]), 100)[0] == pytest.approx(0.0175)


def test_leg_prices_both_directions():
    pk, pp = leg_prices(np.array(["buy_kalshi", "buy_polymarket"]), np.array([0.38, 0.52]), np.array([0.40, 0.54]),
                        np.array([0.45, 0.46]), np.array([0.005, 0.005]))
    assert pk == pytest.approx([0.40, 0.48])  # Kalshi YES at the ask; Kalshi NO at 1 - bid
    assert pp == pytest.approx([0.555, 0.465])  # Polymarket NO at 1 - (mid - h); YES at mid + h


def test_carry_matches_worked_example():
    t = pd.Timestamp("2026-10-28 12:00", tz="UTC")
    rates = pd.Series(0.0405, index=pd.date_range("2026-10-01", "2026-12-31", freq="D", tz="UTC"))
    c = costs(pd.Series([t]), np.array([0.40]), np.array([0.55]), settle_k=t + pd.Timedelta(days=30, seconds=300),
              settle_p=t + pd.Timedelta(days=30, hours=3), pm_rate=0.05, pm_fee_from=pd.Timestamp("2026-05-01", tz="UTC"),
              kalshi_maker_ok=False, rates=rates, sc=Scenario())
    # Worked example, per 100 contracts: carry 0.1388 (Kalshi leg) + 0.1882 (Polymarket leg).
    assert 100 * c.carry_gross[0] == pytest.approx(0.1388 + 0.1882, abs=2e-3)
    assert c.apy_k[0] == pytest.approx(0.035)
    assert bool(c.pm_fee_on[0])


def test_divergence_rates_are_monotone():
    stats = pd.DataFrame({
        "rubric_score": [0] * 50 + [1] * 50 + [2] * 50,
        "divergent_resolution": [False] * 50 + [True] * 3 + [False] * 47 + [True] * 1 + [False] * 49,
        "kalshi_result": 1.0, "pm_result": 1.0,
    })
    r = divergence_rates(stats)
    assert r[0] <= r[1] <= r[2]
    assert r[1] == r[2]  # pooled: 3/50 then 1/50 violates monotonicity


def test_pm_fee_start_uses_observed_switch_on_for_older_markets():
    old = pd.Series({"fees_enabled": True, "fee_rate": 0.04, "created_at": "2025-10-09T23:13:58Z"})
    new = pd.Series({"fees_enabled": True, "fee_rate": 0.05, "created_at": "2026-05-01T00:00:00Z"})
    cutover = pd.Timestamp("2026-04-28 11:00", tz="UTC")
    assert pm_fee_start(old, legacy_fees=True, observed=cutover) == (0.04, cutover)
    assert pm_fee_start(old, legacy_fees=True) == (0.04, PM_V2_START)  # no observation: Fee Structure V2 date
    assert pm_fee_start(old, legacy_fees=False, observed=cutover) == (0.0, None)
    assert pm_fee_start(new, legacy_fees=True, observed=cutover) == (0.05, pd.Timestamp("2026-05-01", tz="UTC"))
