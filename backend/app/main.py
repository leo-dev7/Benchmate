from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import SessionLocal, init_db
from app.routers import boards, builder, copilot, inventory, serial_ws
from app.services.builder_service import builder_service
from app.services.inventory_service import seed_inventory_if_empty
from app.services.serial_manager import serial_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    builder_service.ensure_local_config()
    db = SessionLocal()
    try:
        seed_inventory_if_empty(db)
    finally:
        db.close()
    yield
    await serial_manager.shutdown()


app = FastAPI(
    title="BenchMate — Copiloto Local de Bancada",
    description="Inventário elétrico, Pinout Guard determinístico, Monitor Serial + Auto-Debugger, Builder isolado e Copiloto IA.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(inventory.router)
app.include_router(boards.router)
app.include_router(serial_ws.router)
app.include_router(builder.router)
app.include_router(copilot.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": "BenchMate",
        "serial": serial_manager.get_status(),
        "builder": {
            "arduino_cli_available": builder_service.resolve_arduino_cli()[0] is not None,
        },
    }
