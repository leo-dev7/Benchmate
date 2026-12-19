#!/usr/bin/env python3
r"""
BenchMate Local MCP Server (FastMCP via stdio).

IMPORTANT: Always run using the project's isolated virtual environment Python:
  Windows:     backend\.venv\Scripts\python.exe backend\mcp_server.py
  Linux/macOS: backend/.venv/bin/python backend/mcp_server.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastmcp import FastMCP

from app.db.database import SessionLocal, init_db
from app.services import inventory_service, pinout_service
from app.services.builder_service import builder_service
from app.services.serial_manager import serial_manager

# Ensure SQLite schema, seed data, and local Arduino config are ready
init_db()
builder_service.ensure_local_config()
with SessionLocal() as _init_db:
    inventory_service.seed_inventory_if_empty(_init_db)

mcp = FastMCP(
    "BenchMate",
    instructions=(
        "Servidor MCP local do BenchMate para projetos embarcados (ESP32, Arduino Uno, Raspberry Pi Pico). "
        "Gerencia inventário físico, validação elétrica (3.3V/5V, corrente +30%, cargas indutivas), "
        "Pinout Guard determinístico, monitor serial com detecção de crashes e compilação/upload isolados via arduino-cli."
    ),
)


@mcp.tool()
def list_inventory(category: str | None = None) -> list[dict[str, Any]]:
    """Lista os componentes físicos cadastrados na bancada (SQLite local). Opcionalmente filtra por categoria."""
    with SessionLocal() as db:
        return inventory_service.list_items(db, category=category)


@mcp.tool()
def validate_project_power_and_voltage(
    board_id: str,
    item_ids: list[int],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    """
    Valida compatibilidade elétrica (3.3V vs 5V), cargas indutivas (driver + flyback + fonte externa),
    orçamento de corrente (típica/pico com 30% de margem) e disponibilidade em estoque para uma placa e lista de peças.
    """
    with SessionLocal() as db:
        return inventory_service.validate_project_power_and_voltage(
            db=db,
            board_id=board_id,
            item_ids=item_ids,
            wifi_enabled=wifi_enabled,
        )


@mcp.tool()
def validate_pinout(
    board_id: str,
    assignments: list[dict[str, Any]],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    """
    Executa validação determinística de pinagem (Flash 6-11, Input-Only 34/35/36/39, Strapping 0/2/12/15,
    conflito ADC2 + Wi-Fi, colisões de pinos e barramento I2C compartilhado).
    """
    return pinout_service.validate_pinout(
        board_id=board_id,
        assignments=assignments,
        wifi_enabled=wifi_enabled,
    )


@mcp.tool()
def export_pins_header(
    board_id: str,
    assignments: list[dict[str, Any]],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    """Gera o arquivo pins.h em C++ com #define, comentários de segurança e tabela Markdown de ligações (com GND comum)."""
    return pinout_service.export_pins_header(
        board_id=board_id,
        assignments=assignments,
        wifi_enabled=wifi_enabled,
    )


@mcp.tool()
def list_serial_ports() -> list[dict[str, Any]]:
    """Lista todas as portas seriais USB físicas (com identificação de chip CP2102/CH340/FTDI) + porta virtual MOCK_ESP32."""
    return serial_manager.list_ports()


@mcp.tool()
def get_serial_tail(lines: int = 60) -> list[dict[str, Any]]:
    """Retorna as últimas N linhas (máx. 500) do ring buffer em memória do Monitor Serial."""
    return serial_manager.get_tail(lines=lines)


@mcp.tool()
def get_detected_crashes() -> dict[str, Any]:
    """Retorna eventos de falha detectados automaticamente (Brownout, Guru Meditation + Backtrace, WDT, Upload) e dispositivos I2C."""
    return {
        "crashes": serial_manager.analyzer.get_events(),
        "i2c_devices": serial_manager.analyzer.get_i2c_devices(),
        "serial_status": serial_manager.get_status(),
    }


@mcp.tool()
async def compile_sketch(fqbn: str, code: str) -> dict[str, Any]:
    """Compila um sketch C++/Arduino usando o arduino-cli isolado (.arduino-local/arduino-cli.yaml) e salva o .elf."""
    return await builder_service.compile_sketch(fqbn=fqbn, code=code)


@mcp.tool()
async def upload_sketch(fqbn: str, port: str, code: str) -> dict[str, Any]:
    """
    Compila e grava um sketch na porta informada (ou MOCK_ESP32), fechando automaticamente o monitor serial
    com lock exclusivo antes do upload e reabrindo-o ao terminar.
    """
    return await builder_service.upload_sketch(fqbn=fqbn, port=port, code=code)


@mcp.tool()
async def run_micro_test(
    test_name: str,
    fqbn: str,
    port: str,
    adc_pin: int = 34,
) -> dict[str, Any]:
    """
    Executa um dos 4 micro-testes embutidos na bancada:
    'serial_heartbeat', 'i2c_scanner', 'adc_reader' ou 'wifi_24ghz_scan'.
    """
    return await builder_service.run_micro_test(
        test_name=test_name,
        fqbn=fqbn,
        port=port,
        adc_pin=adc_pin,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
