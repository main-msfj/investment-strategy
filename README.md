# Evaluador de acciones: Buffett + Graham + Piotroski

Programa en Python que lee los estados financieros anuales (10-K) de la SEC y califica cada acción con tres mentalidades:

| Estrategia | Papel | Resultado |
|---|---|---|
| **Buffett** | Puntaje principal: ¿es un negocio excelente a precio justo? | 0–100 (≥ 60 = CALIDAD) |
| **Graham** | Filtro de seguridad: reglas estrictas y conservadoras | PASA si cumple ≥ 70% de las reglas que aplican |
| **Piotroski** | Alerta: ¿las finanzas mejoran o empeoran este año? | 0–9 (≥ 6 SANA, ≤ 3 ALERTA) |

**Veredicto final:** CANDIDATO FUERTE (pasa las 3) · CANDIDATO (Buffett + otra) · BUENA EMPRESA, REVISAR PRECIO/RIESGO · NO CUMPLE · EVITAR (Piotroski en alerta).

## Instalar y usar

```bash
pip install requests
# La SEC pide identificarse: pon tu nombre y correo (solo se envía a la SEC)
export SEC_USER_AGENT="Tu Nombre tu@correo.com"     # en Windows: set SEC_USER_AGENT=...

python -m screener --file tickers.csv                  # tabla resumen
python -m screener PG KO --price PG=174.5 --price KO=96.3 --detail   # cada chequeo
python -m screener --file tickers.csv --out resultados.csv --md reporte.md
```

### Interfaz web (Flask)

```bash
pip install -r requirements.txt
export SEC_USER_AGENT="Tu Nombre tu@correo.com"
python app.py          # abre http://127.0.0.1:5000
```

La app tiene un menú lateral con tres pantallas:

- **Mis acciones**: tu lista de seguimiento, con precio, cambio del día, 12 meses, P/E, dividendo y la mezcla por sector. Agrega o quita tickers; se guarda en `data/mis_acciones.json` (no se sube a git).
- **Todas las acciones**: unas 2,000 acciones de EE. UU. (NYSE y Nasdaq, ≥ 2 mil millones USD) de Yahoo Finance, agrupadas en 11 sectores. Filtra por sector, tamaño, dividendo y P/E, ordena por columna y usa **+ Lista** o **+ Analizar** en cada fila. El universo se guarda en caché 24 horas.
- **Análisis**: busca y agrega hasta 40 tickers (o toda tu lista) y presiona **Analizar**. Muestra un resumen y, por cada acción, el detalle de Buffett, Graham y Piotroski, una tabla de 10 años (ventas, ganancia, margen, FCF, BPA, deuda) y un gráfico de ganancia vs. flujo de caja libre.

- **Comparación de 5 inversionistas** (en Análisis): Buffett, Graham, Piotroski, Greenblatt y Minervini, cada uno con nota 0–10, opinión y gráfico. Primero las métricas en común (precio, deuda, rentabilidad, ganancias, flujo de caja), cada una con el umbral de ese inversionista, y luego sus métricas propias. Las reglas están en `screener/investors.py`.
  - **Minervini** es el único que mira el precio: su plantilla de tendencia (8 reglas con las medias de 50/150/200 días, máximo y mínimo de 52 semanas y fuerza relativa contra el S&P 500, en `screener/risk.py`) vale 7 puntos; el crecimiento y la aceleración del BPA, 3.
- **Filtro de resiliencia (Cembalest)**: en Todas las acciones, el botón "Resiliencia (Cembalest)" deja solo industria, servicios públicos, salud, energía y materiales. En Análisis, las acciones de esos sectores llevan la etiqueta "Sector de resiliencia".
- **Explicación del análisis**: cada métrica con qué mide, una analogía, para qué sirve y qué valor es bueno.

**Volatilidad y stop-loss** (Mis acciones y Análisis): volatilidad anual, beta vs. S&P 500, peor caída del año y un stop-loss sugerido = precio − 3 × ATR(14), entre 8% y 35%. El análisis muestra además qué habría pasado en el último año con ese stop móvil. Los valores están en `screener/risk.py`.

`/manual` mantiene el formulario simple de `TICKER precio`.

Versión sin servidor (datos incrustados, la lista se guarda en el navegador): `python export_app.py app_preview.html`.

`tickers.csv` tiene dos columnas: `ticker,price`. Copia los precios de eToro. Si dejas el precio vacío y tienes `yfinance` instalado (`pip install yfinance`), lo busca solo.

## Qué mide cada estrategia

**Buffett (100 puntos)**
- ROIC promedio 5 años (25): retorno sobre el capital invertido después de impuestos.
- Margen estable (15): cuánto varía el margen neto en 10 años.
- Deuda baja (15): años de ganancia necesarios para pagar la deuda de largo plazo.
- Genera caja (15): flujo de caja libre positivo y parecido a la ganancia contable.
- Ganancia que crece (15): crecimiento anual de la ganancia neta.
- Precio razonable (15): rendimiento del flujo de caja libre (FCF ÷ valor de mercado).

**Graham (7 reglas, versión moderna)**: ventas ≥ 2 mil millones USD · liquidez ≥ 1.5 · deuda ≤ 4 años de ganancia · 10 años con ganancias · 10 años con dividendo · BPA +33% en ~10 años · P/E (BPA de 3 años) ≤ 20.

**Piotroski (9 chequeos)**: ROA > 0 · flujo operativo > 0 · ROA mejora · caja > ganancia · deuda/activos baja · liquidez mejora · sin emitir acciones · margen bruto mejora · rotación de activos mejora.

Los umbrales están en `screener/config.py`. Cámbialos con criterio, no para que "acierten" el pasado.

## Límites conocidos
- **Solo empresas de EE. UU. que reportan en US-GAAP.** No evalúa ETFs (XLP, SCHD, VOO) ni empresas que usan IFRS (NVO).
- **Empresas nuevas** (como SPCX) se omiten: necesitan 3 años de reportes anuales.
- **Aseguradoras, bancos y eléctricas** se miden mal con reglas generales: no tienen "activo corriente" y las eléctricas siempre tienen mucha deuda por diseño (DUK sale mal sin que sea mala empresa). Berkshire tampoco reporta su deuda en formato estándar.
- Los datos son del último 10-K; no incluyen los trimestres más recientes.
- Los splits se corrigen automáticamente en acciones y BPA históricos; si el split ocurrió después del último 10-K, el P/E puede salir distorsionado hasta el siguiente reporte.
- **No es asesoría financiera.** Es un filtro para ordenar ideas, no una predicción.
