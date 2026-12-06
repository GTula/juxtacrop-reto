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
| **Clima: temperatura** | Temperatura media de los meses del ciclo (de la siembra a la cosecha, según el calendario). Puntaje EcoCrop: 0 fuera de los límites absolutos del cultivo, 100 en el punto medio del rango óptimo, rampa lineal entre ambos | Método EcoCrop de OpenCLIM [1] (fórmula para promedios); parámetros de FAO EcoCrop [2]; clima: temperatura de ERA5 y lluvia de NASA POWER, promedios mensuales 2001–2025, elegidas comparando con estaciones ([ADR 0001](../adr/0001-fuentes-de-datos.md)) | ✅ |
| **Clima: lluvia** | Lluvia total de los meses del ciclo, con la misma rampa entre los límites absolutos (EcoCrop RMIN, RMAX) y el punto medio del óptimo | Igual que la temperatura | ✅ |
| **Clima: combinación** | El menor de los dos puntajes ("the minimum of the two scores", OpenCLIM) | [1] | ✅ |
| **Suelo: pH** | pH de 0 a 30 cm de la parcela, con la misma rampa de EcoCrop entre el pH mínimo, el punto medio del óptimo y el máximo del cultivo | Parámetros de FAO EcoCrop [2] (PHMIN, PHOPMN, PHOPMX, PHMAX); suelo: SoilGrids 250 m [5] | ✅ datos · ⚪ aplicar la rampa al pH es extensión nuestra (OpenCLIM solo usa clima) |
| **Suelo: textura** | Si la textura de la parcela (arenosa, franca o arcillosa) está fuera de las que tolera el cultivo, el suelo da 0. Si es aceptable pero no ideal, se avisa | EcoCrop TEXTR y TEXT [2] (OpenCLIM las usa como máscara [1]); textura: SoilGrids [5], clasificada con el triángulo textural USDA | ✅ / ⚪ la equivalencia arenosa = light, franca = medium, arcillosa = heavy es nuestra (FAO las describe así) |
| **Ambiente** | El menor entre clima y suelo, igual que EcoCrop combina temperatura y lluvia | [1] | ✅ |
| **Riego** | Si el cultivo necesita riego (arroz) y la parcela tiene riego, la lluvia no limita (100) | Catálogo (`needsIrrigation`) | — |
| **Rotación (4.3)** | Parte de 100 y suma los avisos que genera poner ese cultivo ahí: alerta −50, aviso −25, positivo +10 | Reglas del 4.3, ver [reglas-rotacion.md](reglas-rotacion.md) | ✅ reglas · ⚪ pesos |
| **Puntaje final** | 70 % ambiente + 30 % rotación. Si el ambiente da 0 (fuera de los límites absolutos), el total es 0 | Ajuste propio | ⚪ |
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

- **Pendiente:** se calcula **por parcela** y se informa, pero no puntúa. Para usarla bien hay que
  estimar la erosión con USLE/RUSLE (lo que exige el MGAP en los Planes de Uso [4]), y para eso
  faltan el factor C de cada cultivo y el factor K y la tolerancia de cada suelo, que están en las
  tablas internas del programa EROSION 6.0. Si la pendiente pasa de 9 %, se avisa: es el límite del
  rango en que la erosión está validada experimentalmente en Uruguay [6].
- **CONEAT:** se muestra el índice del padrón y el grupo de suelos de cada parcela (MGAP [7]), pero no
  puntúa: el índice mide la productividad para ganadería (carne y lana), no la aptitud para cultivos.
- **Drenaje y profundidad del suelo:** EcoCrop los tiene, pero SoilGrids no da drenaje.
- **Carbono orgánico:** se informa; EcoCrop no tiene un rango para usarlo.
- **Años secos o húmedos:** el clima es el promedio de 25 años; los escenarios son la etapa 7.
- **Prioridades del productor:** la tarjeta 8.2 va a cambiar los pesos según lo que elija.

## 4. Qué cambia entre parcelas

- **Clima:** igual para todas las parcelas del campo y para campos cercanos (celda de unos 50 km).
- **Suelo (pH y textura), pendiente y CONEAT:** propios de cada parcela.
- **Historial:** propio de cada parcela.

Ejemplo: dos parcelas vecinas en Río Negro, invierno 2027. La que viene de maíz tiene el trigo en
68 (aviso por rastrojo de maíz); la otra, sin historial, en 76. En las dos la alfalfa da 0 porque
SoilGrids estima un suelo arcilloso (41 % de arcilla) y EcoCrop dice que la alfalfa no tolera
texturas pesadas. Los grupos CONEAT son distintos (03.52 y 11.5).

## 5. Ejemplo real (solo clima y rotación, sin datos de suelo)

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
5. ISRIC, SoilGrids 2.0 (servicio de mapas WCS): https://soilgrids.org/
6. Ministerio de Ambiente (DINACEA), análisis del modelo USLE/RUSLE, 2022 ("rango de pendientes validados experimentalmente en Uruguay", 0–9 %): https://www.ambiente.gub.uy/oan/wp-content/uploads/2023/03/IRN-ID-1-04-DINACEA-Informe-Analisis-Sensibilidad-Distintas-Variables-Entrada-Modelo-Analisis-Incertidumbre-Resultados-Entregable1-2022.pdf
7. MGAP, servicio de índices y grupos CONEAT: https://dgrn.mgap.gub.uy/arcgis/rest/services/CONEAT
8. MGAP, "Consulta de índices y grupos de suelo CONEAT" (qué mide el índice): https://www.gub.uy/ministerio-ganaderia-agricultura-pesca/sites/ministerio-ganaderia-agricultura-pesca/files/2021-06/Consulta%20CONEAT_0.pdf

## Escenarios seco, normal y húmedo (tarjeta 7.1)

Cada cultivo tiene un puntaje para un año **seco**, **normal** y **húmedo**; el principal es el del año normal:

1. Se baja la lluvia de cada mes de cada año 2001–2025 de NASA POWER (`temporal/monthly`, `PRECTOTCORR`), la misma fuente que el promedio (ADR 0001). Respaldo: ERA5 diario sumado por mes.
2. Para el ciclo del cultivo (meses de siembra a cosecha, cruzando el año en los de verano) se suma la lluvia de cada año: 25 valores (24 si el ciclo cruza el año).
3. Los años se separan en **terciles**: el tercio más seco, el del medio y el más húmedo. Es la convención de los pronósticos estacionales de la OMM (categorías "por debajo", "cerca" y "por encima de lo normal", WMO-No. 1246) y de la perspectiva climática trimestral de INUMET; así los escenarios se pueden leer junto a esos pronósticos.
4. Cada escenario usa la lluvia **mediana** de sus años (un año típico de ese tercil) y se pasa por la misma rampa de EcoCrop. La temperatura queda en el promedio: los escenarios son de lluvia.
5. El puntaje total se combina igual que el principal (mínimo de clima y suelo, 70 % ambiente y 30 % rotación). El de un plan es el promedio de sus temporadas en ese escenario.

La alternativa que mejor puntúa en año seco, si no es la recomendada, se marca como "La que mejor aguanta un año seco".

**El puntaje principal es el del año normal.** Antes se usaba la lluvia promedio, pero en Uruguay unos pocos años muy lluviosos suben el promedio por encima de lo que pasa en la mayoría de los años; la mediana del tercil del medio representa mejor un año común. El promedio queda solo como respaldo si no se pudo bajar la serie año a año (se avisa en `gaps`).

**Limitaciones.**
- El año húmedo casi no baja el puntaje: el exceso de lluvia tiene un piso de 50 porque su efecto depende del drenaje del suelo, que todavía no se mide (se podría tomar de los grupos CONEAT).
- Cada temporada se evalúa con su propio tercil: no modela años secos seguidos ni la relación entre el invierno y el verano de un mismo año.

## Respuestas del agrónomo que no se aplicaron

Un ingeniero agrónomo contestó un cuestionario (2026). Criterio del proyecto: **prima la fuente publicada y los
datos medidos**; la respuesta de una persona no cambia una regla ni un parámetro que tenga fuente. Por eso:

| Lo que dijo | Qué hace la app | Por qué |
|---|---|---|
| Avisar desde 6 % de pendiente y no hacer agricultura sobre 12 % | La pendiente se informa y avisa pasando 9 % | 9 % es el límite validado de la erosión en Uruguay (DINACEA [6]); 6 y 12 % no tienen fuente publicada |
| Corregir varias fechas del calendario (maíz, girasol, arroz, segunda, coberturas, colza, soja) | Calendario sin cambios | Las fechas de `calendario.json` salen de ensayos de INIA y de la bibliografía citada en `calendario-cultivos.md`; las suyas no tienen fuente |
| Girasol de segunda | No se permite | Sin fuente uruguaya para fechas de siembra ni de cosecha |
| La alfalfa no se limita por arcilla sino por anegamiento | Sigue sin tolerar texturas pesadas | Es el rango de EcoCrop (FAO) [2]; el drenaje no lo tenemos |
| Esclerotinia: no se define el intervalo solo por ese factor | Sigue como aviso | INTA recomienda no incluir otros hospedantes en la rotación del girasol (INTA Pergamino, ver `reglas-rotacion.md`); el intervalo de 3 años es orientativo |
| En año lluvioso sufren trigo y cebada | No se modela | No hay un dato que diga cuánto baja el puntaje; sería inventar el tamaño del castigo |
| Selector de sistema de producción | No se agregó | Las reglas de cada sistema (cuánta pradera) serían inventadas |

Sí se aplicó la **pradera mezcla** (festuca, trébol blanco y lotus): sus parámetros son los de EcoCrop (códigos
6102, 2105 y 7410, intersección de los rangos de las tres especies). Su siembra y duración se toman de la alfalfa,
porque no hay fuente propia (queda marcada como sin verificar).

Quedan como trabajo futuro, con fuente: fecha de siembra elegida por el productor, historial de herbicidas, plagas
y enfermedades, y capacidad de uso del suelo (CUS) como criterio.
