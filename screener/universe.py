"""Universo de acciones de EE. UU. desde Yahoo Finance, agrupadas por sector."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .sec_data import CACHE_DIR

SECTORS_ES = {
    "Consumer Defensive": "Consumo básico",
    "Healthcare": "Salud",
    "Financial Services": "Finanzas y seguros",
    "Utilities": "Servicios públicos",
    "Industrials": "Industria",
    "Energy": "Energía",
    "Basic Materials": "Materiales",
    "Real Estate": "Bienes raíces",
    "Consumer Cyclical": "Consumo discrecional",
    "Communication Services": "Comunicaciones",
    "Technology": "Tecnología",
}
# Bolsas principales de EE. UU. (excluye OTC/pink sheets)
MAJOR_EXCHANGES = {"NYQ", "NMS", "NGM", "NCM", "ASE", "PCX", "BTS"}
UNIVERSE_FILE = CACHE_DIR / "universe.json"
MAX_AGE_HOURS = 24

FIELDS = ("symbol", "longName", "shortName", "marketCap", "regularMarketPrice", "trailingPE", "forwardPE",
          "dividendYield", "fiftyTwoWeekChangePercent", "priceToBook", "averageAnalystRating", "exchange", "regularMarketChangePercent")


def fetch_universe(min_market_cap: float = 2e9) -> list[dict]:
    """Descarga todas las acciones de EE. UU. por sector (una consulta paginada por sector)."""
    import yfinance as yf
    from yfinance import EquityQuery as Q

    rows: list[dict] = []
    for sector in SECTORS_ES:
        q = Q("and", [Q("eq", ["region", "us"]), Q("eq", ["sector", sector]),
                      Q("gte", ["intradaymarketcap", min_market_cap])])
        offset = 0
        while True:
            r = yf.screen(q, size=250, offset=offset, sortField="intradaymarketcap", sortAsc=False)
            quotes = r.get("quotes", [])
            for x in quotes:
                if x.get("quoteType") != "EQUITY" or x.get("exchange") not in MAJOR_EXCHANGES:
                    continue
                row = {k: x.get(k) for k in FIELDS}
                row["name"] = row.pop("longName") or row.pop("shortName", None) or row["symbol"]
                row.pop("shortName", None)
                row["dayChangePercent"] = row.pop("regularMarketChangePercent", None)
                row["sector"] = sector
                row["sector_es"] = SECTORS_ES[sector]
                rows.append(row)
            offset += len(quotes)
            if not quotes or offset >= r.get("total", 0):
                break
            time.sleep(0.3)
    # Quitar clases duplicadas (GOOG/GOOGL): se queda la de mayor valor
    seen, out = set(), []
    for row in sorted(rows, key=lambda r: -(r["marketCap"] or 0)):
        key = (row["name"], row["sector"])
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def load_universe(refresh: bool = False, min_market_cap: float = 2e9) -> tuple[list[dict], float]:
    """Universo en caché (se actualiza cada 24 h). Devuelve (filas, timestamp)."""
    if not refresh and UNIVERSE_FILE.exists():
        data = json.loads(UNIVERSE_FILE.read_text())
        if time.time() - data["ts"] < MAX_AGE_HOURS * 3600 and data.get("min_cap", 0) <= min_market_cap:
            return data["rows"], data["ts"]
    rows = fetch_universe(min_market_cap)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"ts": time.time(), "min_cap": min_market_cap, "rows": rows}
    UNIVERSE_FILE.write_text(json.dumps(data))
    return rows, data["ts"]
