"""AL Cacador Solana — Long-Tail Trading Intelligence Agent powered by CoinGecko API.

Safety defaults:
- MODO_EXECUCAO_REAL = False (simulation / paper trading only; never sends live transactions).
- API key read strictly from environment (COINGECKO_API_KEY) or local segredos/.env.
"""
from __future__ import annotations

import json
import os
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


def fetch_coingecko_solana(limit: int = 30) -> dict[str, Any]:
    """Fetch live Solana ecosystem market data & trending coins from CoinGecko API."""
    key, mode = load_coingecko_key()
    base = "https://pro-api.coingecko.com/api/v3" if mode == "pro" else "https://api.coingecko.com/api/v3"
    headers = {"User-Agent": "AL-Cacador-Solana/1.0"}
    if mode == "pro" and key:
        headers["x-cg-pro-api-key"] = key

    markets_url = (
        f"{base}/coins/markets?vs_currency=usd&category=solana-ecosystem"
        f"&order=volume_desc&per_page={limit}&page=1&sparkline=false&price_change_percentage=1h,24h,7d"
    )
    req = urllib.request.Request(markets_url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw_tokens = json.loads(resp.read().decode("utf-8"))

    trending_names: list[str] = []
    try:
        t_req = urllib.request.Request(f"{base}/search/trending", headers=headers)
        with urllib.request.urlopen(t_req, timeout=15) as t_resp:
            t_data = json.loads(t_resp.read().decode("utf-8"))
            trending_names = [
                f"{c['item']['symbol']} ({c['item']['name']})"
                for c in (t_data.get("coins") or [])[:8]
                if isinstance(c, dict) and isinstance(c.get("item"), dict)
            ]
    except Exception:
        trending_names = []

    scored = [score_solana_token(t) for t in raw_tokens]
    scored.sort(key=lambda x: (-x["score"], -x["volume_24h_usd"]))

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "CoinGecko API (" + ("Analyst Pro v3" if mode == "pro" else "Public v3") + ")",
        "hard_limits": HARD_LIMITS,
        "trending_global": trending_names,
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
