# JuxtaCrop

Herramienta de apoyo a la decisión para planificar rotaciones de cultivos en Uruguay. Proyecto del Reto NASA, Universidad Católica del Uruguay, basado en la propuesta presentada a *Field Shift: Adapting Farms with NASA Data* (NASA Space Apps Challenge 2026).

El productor delimita su campo y sus parcelas en un mapa, carga el historial de cultivos y recibe hasta tres rotaciones alternativas para las seis temporadas siguientes. Cada puntaje se explica con el clima, el suelo y las reglas de rotación que lo originan, y se evalúa en años secos, normales y húmedos. El plan se puede editar y exportar a PDF o Excel.

![Rotación recomendada para un potrero](docs/img/rotacion-recomendada.jpg)

![Detalle de una temporada: componentes del puntaje y escenarios de lluvia](docs/img/detalle-de-temporada.jpg)

## Cómo funciona

- **Aptitud (0 a 100):** método EcoCrop de la FAO. Combina clima (temperatura y lluvia del ciclo del cultivo) y suelo (textura y pH), con una componente de rotación. Verde desde 70, amarillo desde 40.
- **Escenarios:** la lluvia de cada ciclo en 2001–2025 se divide en terciles. La mediana de cada uno define el año seco, normal y húmedo.
- **Rotación y calendario:** reglas y fechas de siembra de INIA, INTA, Facultad de Agronomía y MGAP.
- **Generador:** búsqueda por haz con tope de pasturas y alternativas que difieren en al menos tres temporadas.

| Dato | Fuente |
|---|---|
| Lluvia y humedad superficial | NASA POWER (MERRA-2) |
| Temperatura | ERA5 vía Open-Meteo |
| Suelo (textura, pH, carbono) | SoilGrids 2.0 |
| Pendiente | Copernicus DEM GLO-90 |
| Vegetación (NDVI) | MODIS MOD13Q1 |
| Suelos de referencia | CONEAT (MGAP) |
| Localidades | IDE Uruguay |
| Parámetros de cultivos | EcoCrop (FAO) |

NASA POWER y ERA5 se eligieron comparándolos con 15 estaciones de INUMET ([validación](docs/validacion/estaciones.md)). Detalle del método en [`docs/requisitos`](docs/requisitos).

## Ejecución

Con Docker:

```
docker compose up --build
```

Sin Docker (Python 3.12 y Node 20):

```
cd backend && pip install -r requirements.txt && python -m uvicorn app.main:app --port 8000
cd frontend && npm ci && VITE_API_URL=http://localhost:8000 npm run dev
```

| Servicio | URL |
|---|---|
| Aplicación | http://localhost:5173 |
| API (documentación) | http://localhost:8000/docs |

La aplicación consulta las fuentes de datos en línea, por lo que requiere conexión a internet.

## Pruebas

```
cd backend && python -m pytest
cd frontend && npm test
cd frontend && npm run test:e2e   # con la aplicación levantada
```

La integración continua ejecuta las tres suites en cada push ([`tests.yml`](.github/workflows/tests.yml)).

## API (`/api/v1`)

| Método y ruta | Función |
|---|---|
| `GET /crops` | Catálogo de cultivos |
| `GET /locations/search?q=` | Buscar localidades |
| `POST /conditions`, `POST /vegetation` | Condiciones ambientales y NDVI |
| `POST /suitability` | Aptitud de cada cultivo por parcela y temporada |
| `POST /rotation-checks` | Revisión de las reglas de rotación del historial |
| `POST /rotation-suggestions` | Rotaciones alternativas |
| `POST /plan-check` | Evaluación del plan editado por el productor |
| `POST /reports` | Informe en PDF o Excel |
| `PUT /fields`, `GET /fields/{id}` | Guardar y leer un campo |

## Estructura

```
backend/    FastAPI. app/domain: aptitud, rotación, generador; config/: cultivos, calendario y reglas
frontend/   React, Vite, Leaflet
docs/       requisitos y método, validación con estaciones, decisión de fuentes (ADR)
```

## Limitaciones

Es un producto mínimo viable. Las reglas fueron revisadas por un único ingeniero agrónomo, y los puntajes no se contrastaron con rendimientos observados. Las decisiones deben revisarse con un profesional.

## Equipo

Ignacio Carbajal, Manuela Guédez, Tadeo Rodríguez y Guillermo Tula. Profesores: Ing. Sebastián Feirrés e Ing. Rodrigo Lujambio, MBA.
