"""Evaluación de un ticker con las tres estrategias."""
from __future__ import annotations

from dataclasses import asdict

from .sec_data import SHARE_CLASS_FACTOR, annual_financials
from .investors import compare
from .strategies import buffett, final_verdict, graham, piotroski


def evaluate(ticker: str, price: float | None, sector: str | None = None, trend: dict | None = None) -> dict:
    ticker = ticker.upper()
    name, d = annual_financials(ticker)
    eq_price = price * SHARE_CLASS_FACTOR.get(ticker, 1) if price else None
    g, b, p = graham(d, eq_price), buffett(d, eq_price), piotroski(d)
    years = sorted(set(d["revenue"]) | set(d["net_income"]))[-10:]
    history = []
    for y in years:
        cfo, capex = d["cfo"].get(y), d["capex"].get(y, 0)
        rev, ni = d["revenue"].get(y), d["net_income"].get(y)
        history.append({"year": y, "revenue": rev, "net_income": ni,
                        "net_margin": ni / rev if ni is not None and rev else None,
                        "fcf": cfo - capex if cfo is not None else None,
                        "eps": d["eps_diluted"].get(y), "dividends": d["dividends_paid"].get(y),
                        "long_term_debt": d["long_term_debt"].get(y), "equity": d["equity"].get(y)})
    return {"ticker": ticker, "name": name, "price": price, "graham": g, "buffett": b,
            "piotroski": p, "verdict": final_verdict(g, b, p), "last_year": max(d["net_income"] or [0]),
            "history": history, "comparison": compare(d, eq_price, sector, g, b, p, trend)}


def to_json(row: dict) -> dict:
    out = dict(row)
    for k in ("graham", "buffett", "piotroski"):
        out[k] = asdict(row[k])
    return out


def evaluate_many(prices: dict[str, float | None], sectors: dict[str, str] | None = None,
                  trends: dict[str, dict] | None = None) -> tuple[list[dict], list[tuple[str, str]]]:
    rows, errors = [], []
    for t, price in prices.items():
        try:
            rows.append(evaluate(t, price, (sectors or {}).get(t), (trends or {}).get(t)))
        except Exception as e:  # ETF, IFRS, empresa nueva, sin datos...
            errors.append((t, str(e)))
    rows.sort(key=lambda r: (-r["buffett"].score, -r["piotroski"].score))
    return rows, errors
