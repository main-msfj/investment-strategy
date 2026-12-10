"""Comparación de inversionistas: métricas en común (cada uno con su umbral) y métricas propias.

Inversionistas: Buffett, Graham, Piotroski, Greenblatt y Minervini.
Los sectores de "seguridad y resiliencia" de Michael Cembalest quedan como filtro aparte (no como inversionista).
Las notas van de 0 a 10.
"""
from __future__ import annotations

from statistics import mean

from . import config
from .strategies import Result, _last

# Filtro aparte: sectores de "seguridad y resiliencia" (Cembalest, J.P. Morgan): defensa, aeroespacial,
# manufactura, red eléctrica / energía, agricultura y salud.
RESILIENCE = {"Industrials", "Utilities", "Healthcare", "Energy", "Basic Materials"}

INVESTORS = [
    {"id": "buffett", "name": "Warren Buffett", "initials": "WB", "color": "#1f6f4a", "style": "Calidad a precio justo"},
    {"id": "graham", "name": "Benjamin Graham", "initials": "BG", "color": "#3b5bab", "style": "Seguridad y margen de error"},
    {"id": "piotroski", "name": "Joseph Piotroski", "initials": "JP", "color": "#8a4fb0", "style": "¿Mejora o empeora?"},
    {"id": "greenblatt", "name": "Joel Greenblatt", "initials": "JG", "color": "#c4622d", "style": "Fórmula mágica: buena y barata"},
    {"id": "minervini", "name": "Mark Minervini", "initials": "MM", "color": "#0f7c8c", "style": "Tendencia y momento de entrada"},
]


def _cell(status, text):
    return {"status": status, "text": text}  # status: True / False / None (no lo usa)


def _pct(x):
    return "s/d" if x is None else f"{x*100:.1f}%"


def common_values(d: dict, price: float | None) -> dict:
    eps = sorted(d["eps_diluted"].items())
    eps_last = eps[-1][1] if eps else None
    pe = price / eps_last if price and eps_last and eps_last > 0 else None

    ni3 = [v for _, v in _last(d["net_income"], 3)]
    ltd = _last(d["long_term_debt"], 1)[0][1] if d["long_term_debt"] else None
    debt_years = ltd / mean(ni3) if ltd is not None and ni3 and mean(ni3) > 0 else None

    roics = []
    for y, oi in _last(d["operating_income"] or d["pretax_income"], 5):
        ic = (d["equity"].get(y) or 0) + d["long_term_debt"].get(y, 0) - d["cash"].get(y, 0)
        if ic > 0:
            roics.append(oi * (1 - config.TAX_RATE) / ic)
    roic = mean(roics) if roics else None

    ni10 = _last(d["net_income"], 10)
    profit = (sum(v > 0 for _, v in ni10), len(ni10))
    fcfs = [cfo - d["capex"].get(y, 0) for y, cfo in _last(d["cfo"], 5)]
    fcf = (sum(f > 0 for f in fcfs), len(fcfs))

    # Greenblatt: rendimiento de ganancias = EBIT / valor empresa
    ebit = _last(d["operating_income"] or d["pretax_income"], 1)
    shares = _last(d["shares_diluted"], 1)
    ey = None
    if price and ebit and shares and d["net_income"] and shares[0][0] >= max(d["net_income"]) - 1:
        ev = price * shares[0][1] + (ltd or 0) - (_last(d["cash"], 1)[0][1] if d["cash"] else 0)
        if ev > 0:
            ey = ebit[0][1] / ev

    # Crecimiento del BPA a 5 años y PEG
    growth = None
    if len(eps) >= 6 and eps[-6][1] > 0 and eps[-1][1] > 0:
        growth = (eps[-1][1] / eps[-6][1]) ** (1 / 5) - 1
    peg = pe / (growth * 100) if pe and growth and growth > 0 else None
    return {"pe": pe, "debt_years": debt_years, "roic": roic, "profit": profit, "fcf": fcf,
            "ey": ey, "growth5": growth, "peg": peg}


def _find(res: Result, name_start: str):
    for c in res.checks:
        if c.name.startswith(name_start):
            return c
    return None


def eps_growth(d: dict) -> tuple[float | None, float | None]:
    """Crecimiento del BPA del último año y del año anterior."""
    eps = sorted(d["eps_diluted"].items())[-3:]
    gr = [(b / a - 1) if a > 0 and b is not None else None for (_, a), (_, b) in zip(eps, eps[1:])]
    gr = [None] * (2 - len(gr)) + gr
    return gr[-1], gr[-2]


def compare(d: dict, price: float | None, sector: str | None, g: Result, b: Result, p: Result,
            trend: dict | None = None) -> dict:
    v = common_values(d, price)
    g1, g0 = eps_growth(d)
    pe, dy, roic, (pp, pn), (fp, fn), ey = v["pe"], v["debt_years"], v["roic"], v["profit"], v["fcf"], v["ey"]
    pe_t = "s/d" if pe is None else f"P/E {pe:.1f}"
    dy_t = "s/d" if dy is None else f"{dy:.1f} años"

    def thr(x, ok, label):
        return _cell(None if x is None else ok, label)

    rows = []
    # 1. Precio
    rows.append({"label": "Precio / valoración", "value": pe_t, "cells": {
        "buffett": thr(pe, pe is not None and pe <= 25, f"{pe_t} · quiere ≤ 25"),
        "graham": thr(pe, pe is not None and pe <= 15, f"{pe_t} · quiere ≤ 15"),
        "piotroski": _cell(None, "No mira el precio"),
        "greenblatt": thr(ey, ey is not None and ey >= 0.08, f"EBIT/valor {_pct(ey)} · quiere ≥ 8%"),
        "minervini": _cell(None, "No mira el P/E: mira la tendencia del precio"),
    }})
    # 2. Deuda
    pio_lev = _find(p, "Deuda/activos")
    rows.append({"label": "Deuda", "value": dy_t, "cells": {
        "buffett": thr(dy, dy is not None and dy <= 3, f"{dy_t} de ganancia · quiere ≤ 3"),
        "graham": thr(dy, dy is not None and dy <= config.GRAHAM["max_debt_to_earnings"], f"{dy_t} · quiere ≤ {config.GRAHAM['max_debt_to_earnings']:.0f}"),
        "piotroski": _cell(pio_lev.passed if pio_lev else None, f"Deuda/activos {pio_lev.detail}" if pio_lev else "s/d"),
        "greenblatt": _cell(None, "No la mira directamente"),
        "minervini": _cell(None, "No la mira"),
    }})
    # 3. Rentabilidad
    pio_roa = _find(p, "Ganancia positiva")
    rows.append({"label": "Rentabilidad", "value": f"ROIC {_pct(roic)}", "cells": {
        "buffett": thr(roic, roic is not None and roic >= 0.15, f"ROIC {_pct(roic)} · quiere ≥ 15%"),
        "graham": _cell(None, "No la usa"),
        "piotroski": _cell(pio_roa.passed if pio_roa else None, f"ROA {pio_roa.detail} · quiere > 0" if pio_roa else "s/d"),
        "greenblatt": thr(roic, roic is not None and roic >= 0.20, f"ROIC {_pct(roic)} · quiere ≥ 20%"),
        "minervini": _cell(None, "No la usa"),
    }})
    # 4. Constancia
    rows.append({"label": "Ganancias constantes", "value": f"{pp}/{pn} años", "cells": {
        "buffett": _cell(pp >= 9 if pn else None, f"{pp}/{pn} años con ganancia · quiere ≥ 9"),
        "graham": _cell(pp >= 10 if pn >= 10 else (False if pp < pn else None), f"{pp}/{pn} · quiere 10/10"),
        "piotroski": _cell(None, "Solo mira el último año"),
        "greenblatt": _cell(None, "No la usa"),
        "minervini": _cell(None if g1 is None else g1 >= 0.20, f"BPA último año {_pct(g1)} · quiere ≥ 20% y acelerando"),
    }})
    # 5. Flujo de caja
    pio_cfo = _find(p, "Flujo operativo")
    rows.append({"label": "Flujo de caja", "value": f"FCF + {fp}/{fn} años", "cells": {
        "buffett": _cell(fp == fn if fn else None, f"FCF positivo {fp}/{fn} años · quiere todos"),
        "graham": _cell(None, "No lo usa"),
        "piotroski": _cell(pio_cfo.passed if pio_cfo else None, f"Flujo operativo {pio_cfo.detail}" if pio_cfo else "s/d"),
        "greenblatt": _cell(None, "No lo usa"),
        "minervini": _cell(None, "No lo usa"),
    }})

    common_names = {"ROIC promedio 5 años", "Deuda baja", "Genera caja", "Deuda pagable con ganancias", "Ganancias 10 años",
                    "P/E sobre BPA de 3 años", "Ganancia positiva (ROA > 0)", "Flujo operativo positivo", "Deuda/activos baja o igual"}

    def own(res: Result):
        return [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in res.checks if c.name not in common_names]

    # Greenblatt (0-10)
    gb_ey = 0 if ey is None else 5 if ey >= .10 else 3.5 if ey >= .07 else 2 if ey >= .05 else 1 if ey >= .03 else 0
    gb_roic = 0 if roic is None else 5 if roic >= .25 else 3.5 if roic >= .15 else 2 if roic >= .10 else 0
    greenblatt_own = [
        {"name": "Rendimiento de ganancias (EBIT / valor empresa)", "passed": None if ey is None else ey >= .08, "detail": f"{_pct(ey)} → {gb_ey}/5"},
        {"name": "Retorno sobre capital (ROIC)", "passed": None if roic is None else roic >= .20, "detail": f"{_pct(roic)} → {gb_roic}/5"},
        {"name": "Idea", "passed": None, "detail": "Comprar negocios buenos (ROIC alto) cuando están baratos (EBIT/valor alto)"},
    ]

    # Minervini (0-10): plantilla de tendencia (8 reglas → 7 puntos) + ganancias que crecen y aceleran (3 puntos)
    t_pts = round(trend["passed"] / trend["total"] * 7, 2) if trend else 0
    e_pts = 0 if g1 is None else 1.5 if g1 >= .20 else .75 if g1 >= .10 else 0
    a_pts = 1.5 if g1 is not None and g0 is not None and g1 > g0 and g1 > 0 else 0
    if trend:
        minervini_own = [{"name": c["name"], "passed": c["passed"], "detail": c["detail"]} for c in trend["checks"]]
        minervini_own.insert(0, {"name": "Plantilla de tendencia", "passed": trend["passed"] == trend["total"],
                                 "detail": f"{trend['passed']}/{trend['total']} reglas → {t_pts:g}/7 (él solo compra con 8/8)"})
    else:
        minervini_own = [{"name": "Plantilla de tendencia", "passed": None, "detail": "Sin historial de precios de 1 año"}]
    minervini_own.append({"name": "Ganancias acelerando", "passed": None if g1 is None or g0 is None else g1 > g0 and g1 > 0,
                          "detail": f"BPA {_pct(g0)} → {_pct(g1)} → {e_pts + a_pts:g}/3"})

    investors = []
    scores = {
        "buffett": b.score / 10,
        "graham": (g.score / g.max_score * 10) if g.max_score else 0,
        "piotroski": p.score / 9 * 10 if p.max_score else 0,
        "greenblatt": gb_ey + gb_roic,
        "minervini": t_pts + e_pts + a_pts,
    }
    owns = {"buffett": own(b), "graham": own(g), "piotroski": own(p), "greenblatt": greenblatt_own, "minervini": minervini_own}
    for inv in INVESTORS:
        sc = round(scores[inv["id"]], 1)
        investors.append({**inv, "score": sc, "own": owns[inv["id"]],
                          "opinion": "Compraría" if sc >= 7 else "Lo pensaría" if sc >= 5 else "No compraría"})
    avg = round(mean(i["score"] for i in investors), 1)
    yes = sum(i["score"] >= 7 for i in investors)
    return {"investors": investors, "common": rows, "consensus": {"avg": avg, "yes": yes, "total": len(investors)},
            "values": {k: v[k] for k in ("pe", "peg", "ey", "growth5")},
            "resilient_sector": sector in RESILIENCE if sector else None}
