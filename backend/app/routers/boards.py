from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import pinout_service

router = APIRouter(prefix="/api/boards", tags=["boards"])


class PinAssignmentInput(BaseModel):
    gpio: int
    component_name: str = Field(..., min_length=1)
    signal_name: str = Field(..., min_length=1)
    mode: str = "digital_out"
    i2c_address: str | None = None
    voltage: str | None = None
    notes: str = ""


class PinoutValidateRequest(BaseModel):
    assignments: list[PinAssignmentInput] = Field(default_factory=list)
    wifi_enabled: bool = True


@router.get("")
def list_boards():
    return {"boards": pinout_service.list_boards()}


@router.get("/{board_id}")
def get_board(board_id: str):
    try:
        return pinout_service.get_board(board_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{board_id}/validate-pinout")
def validate_pinout(board_id: str, payload: PinoutValidateRequest):
    try:
        raw = [a.model_dump(exclude_none=True) for a in payload.assignments]
        return pinout_service.validate_pinout(
            board_id=board_id,
            assignments=raw,
            wifi_enabled=payload.wifi_enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{board_id}/export-pins")
def export_pins(board_id: str, payload: PinoutValidateRequest):
    try:
        raw = [a.model_dump(exclude_none=True) for a in payload.assignments]
        return pinout_service.export_pins_header(
            board_id=board_id,
            assignments=raw,
            wifi_enabled=payload.wifi_enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
