"""Mi lista de acciones (archivo JSON local) y cotizaciones para tickers fuera del universo."""
from __future__ import annotations

import json
from pathlib import Path

from .universe import SECTORS_ES

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MY_FILE = DATA_DIR / "mis_acciones.json"
DEFAULT = ["COR", "NVO", "ISRG", "NVDA", "SHAZ", "VST", "AMZN", "VOO", "MSFT", "MRVL"]


def load_my() -> list[str]:
    if MY_FILE.exists():
        return json.loads(MY_FILE.read_text())
    return list(DEFAULT)


def save_my(tickers: list[str]) -> list[str]:
    DATA_DIR.mkdir(exist_ok=True)
    clean = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    MY_FILE.write_text(json.dumps(clean, indent=2))
    return clean


def quote(ticker: str) -> dict | None:
    """Cotización básica de Yahoo para un ticker (ETFs, extranjeras, pequeñas)."""
    import yfinance as yf
    try:
        t = yf.Ticker(ticker.replace(".", "-"))
        fi = t.fast_info
        price = fi.last_price
        if price is None:
            return None
        info = {}
        try:
            info = t.info or {}
        except Exception:
            pass
        sector = info.get("sector")
        yc = fi.year_change
        return {
            "symbol": ticker, "name": info.get("longName") or info.get("shortName") or ticker,
            "regularMarketPrice": price, "marketCap": fi.market_cap,
            "trailingPE": info.get("trailingPE"),
            "dividendYield": info.get("dividendYield") or (info.get("yield") * 100 if info.get("yield") else None),
            "fiftyTwoWeekChangePercent": yc * 100 if yc is not None else None,
            "averageAnalystRating": info.get("averageAnalystRating"),
            "dayChangePercent": (price / fi.previous_close - 1) * 100 if fi.previous_close else None,
            "sector": sector, "sector_es": SECTORS_ES.get(sector, "ETF / fondo" if info.get("quoteType") == "ETF" else "Otro"),
            "quoteType": info.get("quoteType"),
        }
    except Exception:
        return None
