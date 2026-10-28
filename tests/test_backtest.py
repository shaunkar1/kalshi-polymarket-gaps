import pandas as pd
import pytest

from kpgap.backtest import Params, add_gaps, episodes, gross_pnl, resolution_diverged

P = Params(threshold=0.01, pm_half_spread=0.005)


def frame(k_bid, k_ask, p_mid, start="2026-01-01 00:00"):
    n = len(k_bid)
    ts = pd.date_range(start, periods=n, freq="min", tz="UTC")
    k_mid = [(b + a) / 2 for b, a in zip(k_bid, k_ask)]
    return pd.DataFrame({
        "ts": ts, "k_bid": k_bid, "k_ask": k_ask, "k_mid": k_mid, "p_mid": p_mid,
        "resolution_ts": ts[-1] + pd.Timedelta(days=1),
    })


def test_two_sided_gap_picks_the_profitable_direction():
    df = add_gaps(frame([0.40], [0.41], [0.45]), P)
    # buy Kalshi YES at 0.41, sell Polymarket YES at 0.45 - 0.005
    assert df.g_exec.iloc[0] == pytest.approx(0.035)
    assert df.direction.iloc[0] == "buy_kalshi"


def test_subset_pair_ignores_the_direction_the_bound_allows():
    # Polymarket (subset) priced below Kalshi (superset) is expected, not a gap
    df = add_gaps(frame([0.60], [0.61], [0.30]), P, superset="kalshi")
    assert df.g_exec.iloc[0] == 0 and df.gap_mid.iloc[0] == 0
    # ...but Polymarket above Kalshi violates the bound
    df = add_gaps(frame([0.30], [0.31], [0.40]), P, superset="kalshi")
    assert df.g_exec.iloc[0] == pytest.approx(0.085)


def test_episodes_split_on_breaks_and_pnl_uses_each_venues_result():
    df = add_gaps(frame([0.40, 0.40, 0.40, 0.45], [0.41, 0.41, 0.41, 0.46], [0.45, 0.45, 0.41, 0.50]), P)
    ep = episodes(df, P)
    assert list(ep.minutes) == [2, 1]
    # consistent YES/YES resolution: P&L equals the entry gap
    assert gross_pnl(ep, 1.0, 1.0, P).iloc[0] == pytest.approx(ep.gap_entry.iloc[0])
    # Kalshi NO, Polymarket YES: long Kalshi YES and Polymarket NO both lose
    assert gross_pnl(ep, 0.0, 1.0, P).iloc[0] == pytest.approx(ep.gap_entry.iloc[0] - 1)


def test_placeholder_and_empty_book_mids_are_dropped():
    from kpgap.align import drop_placeholder_mids

    ts = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC")
    p = pd.DataFrame({"ts": ts, "mid": [0.5, 0.5, 0.05, 0.06, 0.05, 0.49, 0.51, 0.06]})
    kept = drop_placeholder_mids(p).mid.tolist()
    assert kept == [0.05, 0.06, 0.05, 0.06]  # leading 0.5s and the snap to ~0.5 removed


def test_resolution_diverged_respects_subset_relationship():
    assert resolution_diverged(1.0, 0.0) is True
    assert resolution_diverged(1.0, 0.0, superset="kalshi") is False  # superset YES, subset NO: consistent
    assert resolution_diverged(0.0, 1.0, superset="kalshi") is True
    assert resolution_diverged(None, 1.0) is None
