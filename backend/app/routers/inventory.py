from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services import inventory_service

router = APIRouter(prefix="/api/inventory", tags=["inventory"])

CategoryType = Literal[
    "board", "sensor", "actuator", "driver", "passive", "power", "display", "module"
]
LogicVoltageType = Literal["3.3V", "5V", "3.3V-5V", "other"]
ProtocolType = Literal["GPIO", "I2C", "SPI", "UART", "ADC", "PWM", "ONEWIRE", "NONE"]


class InventoryItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    category: CategoryType = "sensor"
    quantity: int = Field(default=1, ge=0)
    logic_voltage: LogicVoltageType = "3.3V"
    supply_voltage_min: float = Field(default=3.3, ge=0.0)
    supply_voltage_max: float = Field(default=3.3, ge=0.0)
    typical_current_ma: float = Field(default=10.0, ge=0.0)
    peak_current_ma: float = Field(default=20.0, ge=0.0)
    protocol: ProtocolType = "GPIO"
    i2c_default_address: str | None = None
    requires_support_hardware: list[str] = Field(default_factory=list)
    notes: str = ""


class InventoryItemUpdate(BaseModel):
    name: str | None = None
    category: CategoryType | None = None
    quantity: int | None = Field(default=None, ge=0)
    logic_voltage: LogicVoltageType | None = None
    supply_voltage_min: float | None = Field(default=None, ge=0.0)
    supply_voltage_max: float | None = Field(default=None, ge=0.0)
    typical_current_ma: float | None = Field(default=None, ge=0.0)
    peak_current_ma: float | None = Field(default=None, ge=0.0)
    protocol: ProtocolType | None = None
    i2c_default_address: str | None = None
    requires_support_hardware: list[str] | None = None
    notes: str | None = None


class ValidateProjectRequest(BaseModel):
    board_id: str = "esp32_devkit_v1_30p"
    item_ids: list[int] = Field(default_factory=list)
    wifi_enabled: bool = True


@router.get("")
def list_inventory(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return {"items": inventory_service.list_items(db, category=category, search=search)}


@router.post("", status_code=201)
def create_inventory_item(payload: InventoryItemCreate, db: Session = Depends(get_db)):
    return inventory_service.create_item(db, payload.model_dump())


@router.put("/{item_id}")
def update_inventory_item(
    item_id: int, payload: InventoryItemUpdate, db: Session = Depends(get_db)
):
    updated = inventory_service.update_item(
        db, item_id, payload.model_dump(exclude_unset=True)
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Componente não encontrado.")
    return updated


@router.delete("/{item_id}")
def delete_inventory_item(item_id: int, db: Session = Depends(get_db)):
    ok = inventory_service.delete_item(db, item_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Componente não encontrado.")
    return {"deleted": True, "id": item_id}


@router.post("/validate-project")
def validate_project(payload: ValidateProjectRequest, db: Session = Depends(get_db)):
    try:
        return inventory_service.validate_project_power_and_voltage(
            db=db,
            board_id=payload.board_id,
            item_ids=payload.item_ids,
            wifi_enabled=payload.wifi_enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
