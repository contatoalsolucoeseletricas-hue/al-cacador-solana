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
