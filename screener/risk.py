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


def risk_metrics(tickers: list[str]) -> dict[str, dict]:
    """{ticker: métricas}. Usa caché de 1 hora."""
    import yfinance as yf

    now = time.time()
    need = [t for t in tickers if t not in _cache or now - _cache[t][0] > 3600]
    if need:
        syms = [t.replace(".", "-") for t in need] + ["SPY"]
        data = yf.download(syms, period="1y", interval="1d", auto_adjust=True, group_by="ticker",
                           progress=False, threads=True)
        spy = data["SPY"]["Close"].pct_change().dropna() if "SPY" in data.columns.get_level_values(0) else None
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
                "spark": [round(float(x), 2) for x in close.iloc[::5]],
            })
    return {t: _cache[t][1] for t in tickers if t in _cache}
