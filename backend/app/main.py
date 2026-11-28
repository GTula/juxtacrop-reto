from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import v1
from app.core.errors import register_error_handlers

app = FastAPI(title="JuxtaCrop API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)
app.include_router(v1.router)


@app.get("/health")
def health():
    return {"status": "ok"}
