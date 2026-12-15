import scanner_solana as scanner
from scanner_solana import HARD_LIMITS, MODO_EXECUCAO_REAL, score_solana_token, simulate_paper_order


def test_safety_lock_defaults():
    assert MODO_EXECUCAO_REAL is False
    assert HARD_LIMITS["modo_execucao_real"] is False
    assert HARD_LIMITS["kill_switch_active"] is True


def test_score_long_tail_watch():
    tok = {
        "id": "demo-sol-token",
        "symbol": "dsol",
        "name": "Demo Solana LongTail",
        "current_price": 0.42,
        "market_cap": 45_000_000,
        "total_volume": 12_000_000,
        "price_change_percentage_1h_in_currency": 1.8,
        "price_change_percentage_24h": 11.4,
        "price_change_percentage_7d_in_currency": 24.0,
    }
    res = score_solana_token(tok)
    assert res["is_long_tail"] is True
    assert res["signal"] == "LONG_WATCH"
    assert res["score"] >= 75.0


def test_paper_order_hard_limits():
    scored = {
        "symbol": "DSOL",
        "volume_24h_usd": 12_000_000,
        "signal": "LONG_WATCH",
    }
    ok = simulate_paper_order(scored, usd_amount=25.0, slippage_bps=50)
    assert ok["approved_for_paper"] is True

    too_big = simulate_paper_order(scored, usd_amount=150.0, slippage_bps=50)
    assert too_big["approved_for_paper"] is False

    bad_slip = simulate_paper_order(scored, usd_amount=25.0, slippage_bps=250)
    assert bad_slip["approved_for_paper"] is False


from scanner_solana import compute_ab_proof, normalize_text


def test_normalize_text_unglues():
    assert normalize_text("Fonte:  CoinGecko   /news") == "Fonte: CoinGecko /news"
    assert normalize_text("  Housing   Starts  prev ") == "Housing Starts prev"


def test_ab_proof_honest_insufficient_sample():
    proof = compute_ab_proof([{"pnl_usd": 10}, {"pnl_usd": -5}])
    assert proof["sample_closed_trades"] == 2
    assert proof["profit_factor"] == 2.0
    assert proof["expectancy_usd_per_trade"] == 2.5
    assert proof["verdict"] == "nao_provado"  # n<50, never declare champion


def test_ab_proof_empty_is_not_proved():
    proof = compute_ab_proof([])
    assert proof["profit_factor"] is None
    assert proof["verdict"] == "nao_provado"

def test_required_notes_apy_stale_and_btc_indicators():
    notes = scanner.ensure_required_notes({})
    assert set(notes) == {"ATC", "PUMP", "WSOL"}
    assert scanner.clean_apy(0) is None
    assert scanner.clean_apy(11.02) == 11.02
    assert scanner.mark_stale_positions([{"sym":"EURCV","var_pct":0}])[0]["sem_tick"] is True
    ind = scanner.btc_indicators([100 + i * 0.5 for i in range(120)])
    assert ind["rsi14"][-1] == 100.0 and ind["macd"][-1] > 0 and ind["ema89"][-1] < 159.5
