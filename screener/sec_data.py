"""Descarga y limpieza de estados financieros anuales desde la SEC (XBRL companyfacts)."""
from __future__ import annotations

import json
import os
import time
from datetime import date
from pathlib import Path

import requests

# La SEC pide un User-Agent con nombre y correo de contacto.
# Ponlo en la variable de entorno SEC_USER_AGENT, por ejemplo: "Tu Nombre tu@correo.com"
USER_AGENT = os.environ.get("SEC_USER_AGENT", "stock-screener/0.1 personal-research")
CACHE_DIR = Path(os.environ.get("SCREENER_CACHE", Path.home() / ".cache" / "stock_screener"))
CACHE_DAYS = 7

# CIK conocidos, para no depender del mapa de tickers de www.sec.gov.
KNOWN_CIKS = {
    "PG": 80424, "KO": 21344, "WMT": 104169, "JNJ": 200406, "MCK": 927653,
    "BRK.B": 1067983, "BRK-B": 1067983, "CB": 896159, "DUK": 1326160,
    "COR": 1140859, "CAH": 721371, "ISRG": 1035267, "NVDA": 1045810,
    "AMZN": 1018724, "MSFT": 789019, "MRVL": 1835632, "VST": 1692819,
    "SPCX": 1181412, "NVO": 353278,
    "LMT": 936468, "RTX": 101829, "GD": 40533, "NOC": 1133421, "GE": 40545, "CAT": 18230,
    "DE": 315189, "HON": 773840, "ETN": 1551182,
    "MAS": 62996, "HPQ": 47217, "SEIC": 350894, "ALL": 899051, "THG": 944695, "EG": 1095073,
}

KNOWN_ETFS = {"XLP", "XLU", "XLY", "SCHD", "VIG", "VOO", "VYM", "SPY", "QQQ", "VTI"}

# Acciones de clase B cuyo BPA/acciones se reportan en equivalentes de clase A.
SHARE_CLASS_FACTOR = {"BRK.B": 1500, "BRK-B": 1500}

# Conceptos XBRL por métrica, en orden de preferencia.
FLOW = {  # valores de un periodo (anual)
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                "SalesRevenueGoodsNet"],
    "cost_of_revenue": ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "pretax_income": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "interest_expense": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "net_income": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "eps_diluted": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "dividends_paid": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"],
    "shares_diluted": ["WeightedAverageNumberOfDilutedSharesOutstanding",
                       "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
                       "WeightedAverageNumberOfSharesOutstandingBasic"],
}
INSTANT = {  # saldos al cierre del año
    "assets": ["Assets"],
    "current_assets": ["AssetsCurrent"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "liabilities": ["Liabilities"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations",
                       "LongTermDebtAndFinanceLeaseObligations", "DebtAndCapitalLeaseObligations",
                       "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"],
    "equity": ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
}
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "20-F", "40-F", "S-1", "S-1/A", "424B4"}


def _get(url: str) -> dict:
    r = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}, timeout=30)
    r.raise_for_status()
    time.sleep(0.15)  # la SEC permite ~10 peticiones por segundo
    return r.json()


def _cached(name: str, url: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / name
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_DAYS * 86400:
        return json.loads(path.read_text())
    data = _get(url)
    path.write_text(json.dumps(data))
    return data


def ticker_to_cik(ticker: str) -> int:
    t = ticker.upper()
    if t in KNOWN_ETFS:
        raise ValueError(f"{t} es un ETF; el programa evalúa empresas individuales.")
    if t in KNOWN_CIKS:
        return KNOWN_CIKS[t]
    try:
        mapping = _cached("company_tickers.json", "https://www.sec.gov/files/company_tickers.json")
    except requests.HTTPError as e:
        raise ValueError(f"{ticker}: no pude descargar la lista de tickers de la SEC ({e.response.status_code}). "
                       "Define SEC_USER_AGENT con tu nombre y correo, o agrega el CIK a KNOWN_CIKS.") from e
    for row in mapping.values():
        if row["ticker"].upper() == t.replace(".", "-"):
            return int(row["cik_str"])
    raise ValueError(f"No encontré el CIK de {ticker}. Puede ser un ETF o una empresa extranjera sin datos XBRL.")


def company_facts(cik: int) -> dict:
    return _cached(f"facts_{cik}.json", f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")


def _parse(d: str) -> date:
    return date.fromisoformat(d)


def _annual_series(gaap: dict, concepts: list[str], flow: bool) -> dict[int, float]:
    """Devuelve {año_fiscal_por_fecha_de_cierre: valor}, combinando conceptos por prioridad."""
    out: dict[int, tuple[int, str, float]] = {}  # año -> (prioridad, filed, valor)
    for prio, concept in enumerate(concepts):
        node = gaap.get(concept)
        if not node:
            continue
        for unit, rows in node["units"].items():
            if not (unit.startswith("USD") or unit == "shares"):
                continue
            for r in rows:
                if r.get("form") not in ANNUAL_FORMS:
                    continue
                end = _parse(r["end"])
                if flow:
                    if "start" not in r:
                        continue
                    days = (end - _parse(r["start"])).days
                    if not 350 <= days <= 380:
                        continue
                elif r.get("fp") not in (None, "FY"):
                    continue
                year = end.year if end.month > 3 else end.year - 1  # cierres ene-mar cuentan como el año anterior
                key = (prio, r.get("filed", ""))
                cur = out.get(year)
                # menor prioridad gana; con la misma, el dato presentado más recientemente
                if cur is None or prio < cur[0] or (prio == cur[0] and r.get("filed", "") > cur[1]):
                    out[year] = (prio, r.get("filed", ""), float(r["val"]))
    return {y: v[2] for y, v in sorted(out.items())}


def _adjust_splits(data: dict) -> None:
    """Corrige splits: los 10-K viejos reportan acciones y BPA antes del split.
    Si las acciones saltan más de 1.8x (o caen a menos de 0.55x) de un año a otro, ajusta los años anteriores."""
    sh = data["shares_diluted"]
    orig = dict(sh)
    years = sorted(sh)
    factor = 1.0
    for prev, cur in reversed(list(zip(years, years[1:]))):
        ratio = orig[cur] / orig[prev] if orig[prev] else 1
        if 1.8 < ratio <= 50:
            factor *= round(ratio)
        elif 1 / 50 <= ratio < 0.55:
            factor /= round(1 / ratio)
        if factor != 1.0:
            sh[prev] = orig[prev] * factor
            if prev in data["eps_diluted"]:
                data["eps_diluted"][prev] /= factor


def annual_financials(ticker: str) -> tuple[str, dict[str, dict[int, float]]]:
    """Nombre de la empresa y {métrica: {año: valor}}."""
    facts = company_facts(ticker_to_cik(ticker))
    gaap = facts.get("facts", {}).get("us-gaap")
    if not gaap:
        raise ValueError(f"{ticker}: no reporta en US-GAAP (probablemente IFRS o ETF); no soportado aún.")
    data = {k: _annual_series(gaap, v, True) for k, v in FLOW.items()}
    data.update({k: _annual_series(gaap, v, False) for k, v in INSTANT.items()})
    if len(data["net_income"]) < 3 and len(data["revenue"]) < 3:
        raise ValueError(f"{ticker}: menos de 3 años de reportes anuales (empresa nueva o solo reportes "
                         "trimestrales); no se puede evaluar con estas estrategias.")
    _adjust_splits(data)
    # Ganancia bruta derivada si no se reporta directamente
    for y, rev in data["revenue"].items():
        if y not in data["gross_profit"] and y in data["cost_of_revenue"]:
            data["gross_profit"][y] = rev - data["cost_of_revenue"][y]
    return facts.get("entityName", ticker), data
