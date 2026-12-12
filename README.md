# AL Caçador Solana — Long-Tail Trading Intelligence Agent

Built for **Long Tail: A Solana Hackathon** (CoinGecko × Superteam).

**Live Demo:** https://al-cacador-solana.pages.dev/  
**Data Attribution:** Powered by [CoinGecko API](https://www.coingecko.com/en/api) (Analyst Plan v3).

## Overview
`AL Caçador Solana` is a lightweight, deterministic long-tail Solana token scanner and risk-gated paper-trading agent designed to run on low-resource hardware (< 4 GB RAM, zero cloud database cost):

1. **CoinGecko Analyst API Ingestion (`scanner_solana.py`):** fetches live Solana ecosystem markets (`/coins/markets?category=solana-ecosystem`) and global trending tokens (`/search/trending`).
2. **Deterministic Long-Tail Scoring:** flags mid/small-cap Solana assets (`< $500M` market cap) with abnormal Volume-to-MarketCap velocity and healthy 1h/24h momentum (`LONG_WATCH`, `ACCUMULATION`, `OVERHEATED`, `LOW_LIQUIDITY`, `NEUTRAL`).
3. **Hard Risk Gates (`MODO_EXECUCAO_REAL = False`):** every simulated order is validated against strict deterministic limits (`max_position_usd = $50`, `max_slippage_bps = 100`, `min_volume_24h_usd = $250,000`, `kill_switch_active = True`). Live on-chain execution is disabled by default.
4. **Zero-Secret Static Dashboard (`web/index.html`):** displays the live CoinGecko snapshot on Cloudflare Pages with interactive filtering and a risk-gate simulator — zero API keys in the repository or frontend.

## Quick Start

```bash
# 1. Set your CoinGecko API key locally (never commit keys)
export COINGECKO_API_KEY="your_key_here"
export COINGECKO_API_MODE="pro"

# 2. Fetch live Solana ecosystem snapshot
python scanner_solana.py

# 3. Run unit tests
python -m pytest -q

# 4. Preview dashboard locally
python -m http.server 8088 --directory web
```

## License
MIT License — AL Soluções (Canoas/RS, Brazil).
