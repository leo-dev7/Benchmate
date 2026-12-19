from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    logic_voltage: Mapped[str] = mapped_column(String(20), nullable=False, default="3.3V")
    supply_voltage_min: Mapped[float] = mapped_column(Float, nullable=False, default=3.3)
    supply_voltage_max: Mapped[float] = mapped_column(Float, nullable=False, default=3.3)
    typical_current_ma: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    peak_current_ma: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    protocol: Mapped[str] = mapped_column(String(20), nullable=False, default="GPIO")
    i2c_default_address: Mapped[str | None] = mapped_column(String(16), nullable=True)
    requires_support_hardware: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    @property
    def support_hardware_list(self) -> list[str]:
        try:
            data = json.loads(self.requires_support_hardware or "[]")
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    @support_hardware_list.setter
    def support_hardware_list(self, value: list[str]) -> None:
        self.requires_support_hardware = json.dumps(value, ensure_ascii=False)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    board_id: Mapped[str] = mapped_column(String(80), nullable=False, default="esp32_devkit_v1_30p")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    wifi_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    pin_assignments: Mapped[list["PinAssignment"]] = relationship(
        "PinAssignment", back_populates="project", cascade="all, delete-orphan"
    )


class PinAssignment(Base):
    __tablename__ = "pin_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True
    )
    board_id: Mapped[str] = mapped_column(String(80), nullable=False)
    gpio: Mapped[int] = mapped_column(Integer, nullable=False)
    component_name: Mapped[str] = mapped_column(String(120), nullable=False)
    signal_name: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(40), nullable=False, default="digital_out")
    i2c_address: Mapped[str | None] = mapped_column(String(16), nullable=True)
    voltage: Mapped[str] = mapped_column(String(20), nullable=False, default="3.3V")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    project: Mapped[Project | None] = relationship("Project", back_populates="pin_assignments")


class SerialLogSession(Base):
    __tablename__ = "serial_log_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    port: Mapped[str] = mapped_column(String(80), nullable=False)
    baudrate: Mapped[int] = mapped_column(Integer, nullable=False, default=115200)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    crash_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
