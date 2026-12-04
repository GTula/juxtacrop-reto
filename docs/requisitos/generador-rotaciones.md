# Generador de rotaciones

Propone, para cada parcela, hasta 3 planes de **3 años (6 temporadas)** con su puntaje, su
semáforo y su explicación.

- Código: `backend/app/domain/generador.py`
- Parámetros: `backend/config/reglas/generador.json` (provisorios hasta la revisión con experto, 6.5)
- Endpoint: `POST /api/v1/rotation-suggestions` (antes devolvía datos de ejemplo)

## 1. Cómo arma los planes

1. **Empieza** en la próxima temporada que todavía se puede planificar (o en la que se pida):
   entre enero y abril, el invierno de ese año; entre mayo y octubre, el verano; en noviembre y
   diciembre, el invierno del año siguiente.
2. **En cada temporada** pide al motor de aptitud (6.3) el puntaje de todos los cultivos que entran
   ahí, después del historial y de lo que ya eligió el plan. El puntaje cambia según lo anterior:
   fechas (6.1) y reglas de rotación (4.3).
3. **Búsqueda en haz:** en vez de probar todas las combinaciones (miles), en cada paso se queda con
   los 40 mejores planes parciales y los sigue armando. Además guarda los 10 mejores de cada
   **estrategia de invierno** (grano, cobertura, pastura), para no perder planes con trigo o colza
   aunque puntúen un poco menos.
4. **Las pasturas siguen:** si el plan siembra alfalfa o trébol rojo, ocupan las temporadas
   siguientes (6 y 4) y no se elige otro cultivo encima. Cuando terminan, **no se vuelve a sembrar
   la misma pastura**: en una rotación cultivo-pastura, después de la pastura vienen cultivos.
5. **Como mucho la mitad del plan con pasturas.** Según investigadores de INIA, en el ensayo de La
   Estanzuela las rotaciones 50 % cultivos / 50 % pasturas funcionan tan bien como las de más pastura
   (⚪ dato de un resumen de búsqueda, sin verificar en el documento original). Sin este límite, como
   el puntaje no mide la producción de grano, un plan de 3 años solo con trébol rojo salía primero.
   El límite es configurable (`maxPastureShare`) y debe revisarlo el experto.
6. **Elige 3 alternativas distintas:** primero, una por estrategia de invierno distinta; después, las
   mejores que difieran en al menos 3 de las 6 temporadas.
7. **Puntaje del plan:** el promedio de los puntajes de sus temporadas.

## 2. Qué explica cada alternativa

- **Nombre:** los cultivos en orden (por ejemplo "Vicia → Maíz → Colza → Sorgo").
- **Razón:** puntaje medio, cuántas familias rota y si cubre el suelo.
- **Evidencia:** el puntaje de cada temporada y cómo se siembra (de primera, de segunda, cobertura…).
- **Beneficios y riesgos:** los avisos positivos y negativos de las reglas del 4.3.
- **Lo que no sabemos:** datos faltantes (fechas sin fuente uruguaya, suelo, que las coberturas no se
  cosechan).

## 3. Ejemplo real

Campo en Río Negro (suelo arcilloso según SoilGrids), después de soja, trigo y soja; plan desde el
invierno 2027:

| Alternativa | Puntaje | Plan |
|---|---|---|
| 1 | 80 | Vicia → maíz → raigrás → soja → vicia → maíz |
| 2 | 80 | Vicia → maíz → trébol rojo por 2 años |
| 3 | 77 | Vicia → maíz → colza → sorgo de segunda → vicia → soja |

## 4. Límites (importante para el informe)

- **No mide ingreso.** Una cobertura (que no se cosecha) puntúa igual o más que un trigo, porque el
  puntaje solo mira clima, suelo, fechas y rotación. Por eso los planes tienden a usar coberturas en
  invierno; la diversidad de estrategias compensa en parte. Para incluir el ingreso hacen falta
  precios y costos (nice to have 6) o las prioridades del productor (8.2).
- **Las prioridades del productor todavía no cambian el resultado** (8.2).
- **Hereda los límites del motor de aptitud:** pendiente que no puntúa, suelo estimado a 250 m,
  clima promedio sin años secos o húmedos. Ver [motor-aptitud.md](motor-aptitud.md).
- **La búsqueda en haz no garantiza el mejor plan absoluto:** es una aproximación estándar para
  este tipo de problema; con 40 planes por paso, en las pruebas los resultados fueron estables.

## Preferencias del productor

Antes de generar, el productor indica (en `constraints`):

- `excludedCrops`: cultivos que no quiere o no puede sembrar. Nunca se sugieren; una pastura ya sembrada sigue su ciclo.
- `irrigation`: si tiene riego (cambia el puntaje de lluvia del motor de aptitud).

No hay opción de prioridades (cuidar el suelo, renta): se probó con ajustes de puntaje sin fuente y se sacó. Para volver a agregarla haría falta un criterio con respaldo (por ejemplo, el factor C de erosión para el suelo o precios y rendimientos de DIEA para la renta).
