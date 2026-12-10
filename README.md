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
python app.py          # abre http://127.0.0.1:5000
```

**Explorador (`/`)**: unas 2,000 acciones de EE. UU. (NYSE y Nasdaq, valor ≥ 2 mil millones USD) descargadas de Yahoo Finance y agrupadas en 11 sectores. Filtra por sector (Tecnología viene apagada), tamaño, dividendo y P/E; ordena con clic en cada columna. Marca hasta 40 y presiona **Evaluar seleccionadas** para pasarlas por Buffett, Graham y Piotroski con el precio actual de Yahoo. El universo se guarda en caché 24 horas (`?refresh=1` lo actualiza).

**Manual (`/manual`)**: escribe un ticker y su precio por línea (`PG 174.5`) y presiona **Evaluar**. Cada fila muestra el puntaje Buffett, el resultado de Graham, el F-Score de Piotroski y el veredicto. "Ver cada chequeo" despliega el detalle.

HTML estáticos sin servidor: `python export_html.py tickers.csv resultados.html "10 dic 2026"` y `python export_explorer.py explorador.html`.

> Para evaluar acciones que no están en `KNOWN_CIKS`, el programa descarga la lista de empresas de www.sec.gov, que exige `SEC_USER_AGENT` con nombre y correo.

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
- Si una acción se dividió (split) después del último 10-K, el P/E y el rendimiento FCF salen distorsionados.
- **No es asesoría financiera.** Es un filtro para ordenar ideas, no una predicción.
