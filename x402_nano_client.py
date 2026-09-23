"""Nano (XNO) x402 client for the monitoring agent — optional feeless rail.

The USDC-on-Base PAID path in ``x402_client.py`` settles each call on a
gas-bearing chain. This module shows the same "free preview first, pay per
call" pattern settling in Nano (XNO) instead: no gas, no facilitator fee, no
faucet — a self-custodied Nano wallet signs each payment block directly.

FREE mode    -> GET /signals/preview          (no payment, no keys)
NANO PAID    -> GET /signals?pair=BTC/USD     (settles in Nano via x402 quote)

It reuses the existing ``nano_pay`` adapter (a thin, MIT x402 client for Nano)
rather than rebuilding any payment logic: it fetches the paywall quote, picks
the Nano offer, builds the payment block and retries with the payment header.

Network-free note: the keyless public RPC queried is read-only (account info,
work). No real payment is sent unless you set ``NANO_DEMO_MAX_RAW`` and call a
server whose facilitator offers ``nano:mainnet``; ``dry_run=True`` returns the
parsed quote without settling anything, which is what the test exercises.
"""
from __future__ import annotations

import os

import requests

try:
    from nano_pay import x402 as nano_x402
    from nano_pay.rpc import RPC
    from nano_pay.wallet import Wallet
except ImportError as e:  # pragma: no cover - helpful hint for PAID mode
    nano_x402 = None
    RPC = None
    Wallet = None
    _NAMO_IMPORT_ERR = e


BASE = os.getenv("SIGNALS_BASE_URL", "https://signals.nsgoods.org").rstrip("/")
# A public, keyless Nano node endpoint (read-only until a payment is signed).
NANO_RPC_URL = os.getenv(
    "NANO_RPC_URL", "https://rpc.nano.to"
).rstrip("/")
# Maximum amount this demo is willing to settle per call, in raw (1 XNO = 1e30).
# 1e26 raw == 0.0001 XNO, far below any wallet spend cap.
NANO_MAX_RAW = int(os.getenv("NANO_MAX_RAW", "100000000000000000000000000"))
DEMO_HINT = (
    "NANO rail needs nano_pay (the openai-agents-nano adapter):\n"
    "    pip install openai-agents-nano --extra-index-url "
    "https://pandeveloper001.github.io/openai-agents-nano-x402/simple/\n"
    f"(import failed: {getattr(nano_x402, '_NAMO_IMPORT_ERR', None) or 'nano_pay missing'})"
)


class NanoRailError(RuntimeError):
    """Raised when the Nano x402 rail cannot run (missing dep / no wallet)."""


def _require_pay():
    if nano_x402 is None:
        raise NanoRailError(DEMO_HINT)
    return nano_x402


def get_signal_free(pair: str) -> dict:
    """Free preview — no payment, no wallet, no key (same as x402_client)."""
    r = requests.get(f"{BASE}/signals/preview", params={"pair": pair}, timeout=20)
    r.raise_for_status()
    return r.json()


def make_wallet(tmp_dir=None) -> "Wallet":
    """A fresh self-custodied Nano wallet for the demo.

    Deterministic only when a seed is supplied via NANO_DEMO_SEED (24 hex
    words / 32 bytes); otherwise a random one is generated for this session.
    """
    _require_pay()
    import pathlib

    path = pathlib.Path(tmp_dir) / "nano_demo_wallet.json" if tmp_dir else None
    wallet = Wallet(path)
    wallet.create(seed=os.getenv("NANO_DEMO_SEED") or None)
    wallet.load()
    return wallet


def get_signal_paid_nano(pair: str, wallet=None, rpc_url: str = None,
                         max_raw: int = None, dry_run: bool = False) -> dict:
    """Pay-per-call in Nano (XNO) for a full signal.

    Reaches the server's 402 paywall, fetches the x402 quote, settles it with a
    self-custodied Nano payment block (feeless, no facilitator fee) and returns
    the full signal. With ``dry_run=True`` it stops at the parsed quote and
    returns ``{"quote": {...}}`` — nothing is signed or sent, so this is safe
    to run against any facilitator, keyless.
    """
    x = _require_pay()
    wallet = wallet or make_wallet()
    rpc = RPC(rpc_url or NANO_RPC_URL)
    resp, receipt = x.request_with_payment(
        "GET",
        f"{BASE}/signals",
        wallet=wallet,
        rpc=rpc,
        max_raw=max_raw or NANO_MAX_RAW,
        headers={"pair": pair},
        dry_run=dry_run,
    )
    if dry_run or receipt is not None:
        # dry_run returns an already-parsed receipt {quote, offer, amount_raw,
        # amount_xno, pay_to}; surface the Nano rail a caller would settle on.
        quote = receipt.get("quote") or {}
        return {
            "quote": quote,
            "nano_pay_to": receipt.get("pay_to"),
            "nano_amount_xno": receipt.get("amount_xno"),
            "nano_offers": x.collect_offers(quote),
        }
    resp.raise_for_status()
    return resp.json()


def decide(signal: dict, pair: str) -> str:
    """Mirror the decision rule in monitor_agent.py (shared for tests)."""
    direction = (signal.get("signal") or signal.get("direction") or "HOLD").upper()
    conf = signal.get("confidence")
    if direction in ("BUY", "SELL") and (conf is None or conf >= 0.6):
        return f"ACT  -> {direction} {pair} (confidence={conf})"
    return f"WAIT -> {direction} {pair} (confidence={conf})"
