"""Network-free tests for the Nano (XNO) rail in the monitoring agent.

None of these touch the network or spend real money:
  * wallet creation is local (address derives from the seed),
  * the quote/paywall logic is exercised against a stubbed 402 response,
  * the paid-call wrapper is exercised with ``dry_run=True`` against a mocked
    ``request_with_payment`` so nothing is ever signed or sent.
Run with ``pytest``. The ``nano_pay`` dependency is optional at runtime; if it
is missing these tests report it clearly instead of failing obscurely.
"""
from __future__ import annotations

import pathlib
import tempfile
from unittest import mock

import pytest

import x402_nano_client as nano_rail


# --- Wallet (local, no network) -------------------------------------------


def test_nano_wallet_creates_feeless_address():
    """A fresh Nano wallet derives a valid nano_ address with no network."""
    with tempfile.TemporaryDirectory() as tmp:
        w = nano_rail.make_wallet(tmp)
        assert w.address.startswith("nano_"), "Nano addresses start with nano_"
        assert len(w.address) > 50, "Nano addresses are ~65 chars"


def test_nano_wallet_seed_deterministic():
    """The same seed yields the same Nano address (determinism, no SPOF)."""
    with mock.patch.dict("os.environ", {"NANO_DEMO_SEED": "00" * 32}):
        with tempfile.TemporaryDirectory() as tmp1:
            w1 = nano_rail.make_wallet(tmp1)
        with tempfile.TemporaryDirectory() as tmp2:
            w2 = nano_rail.make_wallet(tmp2)
    assert w1.address == w2.address, "seed -> address must be deterministic"


# --- Quote / paywall logic (stubbed 402, no network) ----------------------


def _nano_quote(amount: int = 1_000_000, asset="XNO"):
    """A 402 quote that offers USDC on Base AND a feeless Nano rail."""
    return {
        "x402Version": 1,
        "paymentId": "pmt-123",
        "accepts": [
            {
                "scheme": "exact",
                "network": "base",
                "asset": "USDC",
                "protocolScheme": "exact",
                "amount": amount * 1_000_000,  # usdc micro-units, more than nano
                "maxAmountRequired": amount * 1_000_000,
            },
            {
                "scheme": "exact",
                "network": "nano:mainnet",
                "asset": asset,
                "protocolScheme": "exact",
                "amount": amount,
                "maxAmountRequired": amount,
            },
        ],
    }


def test_pick_nano_offer_prefers_the_nano_rail():
    """pick_nano_offer selects the nano:mainnet offer, not USDC-on-Base."""
    offer = nano_rail.nano_x402.pick_nano_offer(_nano_quote())
    assert offer["network"] == "nano:mainnet"
    assert offer["asset"] == "XNO"


def test_pick_nano_offer_raises_when_no_nano_rail():
    """A USDC-only server raises a clear 'no Nano option' error."""
    quote = _nano_quote()
    quote["accepts"] = [o for o in quote["accepts"] if "nano" not in o["network"]]
    with pytest.raises(Exception, match="no Nano payment option"):
        nano_rail.nano_x402.pick_nano_offer(quote)


# --- decision rule (pure) -------------------------------------------------


def test_decide_acts_on_high_confidence_buy():
    assert "ACT" in nano_rail.decide({"signal": "BUY", "confidence": 0.9}, "BTC/USD")


def test_decide_waits_without_confidence():
    """Matches monitor_agent.py's rule: no confidence -> considers it, but a
    HOLD signal always WAITs."""
    assert "WAIT" in nano_rail.decide({"signal": "HOLD", "confidence": None}, "BTC/USD")
    assert "WAIT" in nano_rail.decide({"signal": "BUY", "confidence": 0.4}, "BTC/USD")


# --- paid-call wrapper (dry_run, mocked, nothing spent) -------------------


def test_paid_nano_dry_run_returns_parsed_quote_without_settling():
    """dry_run stops at the quote; request_with_payment is mocked so nothing
    is signed or sent."""
    fake_quote = _nano_quote()
    fake_resp = mock.Mock()
    fake_receipt = {
        "quote": fake_quote,
        "offer": fake_quote["accepts"][1],
        "amount_raw": 1_000_000,
        "amount_xno": 1e-24,  # tiny demo amount
        "pay_to": "nano_3demo000000000000000000000000000000000000000000000000",
    }
    with tempfile.TemporaryDirectory() as tmp:
        with mock.patch.object(nano_rail.nano_x402, "request_with_payment",
                               return_value=(fake_resp, fake_receipt)) as m:
            out = nano_rail.get_signal_paid_nano(
                "BTC/USD", wallet=nano_rail.make_wallet(tmp), dry_run=True
            )
    m.assert_called_once()
    assert out["quote"]["x402Version"] == 1
    assert len(out["nano_offers"]) == 2
    assert out["quote"]["accepts"][1]["network"] == "nano:mainnet"
    assert out["nano_pay_to"].startswith("nano_")
