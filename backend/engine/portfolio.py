"""Work portfolio: what a gig worker's payment history proves, signed so that a lender can trust it.

The lender gets this summary only after the worker agrees. It never gets the payments themselves.
"""

import hashlib
import time

import jwt
import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from engine.forecast import MONTH

VALID_FOR_SECONDS = 7 * 24 * 60 * 60
GOOD_COVER = 1.5  # Expecting to earn 1.5 times the living cost gives full points.
GOOD_MONTHS = 6
ISSUER = "paytm-prototype"


class PortfolioError(ValueError):
    """The portfolio is fake, changed or expired."""


def work_score(history, expected_month: float, monthly_living_cost: float, weeks_paid: int, weeks_asked: int) -> dict:
    """A score from 0 to 100 that shows workers what helps them. It explains. The safe limit is decided by tests."""
    months = np.asarray(history, dtype=float)[len(history) % MONTH:].reshape(-1, MONTH).sum(axis=1)
    average = max(months.mean(), 1) if len(months) else 1
    parts = {
        "Length of history": len(history) / (GOOD_MONTHS * MONTH),
        "Steady income": 1 - months.std() / average if len(months) > 1 else 0,
        "Earns above living cost": expected_month / (max(monthly_living_cost, 1) * GOOD_COVER),
    }
    if weeks_asked:
        parts["Paid on time"] = weeks_paid / weeks_asked
    parts = {name: round(100 * float(np.clip(value, 0, 1))) for name, value in parts.items()}
    return {"total": round(sum(parts.values()) / len(parts)), "parts": parts}


class PortfolioSigner:
    def __init__(self, secret: str):
        self._key = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(secret.encode()).digest())
        self.public_key = self._key.public_key()

    def sign(self, facts: dict) -> str:
        now = int(time.time())
        return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + VALID_FOR_SECONDS, "facts": facts}, self._key,
                          algorithm="EdDSA")


def verify_portfolio(signed: str, public_key) -> dict:
    """What a lender runs before reading the facts."""
    try:
        return jwt.decode(signed, public_key, algorithms=["EdDSA"], issuer=ISSUER)["facts"]
    except (jwt.InvalidTokenError, KeyError) as error:
        raise PortfolioError(str(error)) from error
