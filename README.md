# x402 Crypto Monitoring Agent — Starter

> A minimal, self-contained Python agent that polls a crypto trading signal once per interval and decides ACT / WAIT. Free out of the box, pay-per-call when you add a Base wallet key.

It demonstrates the [x402 payment protocol](https://github.com/coinbase/x402) end-to-end:

- **FREE mode** — `GET /signals/preview` for a sample BUY/SELL/HOLD payload. No payment, no keys, no SDK install.
- **PAID mode** — `GET /signals?pair=BTC/USD` for the full signal, automatically settled at $0.01 USDC per call on Base mainnet via the x402 SDK's `requests` adapter.

## Quickstart (FREE — no wallet needed)

```bash
git clone https://github.com/Nikoble1926/agent-starter-x402
cd agent-starter-x402
cp .env.example .env
pip install -r requirements.txt
python monitor_agent.py
```

You'll see lines like:

```
== x402 Crypto Monitoring Agent ==  pair=BTC/USD  interval=300s  mode=FREE (preview)
[19:21:04] WAIT -> HOLD BTC/USD (confidence=None)   raw={...}
```

Stop with `Ctrl+C`.

## Going paid (real signals, $0.01 / call)

1. In `.env`, set:
   ```
   PAID=true
   WALLET_PRIVATE_KEY=0x...        # a FUNDED Base mainnet test key
   ```
2. Install the paid-mode dependencies:
   ```bash
   pip install 'x402[requests]>=2' eth-account>=0.11
   ```
3. Run the same `python monitor_agent.py`. The agent will see the server's `402 Payment Required` challenge, sign an x402 payment payload, retry with `X-PAYMENT` set, and print the full signal.

> ⚠ Use a **throwaway** key with a small USDC balance (a few cents) for the test. Never reuse a real wallet key.

## Optional: settle in Nano (XNO) — feeless rail

The USDC-on-Base paid path settles each call on a gas-bearing chain. The same
"free preview first, pay per call" pattern also works feeless: `x402_nano_client.py`
shows the paywall → quote → payment flow settling in **Nano (XNO)** — no gas, no
facilitator fee, no faucet, and a self-custodied Nano wallet (no metamask-style
extension, no bridge). It reuses the existing `nano_pay` x402 adapter rather than
rebuilding any payment logic.

```bash
# the optional Nano x402 adapter (shipped on PyPI; the nano_pay client it
# carries provides the Wallet, RPC and x402 helpers this rail reuses)
pip install "feeless402>=0.2.8"
# explore the sealed-rail behaviour dry, keyless (nothing is signed or sent):
python -c "from x402_nano_client import get_signal_paid_nano; print(get_signal_paid_nano('BTC/USD', dry_run=True))"
```

`dry_run=True` fetches the server's `402` paywall and parses the quote — the exact
`nano_pay_to` and amount your Nano wallet would settle — without spending a raw.
Wire it into `monitor_agent.py` the same way as the USDC path once a facilitator
offers `nano:mainnet`; the tests (`tests/test_x402_nano_rail.py`, network-free)
cover the wallet derivation, the quote/paywall logic and the decision rule.

## What's in the repo

| File | Purpose |
|---|---|
| `monitor_agent.py` | Main loop: poll a signal, print ACT / WAIT, sleep INTERVAL. |
| `x402_client.py`   | Thin client. Free path uses `requests`; paid path uses `x402ClientSync` + `register_exact_evm_client` + `x402_requests` Session. |
| `x402_nano_client.py` | Optional Nano (XNO) rail: free preview + feeless pay-per-call via `nano_pay.x402` (reuses `pick_nano_offer`/`request_with_payment`). |
| `requirements.txt` | Free-mode deps (only `requests`). Paid-mode deps listed as comments. |
| `.env.example`     | Copy to `.env` to configure. **Real `.env` is gitignored.** |
| `.gitignore`       | Ignores `.env`, `__pycache__/`, `*.pyc`. |
| `LICENSE`          | MIT. |


## Available endpoints on `signals.nsgoods.org`

| Endpoint | Price | What you get |
|---|---|---|
| `GET /signals/preview` | **FREE** | One sample signed signal (this agent's default). |
| `GET /signals?pair=BTC/USD` | $0.01 | Full live signal: BUY/SELL/HOLD + confidence for one pair. |
| `GET /indicators?pair=BTC/USD&tf=1h` | $0.005 | Atomic technical indicators (RSI, EMA, MACD, ATR, Bollinger). |
| `GET /signals/top` | $0.10 | Market scan across major pairs, strongest signals. |
| `GET /history?limit=N` | $0.05 | Revealed historical signal snapshots with verifiable hashes. |
| `GET /backtest` | $0.25 | Walk-forward replay: win-rate + avg forward return per signal. |

All paid endpoints return ECDSA-signed JSON — buyers can `ecrecover` over the canonical body and prove authenticity.

## Companion: Agent Trust Oracle

`x402_client.get_trust_score(agent_id, chain="ethereum")` fetches a free demo score from [trust.nsgoods.org](https://trust.nsgoods.org) — an x402 service that scores ERC-8004 agents on Base / Ethereum / Polygon / BSC / Mantle. Useful when your agent wants to weigh a counterparty's on-chain reputation before acting on a signal.

## What this is NOT

- **Not financial advice.** Educational scaffold; signals are illustrative.
- **Not production-grade.** No persistence, no risk limits, no order routing.
- **Not a live trader.** It only *prints* decisions.

## License

[MIT](./LICENSE) — © 2026 Nikos ([@nickbuildsai](https://github.com/Nikoble1926)).
