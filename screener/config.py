"""Umbrales de cada estrategia. Cámbialos aquí; no los ajustes para que 'acierten' el pasado."""

GRAHAM = {
    "min_revenue": 2e9,            # tamaño mínimo (ventas anuales, USD)
    "min_current_ratio": 1.5,      # Graham clásico: 2.0
    "max_debt_to_earnings": 4.0,   # deuda LP <= 4 años de ganancia neta promedio
    "years_profitable": 10,        # años seguidos con ganancia
    "years_dividends": 10,         # años seguidos pagando dividendo
    "min_eps_growth_10y": 0.33,    # crecimiento del BPA (prom. 3 años inicio vs fin)
    "max_pe_3y": 20.0,             # Graham clásico: 15
    "pass_ratio": 0.70,            # pasa si cumple >= 70% de las reglas evaluables
}

BUFFETT = {  # puntos máximos por componente (suman 100)
    "weights": {"roic": 25, "stability": 15, "debt": 15, "fcf": 15, "growth": 15, "price": 15},
    "candidate_score": 60,
}

PIOTROSKI = {
    "healthy": 6,   # 6-9 de 9: finanzas mejorando
    "weak": 3,      # 0-3: alerta de deterioro
}

TAX_RATE = 0.21
