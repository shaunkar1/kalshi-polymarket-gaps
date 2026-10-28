from kpgap.kalshi import parse_ts
from kpgap.polymarket import outcome_prices, outcome_token_ids


def test_parse_ts_handles_z_suffix_and_fractional_seconds():
    assert parse_ts("2026-09-16T17:59:00Z") == 1789581540
    assert parse_ts("2026-09-16T18:08:08.647338Z") == 1789582088


def test_outcome_token_ids_ctf_market_uses_json_encoded_clob_ids():
    market = {"version": "v1", "clobTokenIds": '["111", "222"]', "positionIds": None}
    assert outcome_token_ids(market) == ["111", "222"]


def test_outcome_token_ids_v2_market_uses_position_ids():
    market = {"version": "v2", "positionIds": [333, 444], "clobTokenIds": None}
    assert outcome_token_ids(market) == ["333", "444"]


def test_outcome_prices_parses_json_encoded_strings():
    assert outcome_prices({"outcomePrices": '["1", "0"]'}) == [1.0, 0.0]
