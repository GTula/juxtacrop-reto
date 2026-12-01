# Motor de aptitud (tarjeta 6.3)

Puntúa de 0 a 100 qué tan apto es cada cultivo para una parcela en una temporada, con semáforo y
razones. Es la base del generador de rotaciones (6.4) y de la comparación de planes (etapa 8).

- Código: `backend/app/domain/aptitud.py`
- Pesos y umbrales: `backend/config/reglas/aptitud.json` (provisorios hasta la revisión con experto, 6.5)
- Endpoint: `POST /api/v1/suitability`

## 1. Qué mira y de dónde sale

| Parte | Cómo se calcula | Fuente | Verif. |
|---|---|---|---|
| **Fechas (6.1)** | Si el cultivo no entra después del anterior (por ejemplo arroz después de trigo), queda descartado con la razón. Si la temporada anterior es "No sé", se avisa como falta de datos | `calendario.json`, ver [calendario-cultivos.md](calendario-cultivos.md) | ✅ |
| **Clima: temperatura** | Temperatura media de los meses del ciclo (de la siembra a la cosecha, según el calendario). Puntaje EcoCrop: 0 fuera de los límites absolutos del cultivo, 100 en el punto medio del rango óptimo, rampa lineal entre ambos | Método EcoCrop de OpenCLIM [1] (fórmula para promedios); parámetros de FAO EcoCrop [2]; clima: NASA POWER, climatología mensual 2001–2025 [3] | ✅ |
| **Clima: lluvia** | Lluvia total de los meses del ciclo, con la misma rampa entre los límites absolutos (EcoCrop RMIN, RMAX) y el punto medio del óptimo | Igual que la temperatura | ✅ |
| **Clima: combinación** | El menor de los dos puntajes ("the minimum of the two scores", OpenCLIM) | [1] | ✅ |
| **Riego** | Si el cultivo necesita riego (arroz) y la parcela tiene riego, la lluvia no limita (100) | Catálogo (`needsIrrigation`) | — |
| **Rotación (4.3)** | Parte de 100 y suma los avisos que genera poner ese cultivo ahí: alerta −50, aviso −25, positivo +10 | Reglas del 4.3, ver [reglas-rotacion.md](reglas-rotacion.md) | ✅ reglas · ⚪ pesos |
| **Puntaje final** | 70 % clima + 30 % rotación. Si el clima da 0 (fuera de los límites absolutos), el total es 0 | Ajuste propio | ⚪ |
| **Semáforo** | Verde ≥ 70, amarillo ≥ 40, rojo < 40 | Ajuste propio | ⚪ |

## 2. Diferencias con el EcoCrop original (y por qué)

1. **Promedios mensuales en vez de días.** OpenCLIM simula día a día con clima diario de 100 años.
   Acá se usa la climatología mensual de NASA POWER y la fórmula de EcoCrop para promedios (la que
   OpenCLIM usa para cultivos perennes). Es más simple y alcanza para comparar cultivos entre sí.
2. **Ciclo según el calendario uruguayo.** OpenCLIM prueba ciclos entre GMIN y GMAX; acá el ciclo es
   el de la siembra a la cosecha del calendario (6.1).
3. **Lluvia de más.** Si llueve más que el óptimo, el puntaje de lluvia no baja de 50. Sin este
   ajuste el sorgo granífero daría 0 en Uruguay (su máximo en EcoCrop es 700 mm y en el ciclo llueven
   unos 1000), y se cultiva. El exceso de agua depende del drenaje, que EcoCrop trata como un
   parámetro aparte. **Ajuste propio, a revisar con el experto.**
4. **Sin temperatura letal.** EcoCrop pone 0 si hay una helada por debajo de la temperatura letal
   (KTMP). La climatología mensual no da heladas diarias confiables, así que no se aplica.

## 3. Qué no entra todavía en el puntaje

- **Suelo** (textura, pH, carbono): no hay datos (tarjeta 5.4).
- **Pendiente:** se informa en las condiciones del campo, pero no puntúa. Para usarla bien hay que
  estimar la erosión con RUSLE, que es lo que exige el MGAP en los Planes de Uso [4].
- **Años secos o húmedos:** el clima es el promedio de 25 años; los escenarios son la etapa 7.
- **Prioridades del productor:** la tarjeta 8.2 va a cambiar los pesos según lo que elija.

## 4. Ejemplo real

Campo en Río Negro, verano 2026/27, después de soja (verano 2025/26) y trigo (invierno 2026):

| Cultivo | Puntaje | Por qué |
|---|---|---|
| Sorgo (de segunda) | 65 amarillo | Temperatura en el óptimo; llueve más que el óptimo |
| Maíz (de segunda) | 64 amarillo | Clima aceptable |
| Soja (de segunda) | 45 amarillo | Clima aceptable, pero repite soja |
| Girasol, arroz | descartados | Se siembran en octubre–noviembre, antes de que se coseche el trigo |

## Fuentes

1. Brown, Redhead, Pywell y Price, "EcoCrop Climatic Crop Suitability Scoring" (OpenCLIM), DOI 10.5281/zenodo.10843625: https://github.com/OpenCLIM/ecocrop
2. FAO, base de datos EcoCrop: https://gaez.fao.org/pages/ecocrop
3. NASA POWER, climatología mensual: https://power.larc.nasa.gov/
4. MGAP, Planes de uso y manejo de suelos: https://www.gub.uy/ministerio-ganaderia-agricultura-pesca/politicas-y-gestion/planes-uso-manejo-suelos
