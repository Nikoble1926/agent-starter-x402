"""x402 client helper for the monitoring agent.

FREE mode  -> GET https://signals.nsgoods.org/signals/preview  (no payment, no keys)
PAID mode  -> GET /signals?pair=...   ($0.01 USDC on Base) via the x402 protocol.

FREE path needs only `requests`. PAID path needs the `x402` SDK (>=2) and the
`requests` extra plus `eth-account`, plus a funded Base wallet key in
WALLET_PRIVATE_KEY. If anything is missing we fail loudly with a useful hint.

The PAID path uses the sync wrapper shipped in x402 v2: it creates an
``x402ClientSync``, registers an EVM signer made from your private key with
``register_exact_evm_client``, then mounts a payment-aware adapter onto a
``requests.Session`` via ``x402_requests``. Any 402 response from the server
is then transparently handled (sign the payment payload, retry with the
``X-PAYMENT`` header set).
"""
import os
import requests

BASE = os.getenv("SIGNALS_BASE_URL", "https://signals.nsgoods.org").rstrip("/")
TRUST_BASE = os.getenv("TRUST_BASE_URL", "https://trust.nsgoods.org").rstrip("/")
TIMEOUT = 20


def get_signal_free(pair: str) -> dict:
    """Free preview: no payment, no wallet, no key."""
    r = requests.get(f"{BASE}/signals/preview", params={"pair": pair}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def get_signal_paid(pair: str) -> dict:
    """Paid call: signs an x402 payment payload, retries the request with the
    payment header set. Costs $0.01 USDC on Base mainnet per call."""
    key = os.getenv("WALLET_PRIVATE_KEY")
    if not key:
        raise RuntimeError(
            "PAID mode needs WALLET_PRIVATE_KEY (a funded Base key) in .env"
        )
    try:
        from eth_account import Account
        from x402 import x402ClientSync
        from x402.mechanisms.evm.exact import register_exact_evm_client
        from x402.http.clients.requests import x402_requests
    except ImportError as e:
        raise RuntimeError(
            "PAID mode needs the x402 SDK + eth-account:\n"
            "    pip install 'x402[requests]>=2' eth-account>=0.11\n"
            f"(import failed: {e})"
        )
    account = Account.from_key(key)
    client = x402ClientSync()
    # `register_exact_evm_client` accepts a LocalAccount directly and wraps it
    # into the required EVM signer behind the scenes.
    register_exact_evm_client(client, account)
    session = x402_requests(client)
    resp = session.get(f"{BASE}/signals", params={"pair": pair}, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def get_signal(pair: str, paid: bool = False) -> dict:
    return get_signal_paid(pair) if paid else get_signal_free(pair)


def get_trust_score(agent_id: int, chain: str = "ethereum") -> dict:
    """Free demo score from the Agent Trust Oracle.
    For a specific agent's signed score, pay $0.005 via /agent-trust."""
    r = requests.get(
        f"{TRUST_BASE}/agent-trust/preview",
        params={"agent": agent_id, "chain": chain},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return r.json()
