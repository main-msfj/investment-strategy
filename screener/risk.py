"""Volatilidad y stop-loss sugerido a partir del historial de precios de Yahoo Finance."""
from __future__ import annotations

import math
import time

ATR_MULT = 3.0   # stop = precio - 3 × ATR(14), mínimo 8%, máximo 35%
MIN_STOP, MAX_STOP = 0.08, 0.35
_cache: dict[str, tuple[float, dict]] = {}


def _atr(h, n=14):
    import pandas as pd
    prev = h["Close"].shift(1)
    tr = pd.concat([h["High"] - h["Low"], (h["High"] - prev).abs(), (h["Low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def _simulate_trailing(close, pct: float) -> dict | None:
    """Compra hace ~1 año y aplica un stop móvil de `pct` bajo el máximo alcanzado."""
    if len(close) < 30:
        return None
    entry = float(close.iloc[0])
    peak = entry
    for date, c in close.items():
        c = float(c)
        peak = max(peak, c)
        if c <= peak * (1 - pct):
            return {"exited": True, "date": date.strftime("%Y-%m-%d"), "exit_price": c,
                    "result_pct": (c / entry - 1) * 100, "hold_pct": (float(close.iloc[-1]) / entry - 1) * 100}
    return {"exited": False, "result_pct": (float(close.iloc[-1]) / entry - 1) * 100,
            "hold_pct": (float(close.iloc[-1]) / entry - 1) * 100}


def _trend(close, spy_close) -> dict | None:
    """Plantilla de tendencia de Mark Minervini (8 reglas) con el último año de precios."""
    if len(close) < 222:
        return None
    ma50, ma150, ma200 = (close.rolling(n).mean() for n in (50, 150, 200))
    price = float(close.iloc[-1])
    m50, m150, m200, m200_prev = float(ma50.iloc[-1]), float(ma150.iloc[-1]), float(ma200.iloc[-1]), float(ma200.iloc[-22])
    hi, lo = float(close.max()), float(close.min())
    ret = price / float(close.iloc[0]) - 1
    spy_ret = float(spy_close.iloc[-1] / spy_close.iloc[0] - 1) if spy_close is not None and len(spy_close) else None
    rs = ret - spy_ret if spy_ret is not None else None
    checks = [
        ("Precio sobre medias de 150 y 200 días", price > m150 and price > m200, f"precio {price:.2f} · MA150 {m150:.2f} · MA200 {m200:.2f}"),
        ("Media de 150 sobre la de 200", m150 > m200, f"{m150:.2f} vs {m200:.2f}"),
        ("Media de 200 días subiendo (1 mes)", m200 > m200_prev, f"{m200_prev:.2f} → {m200:.2f}"),
        ("Media de 50 sobre las de 150 y 200", m50 > m150 and m50 > m200, f"MA50 {m50:.2f}"),
        ("Precio sobre la media de 50 días", price > m50, f"{price:.2f} vs {m50:.2f}"),
        ("Al menos 30% sobre el mínimo de 52 semanas", price >= lo * 1.30, f"{(price / lo - 1) * 100:.0f}% sobre el mínimo"),
        ("A menos de 25% del máximo de 52 semanas", price >= hi * 0.75, f"{(1 - price / hi) * 100:.0f}% bajo el máximo"),
        ("Más fuerte que el mercado (12 meses vs S&P 500)", rs is not None and rs > 0,
         "s/d" if rs is None else f"{ret * 100:+.0f}% vs S&P {spy_ret * 100:+.0f}%"),
    ]
    return {"checks": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
            "passed": sum(ok for _, ok, _ in checks), "total": len(checks),
            "ma50": m50, "ma150": m150, "ma200": m200, "ret_1y": ret, "spy_1y": spy_ret}


def risk_metrics(tickers: list[str]) -> dict[str, dict]:
    """{ticker: métricas}. Usa caché de 1 hora."""
    import yfinance as yf

    now = time.time()
    need = [t for t in tickers if t not in _cache or now - _cache[t][0] > 3600]
    if need:
        syms = [t.replace(".", "-") for t in need] + ["SPY"]
        data = yf.download(syms, period="1y", interval="1d", auto_adjust=True, group_by="ticker",
                           progress=False, threads=True)
        spy_close = data["SPY"]["Close"].dropna() if "SPY" in data.columns.get_level_values(0) else None
        spy = spy_close.pct_change().dropna() if spy_close is not None else None
        for t in need:
            s = t.replace(".", "-")
            try:
                h = data[s].dropna(subset=["Close"])
            except KeyError:
                continue
            if len(h) < 30:
                continue
            close = h["Close"]
            ret = close.pct_change().dropna()
            price = float(close.iloc[-1])
            vol = float(ret.std() * math.sqrt(252))
            atr = float(_atr(h).iloc[-1])
            stop_pct = min(max(ATR_MULT * atr / price, MIN_STOP), MAX_STOP)
            peak = close.cummax()
            dd = close / peak - 1
            beta = None
            if spy is not None:
                j = ret.to_frame("r").join(spy.rename("m"), how="inner")
                if len(j) > 30 and j["m"].var() > 0:
                    beta = float(j["r"].cov(j["m"]) / j["m"].var())
            level = "Bajo" if vol < 0.20 else "Medio" if vol < 0.35 else "Alto"
            _cache[t] = (now, {
                "price": price, "volatility": vol, "level": level, "atr": atr, "beta": beta,
                "max_drawdown": float(dd.min()), "from_high": float(dd.iloc[-1]),
                "high_52w": float(close.max()),
                "stop_pct": stop_pct, "stop_price": price * (1 - stop_pct),
                "trailing_test": _simulate_trailing(close, stop_pct),
                "trend": _trend(close, spy_close),
                "spark": [round(float(x), 2) for x in close.iloc[::5]],
            })
    return {t: _cache[t][1] for t in tickers if t in _cache}
