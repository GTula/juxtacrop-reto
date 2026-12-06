# ADR 0001 · Fuentes de datos ambientales (tarjetas 5.1 y 5.2)

- **Estado:** aceptada (diciembre 2026)
- **Contexto:** cada parcela necesita lluvia, temperatura, humedad del suelo, vegetación, pendiente y
  suelo. Criterios: resolución, cobertura en Uruguay, acceso por API, licencia, costo y coincidencia
  con estaciones uruguayas.

## 1. Evaluación de candidatas (5.1)

| Variable | Candidata | Resolución | Acceso | Licencia y costo | Resultado |
|---|---|---|---|---|---|
| Lluvia y temperatura | **NASA POWER** (MERRA-2) | 0,5° × 0,625° | API sin clave; climatología mensual lista | Datos abiertos de NASA, gratis | Probada contra estaciones (sección 2) |
| | **ERA5** (ECMWF, vía Open-Meteo) | 0,25° | API sin clave, diario desde 1940 | Licencia Copernicus (gratis, con cita); Open-Meteo gratis para uso no comercial | Probada contra estaciones (sección 2) |
| | CHIRPS, GPM/IMERG | 0,05° / 0,1° | Archivos ráster, sin API simple por punto | Abiertas, gratis | No probadas: requieren descargar y procesar rásters |
| Humedad del suelo | NASA POWER (GWETTOP) | 0,5° | Misma consulta que el clima | Abierta | En uso solo para mostrar; no puntúa |
| Pendiente | **Copernicus DEM GLO-90** (vía Open-Meteo) | 90 m | API sin clave | Licencia Copernicus DEM, gratis | En uso |
| Suelo (textura, pH, carbono) | **SoilGrids 2.0** (ISRIC) | 250 m | Servicio de mapas WCS (~3 s); la API por punto tarda 45–70 s | CC BY 4.0, gratis | En uso |
| | **CONEAT** (MGAP) | Por padrón / grupo | Servicio ArcGIS del MGAP | Público | En uso solo informativo (mide aptitud ganadera) |
| Vegetación (NDVI) | MODIS MOD13Q1 (NASA) | 250 m, cada 16 días | API de ORNL DAAC por punto (5–40 s) | Abierta, gratis | En uso |
| | Sentinel-2 | 10 m | Requiere procesar imágenes | Abierta, gratis | Descartada por ahora: mucho procesamiento |

## 2. Comparación con estaciones (5.1)

> **Actualización (9.2):** la comparación se amplió a 15 estaciones de INUMET y se puede volver a correr con `backend/scripts/validar_estaciones.py`. Resultados y conclusión en [docs/validacion/estaciones.md](../validacion/estaciones.md): se confirman NASA POWER para la lluvia y ERA5 para la temperatura.

Estaciones de INUMET publicadas en GHCN-Daily (NOAA), 2001–2024, en tres zonas agrícolas. Se
compararon totales de lluvia y promedios de temperatura **mensuales**, solo en meses con al menos
90 % de días con dato.

| Estación (meses con dato: lluvia / temp.) | Fuente | Lluvia: sesgo | Lluvia: correlación | Lluvia: error medio | Temp.: sesgo | Temp.: error medio |
|---|---|---|---|---|---|---|
| Mercedes (85 / 224) | NASA POWER | +13,9 % | 0,84 | 22 mm/mes | −0,23 °C | 0,91 °C |
| | ERA5 | +3,4 % | 0,76 | 32 mm/mes | −0,16 °C | 0,66 °C |
| Durazno (40 / 252) | NASA POWER | +5,2 % | 0,91 | 22 mm/mes | −1,62 °C | 1,72 °C |
| | ERA5 | +2,8 % | 0,76 | 39 mm/mes | −0,82 °C | 0,89 °C |
| Paysandú (3 / 69) | NASA POWER | — | — | — | −0,98 °C | 1,29 °C |
| | ERA5 | — | — | — | −0,96 °C | 1,01 °C |

En Paysandú hay solo 3 meses completos de lluvia en GHCN, así que no se usan.

**Conclusión:**
- **Lluvia:** NASA POWER sigue mejor el mes a mes (correlación 0,84–0,91 contra 0,76; error medio
  22 contra 32–39 mm/mes), aunque en Mercedes sobreestima el total.
- **Temperatura:** ERA5 tiene menos sesgo y menos error en las tres estaciones. NASA POWER da
  temperaturas más bajas, hasta 1,6 °C en Durazno.

## 3. Decisión (5.2)

| Variable | Fuente principal | Respaldo (si la principal falla) | Por qué |
|---|---|---|---|
| Lluvia | NASA POWER | ERA5 | Mejor correlación y menor error mensual con estaciones |
| Temperatura | ERA5 (Open-Meteo) | NASA POWER | Menor sesgo y error con estaciones |
| Humedad del suelo | NASA POWER | — | Única con API simple; no puntúa |
| Pendiente | Copernicus DEM GLO-90 | SRTM 90 m (OpenTopoData) | Mejor modelo de elevación global libre a 90 m; SRTM tiene la misma resolución |
| Suelo | SoilGrids 2.0 (WCS) | — (si falla, se avisa y no puntúa) | Única fuente con textura y pH por punto con API |
| CONEAT | MGAP | — | Fuente oficial uruguaya; solo informativa |
| Vegetación | MODIS MOD13Q1 (ORNL DAAC) | — (si falla, se avisa) | Única con consulta por punto sin procesar imágenes; tarda 5–40 s, por eso se pide aparte |

Implementado en `backend/app/services/`: `climatology.py` y `weather.py` (lluvia y temperatura con
respaldo mutuo), `terrain.py` (pendiente con respaldo SRTM), `soil.py` y `vegetation.py`.

**Funcionamiento ante fallas y velocidad:** cada consulta externa se reintenta una vez (salvo
SoilGrids, que espera como mucho 8 s, porque cuando se cae no responde). Las respuestas buenas
quedan en memoria hasta reiniciar el backend; los fallos, solo 5 minutos, para volver a probar al
rato (`http.py`). Todas las fuentes de una parcela se consultan en paralelo.

## 4. Consecuencias y pendientes

- La comparación usa **3 estaciones** y el clima del motor es un **promedio de 25 años**; alcanza para
  elegir la fuente, no para validar el modelo (eso es la tarjeta 9.2).
- CHIRPS e IMERG no se probaron; podrían mejorar la lluvia si se procesan sus rásters.
- Suelo, CONEAT y vegetación no tienen respaldo: si fallan, la app lo avisa. SoilGrids se cae seguido.
- Suelo: falta comparar SoilGrids con análisis de suelo reales o con las cartas de suelos del MGAP.

## Fuentes

- NASA POWER: https://power.larc.nasa.gov/
- ERA5 vía Open-Meteo (archivo histórico): https://open-meteo.com/en/docs/historical-weather-api
- Estaciones: NOAA GHCN-Daily, estaciones UY000086490 (Mercedes), UY000002206 (Durazno) y UY000086430 (Paysandú): https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily
- Copernicus DEM: https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- SoilGrids: https://soilgrids.org/
- CONEAT (MGAP): https://dgrn.mgap.gub.uy/arcgis/rest/services/CONEAT
- MODIS MOD13Q1 (ORNL DAAC): https://modis.ornl.gov/data/modis_webservice.html
- SRTM 90 m (OpenTopoData): https://www.opentopodata.org/datasets/srtm/
