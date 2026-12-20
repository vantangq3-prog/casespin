"""Server-side currency configuration shared by API and game services.

The existing project conversion (1 GRAM = 33 Telegram Stars) is retained as
the default. Override STARS_PER_GRAM in Render only when the owner approves
a different rate. This rate is for display/value conversion; it does not
create a Stars wallet top-up or authorize a Stars-denominated purchase.
"""
import os
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

try:
    _rate = Decimal(os.getenv("STARS_PER_GRAM", "33.0"))
except InvalidOperation as exc:
    raise RuntimeError("STARS_PER_GRAM must be a positive decimal") from exc

if not _rate.is_finite() or _rate <= 0:
    raise RuntimeError("STARS_PER_GRAM must be a positive decimal")

# Compatibility for existing code paths that use float arithmetic.
STARS_PER_GRAM = float(_rate)
STARS_PER_GRAM_DECIMAL = _rate

CURRENCY_RULES = {
    "GRAM": {"code": "GRAM", "decimals": 2, "minimum_bet": "0.1", "telegram_payment_decimals": None},
    "STARS": {"code": "STARS", "decimals": 2, "minimum_bet": "0.1", "telegram_payment_decimals": 0},
}
SUPPORTED_CURRENCIES = frozenset(CURRENCY_RULES)

def gram_to_stars(value):
    """Convert a GRAM catalogue value to a whole-Star display price.

    This is catalogue/display conversion only, not a Telegram invoice amount
    and not permission to debit the Stars wallet.
    """
    amount = Decimal(str(value))
    if amount < 0:
        raise ValueError("Currency amount cannot be negative")
    return int((amount * STARS_PER_GRAM_DECIMAL).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def stars_to_gram(value):
    """Convert an explicit Stars catalogue value to a GRAM display value."""
    amount = Decimal(str(value))
    if amount < 0:
        raise ValueError("Currency amount cannot be negative")
    return (amount / STARS_PER_GRAM_DECIMAL).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
