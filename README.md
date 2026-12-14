# AL Caçador Solana — Long-Tail Intelligence (CoinGecko × Superteam)

**Long Tail: A Solana Hackathon** · Demo: https://hub-al-solucoes.pages.dev/projetos/long-tail-gecko/
**Data Attribution:** Powered by CoinGecko API.

Scanner determinístico de tokens **long-tail** na Solana + carteira **paper** com regras de risco
duras. Corre em hardware modesto (i3, 3,9 GB RAM), custo R$ 0,00.

## O que faz
1. **Leitura CoinGecko** — global, markets, `top_gainers_losers`, trending, categorias, OHLC,
   `/news` e `/insights`. Fallback automático **Pro → Demo → público**.
2. **Filtro long-tail** — market cap < US$ 500 M e volume 24 h ≥ US$ 250 mil.
3. **Score determinístico** (0–100 + nota **A+ … F** em 5 dimensões):
   - Liquidez (25%) · Atividade (20%) · Momentum (20%) · Segurança (mint/freeze authority, 20%) · Concentração top-10 (15%).
   - Holders: Helius RPC (`getTokenLargestAccounts`, `getAccountInfo`).
   - Sentimento: VADER sobre as notícias do CoinGecko.
4. **Sinais** — `LONG_WATCH`, `ACCUMULATION`, `NEUTRAL`, `LOW_LIQUIDITY`, `OVERHEATED`; SHORT_WATCH (OVERHEATED ou 24h ≥ 8% e 1h ≤ −2%).
5. **Carteira paper** (`MODO_EXECUCAO_REAL = False`):
   - US$ 50 por posição · máx. 20 posições · stop duro **15%** (long 85 · short 115)
   - **Trailing stop**: ativa a **+0,30%** e segue **1%** do topo (long) / do fundo (short)
   - Equity curve, diário de fechadas, win-rate.
6. **Dados on-chain adicionais** (públicos, sem chave): pools Solana, pools novas, pares DEX, TVL/APY, fluxo de baleias.
7. **Painel estático** (Cloudflare Pages): notícias rotativas, alertas (novo trending, ±3% de preço, notícia nova), watchlist local, widget de preço, sparkline SOL 7 d.

## Arquitetura
```
CoinGecko API ─┐
on-chain DEX ──┼─► coletor (refresh 10 min) ─► dados.json ─► web estática (Cloudflare Pages)
TVL / baleias ─┘            │
                            ├─► scanner_solana.py  (score + sinais + snapshot)
                            └─► carteira paper    (stop 15% + trailing stop)
```
- `scanner_solana.py` — scanner long-tail (score/sinal/snapshot).
- `web/index.html` — painel estático (leitura de `web/data/solana_snapshot.json`).
- `web/data/solana_snapshot.json` — último snapshot.
- `tests/` — testes do scorer.

## Como correr
```bash
export COINGECKO_API_KEY="a_tua_chave"   # nunca commitar
export COINGECKO_API_MODE="pro"
python scanner_solana.py                  # gera web/data/solana_snapshot.json
python -m pytest -q
python -m http.server 8088 --directory web
```

## Regras de risco (hard limits — no código)
| Limite | Valor |
|---|---|
| MODO_EXECUCAO_REAL | `False` (paper only) |
| Posição máxima | US$ 50 |
| Slippage máximo | 100 bps |
| Volume mínimo 24 h | US$ 250.000 |
| Market cap máximo (long-tail) | US$ 500.000.000 |
| Stop duro | 15% |
| Trailing stop | ativa +0,30% · segue 1% |
| Posições máximas | 20 |

## Aviso
Projeto de investigação e simulação. **Não é aconselhamento financeiro.** Nenhuma ordem real, nenhuma
chave privada. Dados de mercado: CoinGecko; on-chain e TVL: fontes públicas. Atribuição obrigatória mantida.

## Licença
MIT — AL Soluções, Canoas/RS, Brasil.
