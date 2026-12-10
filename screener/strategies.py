"""Graham (filtro de seguridad), Buffett (puntaje de calidad) y Piotroski (alerta)."""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean, pstdev

from . import config


@dataclass
class Check:
    name: str
    passed: bool | None          # None = sin datos suficientes
    detail: str


@dataclass
class Result:
    strategy: str
    score: float
    max_score: float
    verdict: str
    checks: list[Check] = field(default_factory=list)


def _last(series: dict[int, float], n: int) -> list[tuple[int, float]]:
    return sorted(series.items())[-n:]


def _val(series: dict[int, float], year: int) -> float | None:
    return series.get(year)


def _fmt_pct(x: float | None) -> str:
    return "s/d" if x is None else f"{x*100:.1f}%"


# ---------------------------------------------------------------- Graham
def graham(d: dict, price: float | None) -> Result:
    c = config.GRAHAM
    checks: list[Check] = []
    latest = max(d["revenue"]) if d["revenue"] else (max(d["net_income"]) if d["net_income"] else None)

    rev = _val(d["revenue"], latest) if latest else None
    checks.append(Check("Tamaño (ventas)", None if rev is None else rev >= c["min_revenue"],
                        "s/d" if rev is None else f"{rev/1e9:.1f} mil millones USD"))

    ca, cl = _val(d["current_assets"], latest), _val(d["current_liabilities"], latest)
    cr = ca / cl if ca and cl else None
    checks.append(Check("Liquidez (activo/pasivo corriente)", None if cr is None else cr >= c["min_current_ratio"],
                        "no aplica (aseguradora/holding)" if cr is None else f"{cr:.2f}"))

    ni_avg = mean(v for _, v in _last(d["net_income"], 3)) if len(d["net_income"]) >= 3 else None
    ltd = _val(d["long_term_debt"], latest) if latest else None
    if ltd is None and d["long_term_debt"]:
        ltd = _last(d["long_term_debt"], 1)[0][1]
    if ltd is None:
        checks.append(Check("Deuda pagable con ganancias", None, "deuda no reportada en formato estándar"))
    elif ni_avg and ni_avg > 0:
        de = ltd / ni_avg
        checks.append(Check("Deuda pagable con ganancias", de <= c["max_debt_to_earnings"], f"{de:.1f} años de ganancia"))
    else:
        checks.append(Check("Deuda pagable con ganancias", False if ni_avg is not None else None, "ganancia promedio <= 0"))

    yrs = c["years_profitable"]
    ni = _last(d["net_income"], yrs)
    if ni:
        ok = all(v > 0 for _, v in ni)
        checks.append(Check(f"Ganancias {yrs} años", ok if len(ni) >= yrs else (False if not ok else None),
                            f"{sum(v > 0 for _, v in ni)}/{len(ni)} años con ganancia"))
    else:
        checks.append(Check(f"Ganancias {yrs} años", None, "s/d"))

    yrs = c["years_dividends"]
    div = _last(d["dividends_paid"], yrs)
    paid = sum(v > 0 for _, v in div)
    checks.append(Check(f"Dividendo {yrs} años", paid >= yrs if div else False,
                        f"{paid}/{len(div)} años con dividendo" if div else "no paga dividendo"))

    eps = sorted(d["eps_diluted"].items())
    if len(eps) >= 8:
        start = mean(v for _, v in eps[-10:][:3])
        end = mean(v for _, v in eps[-3:])
        g = (end / start - 1) if start > 0 else None
        checks.append(Check("Crecimiento BPA ~10 años", None if g is None else g >= c["min_eps_growth_10y"], _fmt_pct(g)))
    else:
        checks.append(Check("Crecimiento BPA ~10 años", None, "pocos años de historia"))

    if price and len(eps) >= 3:
        e3 = mean(v for _, v in eps[-3:])
        pe = price / e3 if e3 > 0 else None
        checks.append(Check("P/E sobre BPA de 3 años", None if pe is None else pe <= c["max_pe_3y"],
                            "BPA negativo" if pe is None else f"{pe:.1f}"))
    else:
        checks.append(Check("P/E sobre BPA de 3 años", None, "sin precio"))

    evaluated = [x for x in checks if x.passed is not None]
    passed = sum(x.passed for x in evaluated)
    ratio = passed / len(evaluated) if evaluated else 0
    verdict = "PASA" if ratio >= c["pass_ratio"] else "NO PASA"
    return Result("Graham", passed, len(evaluated), verdict, checks)


# ---------------------------------------------------------------- Buffett
def _tier(x: float | None, tiers: list[tuple[float, float]]) -> float:
    """tiers = [(umbral, fracción_de_puntos)], de mejor a peor."""
    if x is None:
        return 0.0
    for thr, frac in tiers:
        if x >= thr:
            return frac
    return 0.0


def buffett(d: dict, price: float | None) -> Result:
    w = config.BUFFETT["weights"]
    checks: list[Check] = []
    score = 0.0

    # 1. ROIC promedio 5 años (después de impuestos)
    roics = []
    for y, oi in _last(d["operating_income"] or d["pretax_income"], 5):
        eq = d["equity"].get(y)
        debt = d["long_term_debt"].get(y, 0)
        cash = d["cash"].get(y, 0)
        ic = (eq or 0) + debt - cash
        if ic > 0:
            roics.append(oi * (1 - config.TAX_RATE) / ic)
    roic = mean(roics) if roics else None
    pts = w["roic"] * _tier(roic, [(0.20, 1), (0.15, .8), (0.10, .5), (0.07, .25)])
    score += pts
    checks.append(Check("ROIC promedio 5 años", roic is not None and roic >= 0.15, f"{_fmt_pct(roic)} → {pts:.0f}/{w['roic']}"))

    # 2. Estabilidad del margen neto (10 años)
    margins = [d["net_income"][y] / r for y, r in _last(d["revenue"], 10) if y in d["net_income"] and r > 0]
    if len(margins) >= 5 and mean(margins) > 0:
        cv = pstdev(margins) / mean(margins)
        neg = sum(m <= 0 for m in margins)
        frac = 0 if neg else _tier(-cv, [(-0.15, 1), (-0.25, .7), (-0.40, .4)])
        detail = f"margen prom. {_fmt_pct(mean(margins))}, variación {cv:.2f}"
    else:
        frac, detail = 0, "pocos datos o margen negativo"
    pts = w["stability"] * frac
    score += pts
    checks.append(Check("Margen estable", frac >= .7, f"{detail} → {pts:.0f}/{w['stability']}"))

    # 3. Deuda vs. ganancias
    ni3 = [v for _, v in _last(d["net_income"], 3)]
    ltd = _last(d["long_term_debt"], 1)[0][1] if d["long_term_debt"] else None
    if ltd is None:
        frac, detail = 0.5, "deuda no reportada en formato estándar (revisar manualmente)"
    elif ni3 and mean(ni3) > 0:
        yrs = ltd / mean(ni3)
        frac = 1 if yrs <= 2 else .6 if yrs <= 4 else .25 if yrs <= 6 else 0
        detail = f"{yrs:.1f} años de ganancia"
    else:
        frac, detail = 0, "sin ganancias para pagarla"
    pts = w["debt"] * frac
    score += pts
    checks.append(Check("Deuda baja", frac >= .6, f"{detail} → {pts:.0f}/{w['debt']}"))

    # 4. Flujo de caja libre real (5 años)
    fcfs, conv = [], []
    for y, cfo in _last(d["cfo"], 5):
        fcf = cfo - d["capex"].get(y, 0)
        fcfs.append(fcf)
        ni = d["net_income"].get(y)
        if ni and ni > 0:
            conv.append(fcf / ni)
    if fcfs:
        all_pos = all(f > 0 for f in fcfs)
        c = mean(conv) if conv else 0
        frac = (0.5 if all_pos else 0) + (0.5 if c >= 0.8 else 0.25 if c >= 0.5 else 0)
        detail = f"FCF positivo {sum(f > 0 for f in fcfs)}/{len(fcfs)} años, FCF/ganancia {c:.2f}"
    else:
        frac, detail = 0, "s/d"
    pts = w["fcf"] * frac
    score += pts
    checks.append(Check("Genera caja", frac >= .75, f"{detail} → {pts:.0f}/{w['fcf']}"))

    # 5. Crecimiento constante de la ganancia
    ni = _last(d["net_income"], 10)
    if len(ni) >= 5 and ni[0][1] > 0 and ni[-1][1] > 0:
        n = ni[-1][0] - ni[0][0]
        cagr = (ni[-1][1] / ni[0][1]) ** (1 / n) - 1 if n else None
        frac = _tier(cagr, [(0.10, 1), (0.07, .75), (0.04, .5), (0.0, .25)])
        detail = f"crecimiento anual {_fmt_pct(cagr)} en {n} años"
    else:
        frac, detail = 0, "pérdidas o poca historia"
    pts = w["growth"] * frac
    score += pts
    checks.append(Check("Ganancia que crece", frac >= .5, f"{detail} → {pts:.0f}/{w['growth']}"))

    # 6. Precio justo: rendimiento del flujo de caja libre
    shares = None
    if d["shares_diluted"]:
        sy, sv = _last(d["shares_diluted"], 1)[0]
        if d["net_income"] and sy >= max(d["net_income"]) - 1:
            shares = sv
    if price and shares and fcfs:
        fcf_yield = fcfs[-1] / (price * shares)
        frac = _tier(fcf_yield, [(0.06, 1), (0.045, .75), (0.03, .5), (0.02, .25)])
        detail = f"rendimiento FCF {_fmt_pct(fcf_yield)}"
    else:
        frac, detail = 0, "sin precio o sin acciones"
    pts = w["price"] * frac
    score += pts
    checks.append(Check("Precio razonable", frac >= .5, f"{detail} → {pts:.0f}/{w['price']}"))

    verdict = "CALIDAD" if score >= config.BUFFETT["candidate_score"] else "NO"
    return Result("Buffett", round(score), 100, verdict, checks)


# ---------------------------------------------------------------- Piotroski
def piotroski(d: dict) -> Result:
    years = sorted(set(d["net_income"]) & set(d["assets"]))
    checks: list[Check] = []
    if len(years) < 3:
        return Result("Piotroski", 0, 0, "SIN DATOS", [Check("Historia", None, "se necesitan 3 años")])
    y, p, pp = years[-1], years[-2], years[-3]

    def roa(yr, prev):
        return d["net_income"][yr] / d["assets"][prev]

    def ratio(num, den, yr):
        a, b = d[num].get(yr), d[den].get(yr)
        return a / b if a is not None and b else None

    roa_y, roa_p = roa(y, p), roa(p, pp)
    cfo = d["cfo"].get(y)
    checks.append(Check("Ganancia positiva (ROA > 0)", roa_y > 0, _fmt_pct(roa_y)))
    checks.append(Check("Flujo operativo positivo", None if cfo is None else cfo > 0, "s/d" if cfo is None else f"{cfo/1e9:.2f} mm"))
    checks.append(Check("ROA mejora", roa_y > roa_p, f"{_fmt_pct(roa_p)} → {_fmt_pct(roa_y)}"))
    checks.append(Check("Caja > ganancia contable", None if cfo is None else cfo > d["net_income"][y], "calidad de la ganancia"))

    if y in d["long_term_debt"] or p in d["long_term_debt"]:
        lev_y = d["long_term_debt"].get(y, 0) / d["assets"][y]
        lev_p = d["long_term_debt"].get(p, 0) / d["assets"][p]
        checks.append(Check("Deuda/activos baja o igual", lev_y <= lev_p, f"{_fmt_pct(lev_p)} → {_fmt_pct(lev_y)}"))
    else:
        checks.append(Check("Deuda/activos baja o igual", None, "deuda no reportada en formato estándar"))

    cr_y, cr_p = ratio("current_assets", "current_liabilities", y), ratio("current_assets", "current_liabilities", p)
    checks.append(Check("Liquidez mejora", None if cr_y is None or cr_p is None else cr_y > cr_p,
                        "no aplica" if cr_y is None or cr_p is None else f"{cr_p:.2f} → {cr_y:.2f}"))

    sh_y, sh_p = d["shares_diluted"].get(y), d["shares_diluted"].get(p)
    checks.append(Check("No emitió acciones nuevas", None if not sh_y or not sh_p else sh_y <= sh_p * 1.005,
                        "s/d" if not sh_y or not sh_p else f"{sh_p/1e6:.0f}M → {sh_y/1e6:.0f}M"))

    gm_y, gm_p = ratio("gross_profit", "revenue", y), ratio("gross_profit", "revenue", p)
    checks.append(Check("Margen bruto mejora", None if gm_y is None or gm_p is None else gm_y > gm_p,
                        "no aplica" if gm_y is None or gm_p is None else f"{_fmt_pct(gm_p)} → {_fmt_pct(gm_y)}"))

    r_y, r_p = d["revenue"].get(y), d["revenue"].get(p)
    if r_y and r_p:
        at_y, at_p = r_y / d["assets"][p], r_p / d["assets"][pp]
        checks.append(Check("Rotación de activos mejora", at_y > at_p, f"{at_p:.2f} → {at_y:.2f}"))
    else:
        checks.append(Check("Rotación de activos mejora", None, "s/d"))

    evaluated = [c for c in checks if c.passed is not None]
    score = sum(c.passed for c in evaluated)
    # escalar a 9 si alguna regla no aplica
    scaled = round(score * 9 / len(evaluated)) if evaluated else 0
    cfg = config.PIOTROSKI
    verdict = "SANA" if scaled >= cfg["healthy"] else "ALERTA" if scaled <= cfg["weak"] else "NEUTRAL"
    return Result("Piotroski", scaled, 9, verdict, checks)


def final_verdict(g: Result, b: Result, p: Result) -> str:
    good = [g.verdict == "PASA", b.verdict == "CALIDAD", p.verdict == "SANA"]
    if p.verdict == "ALERTA":
        return "EVITAR (finanzas empeorando)"
    if sum(good) == 3:
        return "CANDIDATO FUERTE"
    if b.verdict == "CALIDAD" and sum(good) == 2:
        return "CANDIDATO"
    if b.verdict == "CALIDAD":
        return "BUENA EMPRESA, REVISAR PRECIO/RIESGO"
    return "NO CUMPLE"
