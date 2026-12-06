# Validación de las fuentes de clima contra estaciones (tarjeta 9.2)

Generado el 2026-12-04 con `backend/scripts/validar_estaciones.py` (se puede volver a correr).

Estaciones de INUMET publicadas en GHCN-Daily (NOAA), 2001–2025. Solo se usan meses con al menos el 90 % de los días con dato y sin bandera de calidad. Cada fuente se consulta en el punto de la estación redondeado a 0,1°, como hace la app. Sesgo y error en mm/mes (lluvia) y °C (temperatura); sesgo = fuente − estación.

## Lluvia mensual

| Estación | Meses | Fuente | Sesgo | Error medio | Correlación |
|---|---|---|---|---|---|
| Artigas | 88 | NASA POWER | +3.4 mm | 23.2 mm | 0.95 |
| Artigas | 88 | ERA5 | -12.1 mm | 47.1 mm | 0.80 |
| Rivera | 88 | NASA POWER | -11.7 mm | 29.6 mm | 0.86 |
| Rivera | 88 | ERA5 | -23.0 mm | 50.4 mm | 0.67 |
| Salto | 93 | NASA POWER | +5.4 mm | 19.3 mm | 0.96 |
| Salto | 93 | ERA5 | -13.5 mm | 39.5 mm | 0.84 |
| Paso de los Toros | 30 | NASA POWER | +4.8 mm | 20.2 mm | 0.95 |
| Paso de los Toros | 30 | ERA5 | -3.3 mm | 33.5 mm | 0.81 |
| Melo | 84 | NASA POWER | -2.1 mm | 20.5 mm | 0.90 |
| Melo | 84 | ERA5 | -8.4 mm | 38.6 mm | 0.69 |
| Mercedes | 86 | NASA POWER | +13.3 mm | 22.1 mm | 0.85 |
| Mercedes | 86 | ERA5 | +3.7 mm | 32.4 mm | 0.77 |
| Durazno | 40 | NASA POWER | +5.4 mm | 22.5 mm | 0.91 |
| Durazno | 40 | ERA5 | -3.8 mm | 36.2 mm | 0.80 |
| Colonia (Laguna de los Patos) | 60 | NASA POWER | +6.1 mm | 18.8 mm | 0.90 |
| Colonia (Laguna de los Patos) | 60 | ERA5 | -2.0 mm | 29.5 mm | 0.78 |
| Rocha | 105 | NASA POWER | +14.1 mm | 36.5 mm | 0.80 |
| Rocha | 105 | ERA5 | -13.9 mm | 37.4 mm | 0.75 |
| Montevideo (Carrasco) | 95 | NASA POWER | +2.1 mm | 36.8 mm | 0.66 |
| Montevideo (Carrasco) | 95 | ERA5 | -9.4 mm | 33.7 mm | 0.66 |

## Temperatura media mensual

| Estación | Meses | Fuente | Sesgo | Error medio | Correlación |
|---|---|---|---|---|---|
| Bella Unión | 105 | NASA POWER | -1.0 °C | 1.3 °C | 0.97 |
| Bella Unión | 105 | ERA5 | -0.5 °C | 0.7 °C | 0.98 |
| Artigas | 273 | NASA POWER | -1.1 °C | 1.3 °C | 0.98 |
| Artigas | 273 | ERA5 | -0.3 °C | 0.5 °C | 0.99 |
| Rivera | 260 | NASA POWER | -1.0 °C | 1.1 °C | 0.99 |
| Rivera | 260 | ERA5 | -0.5 °C | 0.6 °C | 0.99 |
| Salto | 285 | NASA POWER | -1.0 °C | 1.2 °C | 0.98 |
| Salto | 285 | ERA5 | -0.7 °C | 0.9 °C | 0.99 |
| Tacuarembó | 89 | NASA POWER | -0.8 °C | 1.3 °C | 0.97 |
| Tacuarembó | 89 | ERA5 | -0.3 °C | 0.6 °C | 0.99 |
| Paysandú | 76 | NASA POWER | -0.8 °C | 1.3 °C | 0.97 |
| Paysandú | 76 | ERA5 | -0.7 °C | 0.8 °C | 0.99 |
| Young | 62 | NASA POWER | -1.4 °C | 1.5 °C | 0.99 |
| Young | 62 | ERA5 | -1.1 °C | 1.1 °C | 0.99 |
| Paso de los Toros | 206 | NASA POWER | -0.9 °C | 1.0 °C | 0.99 |
| Paso de los Toros | 206 | ERA5 | -0.0 °C | 0.4 °C | 0.99 |
| Melo | 252 | NASA POWER | -1.8 °C | 1.8 °C | 0.96 |
| Melo | 252 | ERA5 | -0.9 °C | 1.2 °C | 0.96 |
| Mercedes | 234 | NASA POWER | -0.2 °C | 0.9 °C | 0.98 |
| Mercedes | 234 | ERA5 | -0.1 °C | 0.7 °C | 0.99 |
| Durazno | 259 | NASA POWER | -1.6 °C | 1.7 °C | 0.98 |
| Durazno | 259 | ERA5 | -1.0 °C | 1.1 °C | 0.99 |
| Treinta y Tres | 85 | NASA POWER | -1.8 °C | 1.9 °C | 0.98 |
| Treinta y Tres | 85 | ERA5 | -0.5 °C | 0.7 °C | 0.99 |
| Colonia (Laguna de los Patos) | 251 | NASA POWER | -0.9 °C | 1.0 °C | 0.99 |
| Colonia (Laguna de los Patos) | 251 | ERA5 | -0.8 °C | 0.9 °C | 0.99 |
| Rocha | 277 | NASA POWER | -0.4 °C | 0.7 °C | 0.99 |
| Rocha | 277 | ERA5 | +0.2 °C | 0.5 °C | 0.99 |
| Montevideo (Carrasco) | 293 | NASA POWER | +0.2 °C | 0.4 °C | 1.00 |
| Montevideo (Carrasco) | 293 | ERA5 | +0.2 °C | 0.2 °C | 1.00 |

## Escenarios: ¿la fuente reconoce los meses secos y húmedos?

Cada mes calendario (todos los eneros, todos los febreros…) se clasifica en seco, normal o húmedo según su tercio entre los años con dato, por separado en la estación y en la fuente; solo cuentan los meses calendario con al menos 6 años en común. **Coincidencia**: meses en el mismo tercio (al azar sería 33 %). **Secos acertados**: de los meses secos de la estación, cuántos marca secos la fuente. **Opuestos**: meses que una marca secos y la otra húmedos (el error grave; al azar sería 22 %).

| Estación | Fuente | Meses | Coincidencia | Secos acertados | Opuestos |
|---|---|---|---|---|---|
| Artigas | NASA POWER | 78 | 79 % | 84 % | 0 % |
| Artigas | ERA5 | 78 | 55 % | 64 % | 4 % |
| Rivera | NASA POWER | 83 | 67 % | 76 % | 4 % |
| Rivera | ERA5 | 83 | 59 % | 69 % | 7 % |
| Salto | NASA POWER | 88 | 82 % | 86 % | 0 % |
| Salto | ERA5 | 88 | 69 % | 75 % | 1 % |
| Melo | NASA POWER | 75 | 76 % | 79 % | 0 % |
| Melo | ERA5 | 75 | 55 % | 58 % | 5 % |
| Mercedes | NASA POWER | 72 | 79 % | 79 % | 1 % |
| Mercedes | ERA5 | 72 | 65 % | 75 % | 4 % |
| Colonia (Laguna de los Patos) | NASA POWER | 19 | 89 % | 83 % | 0 % |
| Colonia (Laguna de los Patos) | ERA5 | 19 | 68 % | 67 % | 0 % |
| Rocha | NASA POWER | 105 | 70 % | 79 % | 1 % |
| Rocha | ERA5 | 105 | 67 % | 82 % | 3 % |
| Montevideo (Carrasco) | NASA POWER | 90 | 72 % | 80 % | 1 % |
| Montevideo (Carrasco) | ERA5 | 90 | 72 % | 77 % | 1 % |

### Temporadas completas (6 meses)

Lo ideal sería comparar la temporada entera (la lluvia del ciclo del cultivo, como en los escenarios). Pero las series de GHCN tienen muchos días sin dato (en muchos meses solo se informan los días con lluvia), y ninguna estación tiene 9 o más temporadas completas: Bella Unión 0; Artigas 3; Rivera 5; Salto 5; Tacuarembó 0; Paysandú 0; Young 0; Paso de los Toros 1; Melo 3; Mercedes 4; Durazno 2; Treinta y Tres 0; Colonia (Laguna de los Patos) 4; Rocha 6; Montevideo (Carrasco) 5. Para eso hacen falta las series completas de INUMET o del banco agroclimático de INIA (GRAS).


## Resumen

| Fuente | Lluvia: correlación media | Lluvia: error medio | Temp.: error medio | Tercios mensuales: coincidencia | Tercios mensuales: opuestos |
|---|---|---|---|---|---|
| NASA POWER | 0.87 | 25.0 mm | 1.24 °C | 75 % | 1 % |
| ERA5 | 0.76 | 37.8 mm | 0.73 °C | 64 % | 3 % |

## Conclusión

- **Lluvia: se confirma NASA POWER.** Sigue mejor el mes a mes (correlación media 0.87 contra 0.76 de ERA5, error medio 25 mm contra 38 mm) en 10 estaciones de todo el país.
- **Escenarios: NASA POWER reconoce bien los meses secos y húmedos.** Pone el mes en el mismo tercio que la estación el 75 % de las veces (al azar sería 33 %) y casi nunca confunde un mes seco con uno húmedo (1 %; al azar sería 22 %). ERA5: 64 % y 3 %.
- **Temperatura: se confirma ERA5.** Error medio 0.7 °C contra 1.2 °C de NASA POWER, que da sistemáticamente cerca de 1 °C menos.

**Límites.** Una estación mide un punto y las fuentes promedian una celda de 25–50 km, así que parte de la diferencia es esperable. Solo se usan los meses completos de cada estación, que pueden no ser una muestra pareja de todos los años. Las temporadas enteras (lo que usan los escenarios) no se pudieron validar por los huecos de GHCN: como la lluvia de una temporada es la suma de sus meses, se espera que la coincidencia por temporada sea igual o mejor que la mensual, pero no está medido. Montevideo y Rocha (costa, lejos de las zonas agrícolas) son las estaciones con peor ajuste.
