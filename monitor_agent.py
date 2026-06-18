#!/usr/bin/env python3
"""x402 Crypto Monitoring Agent — Starter.

Free out of the box; PAID=true for pay-per-call over x402 (USDC on Base).

Usage:
    cp .env.example .env       # tweak PAIR/INTERVAL if you like
    pip install -r requirements.txt
    python monitor_agent.py

Paid mode:
    # in .env
    PAID=true
    WALLET_PRIVATE_KEY=0x...     # a funded Base mainnet test key
    pip install 'x402[requests]>=2' eth-account>=0.11
    python monitor_agent.py
"""
import os
import sys
import time
from datetime import datetime, timezone

from x402_client import get_signal

PAIR     = os.getenv("PAIR", "BTC/USD")
INTERVAL = int(os.getenv("INTERVAL_SECONDS", "300"))
PAID     = os.getenv("PAID", "false").lower() == "true"


def decide(signal: dict) -> str:
    direction = (signal.get("signal") or signal.get("direction") or "HOLD").upper()
    conf = signal.get("confidence")
    if direction in ("BUY", "SELL") and (conf is None or conf >= 0.6):
        return f"ACT  -> {direction} {PAIR} (confidence={conf})"
    return f"WAIT -> {direction} {PAIR} (confidence={conf})"


def main():
    mode = "PAID (x402, USDC on Base)" if PAID else "FREE (preview)"
    print(f"== x402 Crypto Monitoring Agent ==  pair={PAIR}  interval={INTERVAL}s  mode={mode}")
    if not PAID:
        print("   (FREE mode -- set PAID=true + WALLET_PRIVATE_KEY in .env for full signals)\n")
    while True:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        try:
            sig = get_signal(PAIR, paid=PAID)
            keys = {k: sig.get(k) for k in ("signal", "direction", "confidence", "regime")}
            print(f"[{ts}] {decide(sig)}   raw={keys}")
        except Exception as e:
            print(f"[{ts}] error: {e}")
        try:
            time.sleep(INTERVAL)
        except KeyboardInterrupt:
            print("\nbye"); sys.exit(0)


if __name__ == "__main__":
    main()
