import pandas as pd

from kpgap import matching, pull
from kpgap.kalshi import parse_ts
from kpgap.polymarket import outcome_prices, outcome_token_ids, parse_gamma_ts


def test_parse_ts_handles_z_suffix_and_fractional_seconds():
    assert parse_ts("2026-09-16T17:59:00Z") == 1789581540
    assert parse_ts("2026-09-16T18:08:08.647338Z") == 1789582088


def test_parse_gamma_ts_accepts_both_gamma_formats():
    assert parse_gamma_ts("2026-09-16T00:00:00Z") == 1789516800
    assert parse_gamma_ts("2026-09-16 21:40:27+00") == 1789594827


def test_outcome_token_ids_ctf_market_uses_json_encoded_clob_ids():
    market = {"version": "v1", "clobTokenIds": '["111", "222"]', "positionIds": None}
    assert outcome_token_ids(market) == ["111", "222"]


def test_outcome_token_ids_v2_market_uses_position_ids():
    market = {"version": "v2", "positionIds": [333, 444], "clobTokenIds": None}
    assert outcome_token_ids(market) == ["333", "444"]


def test_outcome_prices_parses_json_encoded_strings():
    assert outcome_prices({"outcomePrices": '["1", "0"]'}) == [1.0, 0.0]


def test_closed_market_repulled_only_if_it_closed_after_the_last_pull(tmp_path, monkeypatch):
    monkeypatch.setattr(pull, "STATE", tmp_path)
    ckpt = pull.Checkpoint("prices_1m", "kalshi")
    ckpt.set("M", status="done", pulled_at="2026-10-29T00:00:00+00:00")
    assert ckpt.needs_pull("M", False, 12, pd.Timestamp("2026-11-04", tz="UTC"))
    assert not ckpt.needs_pull("M", False, 12, pd.Timestamp("2026-10-01", tz="UTC"))
    assert ckpt.needs_pull("M", True, 12, pd.Timestamp("2027-10-01", tz="UTC"))
    assert ckpt.needs_pull("other", False, 12, pd.Timestamp("2026-10-01", tz="UTC"))


def test_kalshi_title_state_outranks_the_ticker():
    assert matching._title_state("Will Republicans win the Senate race in Kentucky?") == "KY"
    assert matching._title_state("Will Democrats win the governorship in West Virginia?") == "WV"
    assert matching._title_state("Will Republicans win the Senate race in Arkansas?") == "AR"
    assert matching._title_state("Which party will control the House?") is None
    assert matching._title_state("Will the Democratic party win Washington, District of Columbia in the presidential election?") is None
