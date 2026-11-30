# JuxtaCrop

Herramienta de apoyo a la decisión para planificar rotaciones de cultivos (Reto NASA – UCU).

## Requisitos
- Docker Desktop

## Levantar todo
```
docker compose up --build
```

| Servicio | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend (docs de la API) | http://localhost:8000/docs |

Frenar: `Ctrl+C`.

## Tests
```
docker compose run --rm backend pytest
```

## API (`/api/v1`)
La búsqueda de localidades consulta IDE Uruguay. Las condiciones consultan lluvia y temperatura en NASA POWER. Las comparaciones y alternativas usan respuestas simuladas (`"simulated": true`).

| Método y ruta | Función |
|---|---|
| `GET /crops` | Catálogo de cultivos (`backend/config/cultivos.json`) |
| `GET /locations/search?q=` | Buscar ubicaciones |
| `POST /conditions` | Condiciones ambientales |
| `POST /plan-comparisons` | Comparar dos planes |
| `POST /rotation-suggestions` | Rotaciones alternativas |

## Estructura
- `frontend/` – Vite + React
- `backend/` – FastAPI
- `docs/` – requisitos, diseño, ADRs
- `demo/` – prototipo inicial
