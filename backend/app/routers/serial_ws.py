from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.services.serial_manager import serial_manager

router = APIRouter(tags=["serial"])


class SerialConnectRequest(BaseModel):
    port: str
    baudrate: int = 115200


class SerialSendRequest(BaseModel):
    data: str
    add_newline: bool = True


class MockInjectRequest(BaseModel):
    scenario: str
    delay_ms: int = 25


@router.get("/api/serial/ports")
def list_serial_ports():
    return {"ports": serial_manager.list_ports()}


@router.get("/api/serial/status")
def get_serial_status():
    return serial_manager.get_status()


@router.post("/api/serial/connect")
async def connect_serial(payload: SerialConnectRequest):
    try:
        return await serial_manager.connect(payload.port, payload.baudrate)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/serial/disconnect")
async def disconnect_serial():
    return await serial_manager.disconnect()


@router.post("/api/serial/send")
async def send_serial(payload: SerialSendRequest):
    try:
        return await serial_manager.send_data(payload.data, add_newline=payload.add_newline)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/serial/clear")
def clear_serial():
    serial_manager.clear_buffer()
    return {"cleared": True}


@router.post("/api/serial/mock/inject")
async def inject_mock(payload: MockInjectRequest):
    try:
        return await serial_manager.inject_mock_scenario(
            payload.scenario, delay_ms=payload.delay_ms
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/serial/tail")
def get_serial_tail(lines: int = Query(default=60, ge=1, le=500)):
    return {
        "lines": serial_manager.get_tail(lines),
        "adc_samples": serial_manager.get_adc_samples(),
        "status": serial_manager.get_status(),
    }


@router.get("/api/serial/crashes")
def get_crashes():
    return {
        "crashes": serial_manager.analyzer.get_events(),
        "i2c_devices": serial_manager.analyzer.get_i2c_devices(),
    }


@router.websocket("/ws/serial")
async def serial_websocket(websocket: WebSocket):
    await websocket.accept()
    queue = serial_manager.subscribe()
    try:
        # Initial snapshot
        await websocket.send_json(
            {
                "kind": "init",
                "status": serial_manager.get_status(),
                "lines": serial_manager.get_tail(120),
                "crashes": serial_manager.analyzer.get_events(),
                "i2c_devices": serial_manager.analyzer.get_i2c_devices(),
                "adc_samples": serial_manager.get_adc_samples(),
            }
        )

        async def _sender():
            while True:
                msg = await queue.get()
                await websocket.send_json(msg)

        async def _receiver():
            while True:
                raw = await websocket.receive_json()
                action = raw.get("action")
                if action == "send" and raw.get("data") is not None:
                    try:
                        await serial_manager.send_data(str(raw["data"]))
                    except RuntimeError as exc:
                        await websocket.send_json({"kind": "error", "message": str(exc)})
                elif action == "ping":
                    await websocket.send_json({"kind": "pong"})

        sender_task = asyncio.create_task(_sender())
        receiver_task = asyncio.create_task(_receiver())
        done, pending = await asyncio.wait(
            [sender_task, receiver_task], return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        for task in done:
            exc = task.exception()
            if exc and not isinstance(exc, WebSocketDisconnect):
                raise exc
    except WebSocketDisconnect:
        pass
    finally:
        serial_manager.unsubscribe(queue)
