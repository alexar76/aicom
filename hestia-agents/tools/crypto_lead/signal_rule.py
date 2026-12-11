"""BTC momentum and relative altcoin turnover, measured on closed one-minute bars."""

from decimal import Decimal
from math import fsum, isclose
from typing import NamedTuple


class Features(NamedTuple):
    btc_return: float
    alt_return: float
    relative_volume: float

    @property
    def btc(self):
        return round(self.btc_return, 14) >= 0.003

    @property
    def volume(self):
        return round(self.relative_volume, 14) >= 2.0

    @property
    def lagging(self):
        return round(self.alt_return, 14) <= 0.003

    @property
    def signal(self):
        return self.btc and self.volume and self.lagging


def features(btc_close, alt_close, quote_volume, i):
    """Inputs align by minute, with at least 65 complete contiguous bars up to i."""
    if i < 64:
        raise ValueError("need 65 complete minutes")
    previous = fsum(quote_volume[i - 64 : i - 4])
    recent = fsum(quote_volume[i - 4 : i + 1])
    return Features(
        btc_close[i] / btc_close[i - 5] - 1,
        alt_close[i] / alt_close[i - 5] - 1,
        12 * recent / previous if previous else 0.0,
    )


HORIZONS = (15, 30, 60)
ALTS = ("SOLUSDT", "ETHUSDT", "XRPUSDT", "DOGEUSDT")


def hit(entry, close):
    target = entry * 1.01
    if isclose(close, target, rel_tol=1e-14):
        return Decimal(str(close)) >= Decimal(str(entry)) * Decimal("1.01")
    return close >= target
