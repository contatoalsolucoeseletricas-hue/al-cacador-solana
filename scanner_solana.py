"""AL Cacador Solana — Long-Tail Trading Intelligence Agent powered by CoinGecko API.

Safety defaults:
- MODO_EXECUCAO_REAL = False (simulation / paper trading only; never sends live transactions).
- API key read strictly from environment (COINGECKO_API_KEY) or local segredos/.env.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MODO_EXECUCAO_REAL = False

HARD_LIMITS = {
    "modo_execucao_real": MODO_EXECUCAO_REAL,
    "max_position_usd": 50.0,
    "max_slippage_bps": 100,
    "min_volume_24h_usd": 250_000.0,
    "max_longtail_mcap_usd": 500_000_000.0,
    "kill_switch_active": True,
}


def load_coingecko_key() -> tuple[str, str]:
    """Return (api_key, base_url_mode) from env or local Dell segredos/.env."""
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    mode = os.environ.get("COINGECKO_API_MODE", "pro").strip().lower()
    if not key:
        env_path = Path(r"C:\MARIANAROBOS\segredos\.env")
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s.startswith("COINGECKO_API_KEY="):
                    key = s.split("=", 1)[1].strip().strip("\"'")
                elif s.startswith("COINGECKO_API_MODE="):
                    mode = s.split("=", 1)[1].strip().strip("\"'").lower()
    return key, ("pro" if mode == "pro" and key else "public")


def score_solana_token(token: dict[str, Any]) -> dict[str, Any]:
    """Compute deterministic long-tail opportunity score and safety decision."""
    price = float(token.get("current_price") or 0.0)
    mcap = float(token.get("market_cap") or 0.0)
    vol24 = float(token.get("total_volume") or 0.0)
    chg1h = float(token.get("price_change_percentage_1h_in_currency") or 0.0)
    chg24h = float(token.get("price_change_percentage_24h") or 0.0)
    chg7d = float(token.get("price_change_percentage_7d_in_currency") or 0.0)

    vol_mcap_ratio = (vol24 / mcap) if mcap > 0 else 0.0
    is_long_tail = 0 < mcap <= HARD_LIMITS["max_longtail_mcap_usd"]
    liquid_ok = vol24 >= HARD_LIMITS["min_volume_24h_usd"]

    score = 0.0
    if liquid_ok:
        score += 30.0
    if is_long_tail:
        score += 20.0
    if vol_mcap_ratio >= 0.15:
        score += 25.0
    elif vol_mcap_ratio >= 0.05:
        score += 12.0
    if 1.0 <= chg24h <= 25.0 and chg1h > -2.0:
        score += 25.0
    elif chg24h > 25.0:
        score += 10.0

    if not liquid_ok:
        signal = "LOW_LIQUIDITY"
    elif chg24h >= 30.0:
        signal = "OVERHEATED"
    elif score >= 75.0:
        signal = "LONG_WATCH"
    elif score >= 50.0:
        signal = "ACCUMULATION"
    else:
        signal = "NEUTRAL"

    return {
        "id": str(token.get("id", "")),
        "symbol": str(token.get("symbol", "")).upper(),
        "name": str(token.get("name", "")),
        "price_usd": round(price, 6),
        "market_cap_usd": round(mcap, 2),
        "volume_24h_usd": round(vol24, 2),
        "vol_mcap_ratio": round(vol_mcap_ratio, 4),
        "change_1h_pct": round(chg1h, 2),
        "change_24h_pct": round(chg24h, 2),
        "change_7d_pct": round(chg7d, 2),
        "is_long_tail": is_long_tail,
        "score": round(score, 1),
        "signal": signal,
    }


def simulate_paper_order(scored: dict[str, Any], usd_amount: float, slippage_bps: int) -> dict[str, Any]:
    """Validate hard risk limits before any simulated paper execution."""
    reasons = []
    if usd_amount <= 0 or usd_amount > HARD_LIMITS["max_position_usd"]:
        reasons.append(f"Position ${usd_amount:.2f} exceeds max limit ${HARD_LIMITS['max_position_usd']:.2f}")
    if slippage_bps > HARD_LIMITS["max_slippage_bps"]:
        reasons.append(f"Slippage {slippage_bps} bps exceeds max {HARD_LIMITS['max_slippage_bps']} bps")
    if scored.get("volume_24h_usd", 0) < HARD_LIMITS["min_volume_24h_usd"]:
        reasons.append("24h volume below minimum liquidity threshold")
    if scored.get("signal") == "OVERHEATED":
        reasons.append("Asset flagged OVERHEATED (>30% 24h pump)")

    approved = len(reasons) == 0
    return {
        "approved_for_paper": approved,
        "execution_mode": "PAPER_SIMULATION_ONLY (MODO_EXECUCAO_REAL=False)",
        "symbol": scored.get("symbol"),
        "usd_amount": usd_amount,
        "slippage_bps": slippage_bps,
        "reasons": reasons if reasons else ["All deterministic risk gates passed"],
    }


def normalize_text(value: Any) -> str:
    """Collapse glued/extra whitespace so labels never render stuck together."""
    return re.sub(r"\s+", " ", str(value or "")).strip()


def compute_ab_proof(closed_trades: list[dict[str, Any]] | None, starting_equity_usd: float = 100.0) -> dict[str, Any]:
    """Honest A/B proof metrics from closed PAPER trades only.

    Never invents a result: with no/insufficient closed trades the verdict is
    "nao_provado". Approval criteria (Claude A/B rule): n>=50, Profit Factor
    > 1.0, expectancy > 0 and max drawdown < 5%. The p<0.05 Welch test is
    only meaningful once both groups reach the minimum sample, so it is
    reported as not evaluated until then instead of being faked.
    """
    trades = [t for t in (closed_trades or []) if isinstance(t, dict)]
    pnls = [float(t.get("pnl_usd") or 0.0) for t in trades]
    n = len(pnls)
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x < 0]
    gross_profit = round(sum(wins), 2)
    gross_loss = round(abs(sum(losses)), 2)
    profit_factor = round(gross_profit / gross_loss, 4) if gross_loss > 0 else None
    expectancy = round(sum(pnls) / n, 4) if n else None
    equity = starting_equity_usd
    peak = equity
    max_dd_pct = 0.0
    for pnl in pnls:
        equity += pnl
        peak = max(peak, equity)
        if peak > 0:
            max_dd_pct = max(max_dd_pct, (peak - equity) / peak * 100.0)
    criteria = {
        "min_trades_50": n >= 50,
        "profit_factor_gt_1": bool(profit_factor is not None and profit_factor > 1.0),
        "expectancy_gt_0": bool(expectancy is not None and expectancy > 0),
        "drawdown_lt_5pct": bool(n and max_dd_pct < 5.0),
        "welch_p_lt_0_05": None,  # not evaluated until both groups have 50+
    }
    approved = all(v is True for k, v in criteria.items() if k != "welch_p_lt_0_05") and criteria["welch_p_lt_0_05"] is True
    return {
        "sample_closed_trades": n,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate_pct": round(len(wins) / n * 100.0, 2) if n else None,
        "gross_profit_usd": gross_profit,
        "gross_loss_usd": gross_loss,
        "profit_factor": profit_factor,
        "expectancy_usd_per_trade": expectancy,
        "max_drawdown_pct": round(max_dd_pct, 2) if n else None,
        "criteria": criteria,
        "verdict": "aprovado" if approved else "nao_provado",
        "note": "Paper only. Sem 50+ trades fechados por grupo e p<0.05, nao declarar campeao.",
    }


def _fetch_json(url: str, headers: dict[str, str], timeout: int = 20) -> Any:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_coingecko_solana(limit: int = 30) -> dict[str, Any]:
    """Fetch live Solana ecosystem market data & trending coins from CoinGecko API."""
    key, mode = load_coingecko_key()
    base = "https://pro-api.coingecko.com/api/v3" if mode == "pro" else "https://api.coingecko.com/api/v3"
    headers = {"User-Agent": "AL-Cacador-Solana/1.0"}
    if mode == "pro" and key:
        headers["x-cg-pro-api-key"] = key

    markets_path = (
        f"/coins/markets?vs_currency=usd&category=solana-ecosystem"
        f"&order=volume_desc&per_page={limit}&page=1&sparkline=false&price_change_percentage=1h,24h,7d"
    )
    try:
        raw_tokens = _fetch_json(base + markets_path, headers)
    except urllib.error.HTTPError:
        # 401/403 on the Pro host (key/plan) must not kill the page:
        # retry once on the public host without the key header.
        public_headers = {"User-Agent": headers["User-Agent"]}
        raw_tokens = _fetch_json("https://api.coingecko.com/api/v3" + markets_path, public_headers)
        mode = "public"

    trending_names: list[str] = []
    try:
        t_data = _fetch_json(base + "/search/trending", headers, timeout=15)
        trending_names = [
            normalize_text(f"{c['item']['symbol']} ({c['item']['name']})")
            for c in (t_data.get("coins") or [])[:8]
            if isinstance(c, dict) and isinstance(c.get("item"), dict)
        ]
    except Exception:
        trending_names = []

    # News: /news is plan-gated on some keys (401). Degrade honestly:
    # empty list + status, never expose the raw HTTP error on the page.
    news: list[dict[str, Any]] = []
    news_status = "ok"
    try:
        n_data = _fetch_json(base + "/news?per_page=8&page=1", headers, timeout=15)
        items = n_data.get("data") if isinstance(n_data, dict) else n_data
        for item in (items or [])[:8]:
            if isinstance(item, dict) and item.get("title"):
                news.append({
                    "title": normalize_text(item.get("title")),
                    "url": str(item.get("url") or ""),
                    "source": normalize_text(item.get("news_site") or item.get("source") or "CoinGecko"),
                })
        if not news:
            news_status = "sem_noticias"
    except Exception:
        news = []
        news_status = "indisponivel_nesta_chave_ou_plano"

    scored = [score_solana_token(t) for t in raw_tokens]
    scored.sort(key=lambda x: (-x["score"], -x["volume_24h_usd"]))

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "CoinGecko API (" + ("Analyst Pro v3" if mode == "pro" else "Public v3") + ")",
        "hard_limits": HARD_LIMITS,
        "trending_global": trending_names,
        "news": news,
        "news_status": news_status,
        "news_source_label": "Fonte: CoinGecko /news",
        "ab_proof": compute_ab_proof([]),
        "summary": {
            "total_scanned": len(scored),
            "long_tail_count": sum(1 for x in scored if x["is_long_tail"]),
            "long_watch_count": sum(1 for x in scored if x["signal"] == "LONG_WATCH"),
            "accumulation_count": sum(1 for x in scored if x["signal"] == "ACCUMULATION"),
            "aggregate_volume_24h_usd": round(sum(x["volume_24h_usd"] for x in scored), 2),
        },
        "tokens": scored,
    }


def main() -> None:
    out_file = Path(__file__).parent / "web" / "data" / "solana_snapshot.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    snap = fetch_coingecko_solana(limit=30)
    out_file.write_text(json.dumps(snap, indent=2), encoding="utf-8")
    print(
        f"OK_SNAPSHOT source={snap['source']} scanned={snap['summary']['total_scanned']} "
        f"long_tail={snap['summary']['long_tail_count']} long_watch={snap['summary']['long_watch_count']}"
    )


if __name__ == "__main__":
    main()

REQUIRED_NOTE_SYMBOLS = ("ATC", "PUMP", "WSOL")

def ensure_required_notes(notes):
    """ATC/PUMP/WSOL always present; missing grade is explicit, never omitted."""
    out = dict(notes or {})
    for sym in REQUIRED_NOTE_SYMBOLS:
        out.setdefault(sym, {"grade": "sem nota", "score": None, "dims": {}})
    return out

def clean_apy(value):
    """APY 0/negative from a yield source means unavailable, not a real 0%."""
    try:
        apy = float(value)
    except (TypeError, ValueError):
        return None
    return apy if apy > 0 else None

def mark_stale_positions(positions):
    """Flag frozen quotes (e.g. EURCV var 0) instead of presenting as fresh."""
    out = []
    for pos in positions or []:
        item = dict(pos)
        item["sem_tick"] = float(item.get("var_pct") or 0.0) == 0.0
        item["quote_status"] = "congelada_sem_tick" if item["sem_tick"] else "ok"
        out.append(item)
    return out

def _ema(values, period):
    k = 2.0 / (period + 1); ema = float(values[0]); out = []
    for value in values:
        ema = float(value) * k + ema * (1 - k); out.append(ema)
    return out

def btc_indicators(closes):
    """RSI14, MACD(12,26), CCI20 and EMA 9/21/55/89 from daily closes."""
    values = [float(x) for x in closes]
    if len(values) < 89:
        raise ValueError("serie diaria insuficiente para EMA89")
    rsi = []
    for i in range(len(values)):
        if i < 14:
            rsi.append(None); continue
        gains = losses = 0.0
        for j in range(i - 13, i + 1):
            diff = values[j] - values[j - 1]
            gains += max(diff, 0.0); losses += max(-diff, 0.0)
        rsi.append(100.0 if losses == 0 else 100.0 - 100.0 / (1.0 + gains / losses))
    ema12, ema26 = _ema(values, 12), _ema(values, 26)
    macd = [a - b for a, b in zip(ema12, ema26)]
    cci = []
    for i in range(len(values)):
        if i < 19:
            cci.append(None); continue
        window = values[i - 19:i + 1]; mean = sum(window) / 20.0
        md = sum(abs(x - mean) for x in window) / 20.0
        cci.append(0.0 if md == 0 else (values[i] - mean) / (0.015 * md))
    return {"rsi14": rsi, "macd": macd, "cci20": cci,
            "ema9": _ema(values, 9), "ema21": _ema(values, 21),
            "ema55": _ema(values, 55), "ema89": _ema(values, 89)}
