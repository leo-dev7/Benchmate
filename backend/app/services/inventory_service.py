from __future__ import annotations

import json
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SEED_INVENTORY_PATH
from app.db.models import InventoryItem
from app.services.pinout_service import get_board

INDUCTIVE_KEYWORDS = (
    "motor",
    "relé",
    "rele",
    "relay",
    "solenoide",
    "solenoid",
    "servo",
    "bomba",
    "pump",
    "bobina",
    "atuador",
)
SELF_DRIVEN_INDUCTIVE_KEYWORDS = ("servo", "sg90", "mg996", "módulo relé", "modulo rele", "optoacoplador")
LEVEL_SHIFT_KEYWORDS = ("conversor de nível", "conversor de nivel", "level shift", "divisor resistivo", "txs0108", "bss138")
DRIVER_KEYWORDS = ("driver", "ponte h", "l298", "l293", "tb6612", "mosfet", "transistor", "tip120", "uln2003", "drv8833")
FLYBACK_KEYWORDS = ("flyback", "1n4007", "1n4001", "1n4004", "1n5819", "diodo")
POWER_KEYWORDS = ("fonte", "power supply", "step-down", "buck", "bateria", "mb102")


def serialize_item(item: InventoryItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "quantity": item.quantity,
        "logic_voltage": item.logic_voltage,
        "supply_voltage_min": item.supply_voltage_min,
        "supply_voltage_max": item.supply_voltage_max,
        "typical_current_ma": item.typical_current_ma,
        "peak_current_ma": item.peak_current_ma,
        "protocol": item.protocol,
        "i2c_default_address": item.i2c_default_address,
        "requires_support_hardware": item.support_hardware_list,
        "notes": item.notes,
    }


def seed_inventory_if_empty(db: Session) -> int:
    existing = db.scalar(select(InventoryItem.id).limit(1))
    if existing is not None:
        return 0
    if not SEED_INVENTORY_PATH.exists():
        return 0

    raw_items = json.loads(SEED_INVENTORY_PATH.read_text(encoding="utf-8"))
    count = 0
    for entry in raw_items:
        item = InventoryItem(
            name=entry["name"],
            category=entry["category"],
            quantity=int(entry.get("quantity", 1)),
            logic_voltage=entry.get("logic_voltage", "3.3V"),
            supply_voltage_min=float(entry.get("supply_voltage_min", 3.3)),
            supply_voltage_max=float(entry.get("supply_voltage_max", 3.3)),
            typical_current_ma=float(entry.get("typical_current_ma", 10.0)),
            peak_current_ma=float(entry.get("peak_current_ma", 20.0)),
            protocol=entry.get("protocol", "GPIO"),
            i2c_default_address=entry.get("i2c_default_address"),
            requires_support_hardware=json.dumps(
                entry.get("requires_support_hardware", []), ensure_ascii=False
            ),
            notes=entry.get("notes", ""),
        )
        db.add(item)
        count += 1
    db.commit()
    return count


def list_items(
    db: Session,
    category: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    stmt = select(InventoryItem).order_by(InventoryItem.category, InventoryItem.name)
    if category:
        stmt = stmt.where(InventoryItem.category == category)
    items = list(db.scalars(stmt).all())
    if search:
        q = search.strip().lower()
        items = [
            it
            for it in items
            if q in it.name.lower()
            or q in it.notes.lower()
            or q in it.protocol.lower()
            or (it.i2c_default_address and q in it.i2c_default_address.lower())
        ]
    return [serialize_item(it) for it in items]


def get_item(db: Session, item_id: int) -> InventoryItem | None:
    return db.get(InventoryItem, item_id)


def create_item(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    support = payload.get("requires_support_hardware", [])
    item = InventoryItem(
        name=payload["name"],
        category=payload["category"],
        quantity=int(payload.get("quantity", 1)),
        logic_voltage=payload.get("logic_voltage", "3.3V"),
        supply_voltage_min=float(payload.get("supply_voltage_min", 3.3)),
        supply_voltage_max=float(payload.get("supply_voltage_max", 3.3)),
        typical_current_ma=float(payload.get("typical_current_ma", 10.0)),
        peak_current_ma=float(payload.get("peak_current_ma", 20.0)),
        protocol=payload.get("protocol", "GPIO"),
        i2c_default_address=payload.get("i2c_default_address"),
        requires_support_hardware=json.dumps(support, ensure_ascii=False),
        notes=payload.get("notes", ""),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_item(item)


def update_item(db: Session, item_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    item = db.get(InventoryItem, item_id)
    if item is None:
        return None

    for field in (
        "name",
        "category",
        "quantity",
        "logic_voltage",
        "supply_voltage_min",
        "supply_voltage_max",
        "typical_current_ma",
        "peak_current_ma",
        "protocol",
        "i2c_default_address",
        "notes",
    ):
        if field in payload and payload[field] is not None:
            setattr(item, field, payload[field])

    if "requires_support_hardware" in payload and payload["requires_support_hardware"] is not None:
        item.support_hardware_list = list(payload["requires_support_hardware"])

    db.commit()
    db.refresh(item)
    return serialize_item(item)


def delete_item(db: Session, item_id: int) -> bool:
    item = db.get(InventoryItem, item_id)
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def _matches_any(text: str, keywords: tuple[str, ...]) -> bool:
    low = text.lower()
    return any(k in low for k in keywords)


def _item_identity_text(item: InventoryItem) -> str:
    """Identity text of what the component IS (name + category), excluding required support hardware."""
    return f"{item.name} {item.category}".lower()


def _item_text(item: InventoryItem) -> str:
    return f"{item.name} {item.category} {item.notes} {' '.join(item.support_hardware_list)}".lower()


def validate_project_power_and_voltage(
    db: Session,
    board_id: str,
    item_ids: list[int],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    board = get_board(board_id)
    all_inventory = list(db.scalars(select(InventoryItem)).all())
    inventory_by_id = {it.id: it for it in all_inventory}

    selected_items: list[InventoryItem] = []
    unknown_ids: list[int] = []
    for iid in item_ids:
        found = inventory_by_id.get(iid)
        if found is None:
            unknown_ids.append(iid)
        else:
            selected_items.append(found)

    # Filter out duplicate board items from current sum so the board isn't double counted
    peripherals = [it for it in selected_items if it.category != "board"]

    board_typical = float(board.get("base_typical_current_ma", 50.0))
    if board.get("has_wifi") and wifi_enabled:
        board_peak = float(board.get("wifi_peak_current_ma", 450.0))
    else:
        board_peak = float(board.get("base_peak_current_ma", 120.0))

    periph_typical = sum(float(it.typical_current_ma) for it in peripherals)
    periph_peak = sum(float(it.peak_current_ma) for it in peripherals)

    total_typical_ma = round(board_typical + periph_typical, 1)
    total_peak_ma = round(board_peak + periph_peak, 1)
    recommended_supply_ma = int(math.ceil(total_peak_ma * 1.30))

    # Helpers present in current selection vs anywhere in stock (match identity only, never requirements)
    def has_in_selection(keywords: tuple[str, ...], category: str | None = None) -> bool:
        for it in selected_items:
            if category and it.category == category:
                return True
            if _matches_any(_item_identity_text(it), keywords):
                return True
        return False

    def has_in_stock(keywords: tuple[str, ...], category: str | None = None) -> bool:
        for it in all_inventory:
            if it.quantity <= 0:
                continue
            if category and it.category == category:
                return True
            if _matches_any(_item_identity_text(it), keywords):
                return True
        return False

    has_level_shifter = has_in_selection(LEVEL_SHIFT_KEYWORDS)
    has_driver = has_in_selection(DRIVER_KEYWORDS, category="driver")
    has_flyback = has_in_selection(FLYBACK_KEYWORDS)
    has_external_power = has_in_selection(POWER_KEYWORDS, category="power")

    board_logic = board.get("logic_voltage", "3.3V")
    issues: list[dict[str, Any]] = []
    missing_support_to_buy: list[str] = []
    available_support_in_stock: list[str] = []

    if unknown_ids:
        issues.append(
            {
                "severity": "warning",
                "code": "UNKNOWN_ITEM_IDS",
                "item": None,
                "message": f"IDs de inventário não encontrados: {unknown_ids}",
            }
        )

    for it in peripherals:
        id_txt = _item_identity_text(it)

        # 1. Logic Voltage Compatibility
        if board_logic == "3.3V" and it.logic_voltage == "5V":
            if not has_level_shifter:
                in_stock_hint = (
                    "Você já possui um conversor de nível/divisor em estoque — adicione-o ao projeto."
                    if has_in_stock(LEVEL_SHIFT_KEYWORDS)
                    else "Falta comprar: conversor de nível lógico 3.3V<->5V ou resistores para divisor resistivo."
                )
                issues.append(
                    {
                        "severity": "error",
                        "code": "VOLTAGE_5V_ON_3V3_BOARD",
                        "item": it.name,
                        "message": (
                            f"BLOQUEANTE: '{it.name}' usa lógica 5V, incompatível com {board['name']} (3.3V). "
                            f"Use conversor de nível lógico ou divisor resistivo. {in_stock_hint}"
                        ),
                    }
                )
                if has_in_stock(LEVEL_SHIFT_KEYWORDS):
                    available_support_in_stock.append("Conversor de Nível Lógico 3.3V<->5V")
                else:
                    missing_support_to_buy.append("Conversor de Nível Lógico 3.3V<->5V ou Divisor Resistivo")
            else:
                issues.append(
                    {
                        "severity": "info",
                        "code": "VOLTAGE_ADAPTED",
                        "item": it.name,
                        "message": f"'{it.name}' (5V) protegido por conversor de nível/divisor selecionado.",
                    }
                )
        elif board_logic == "5V" and it.logic_voltage == "3.3V":
            if not has_level_shifter:
                issues.append(
                    {
                        "severity": "error" if it.supply_voltage_max < 4.5 else "warning",
                        "code": "VOLTAGE_3V3_ON_5V_BOARD",
                        "item": it.name,
                        "message": (
                            f"'{it.name}' opera estritamente em 3.3V (máx. {it.supply_voltage_max}V), "
                            f"mas {board['name']} usa lógica 5V. Utilize conversor de nível lógico bidirecional."
                        ),
                    }
                )

        # 2. Inductive Load Protection Check
        is_inductive = it.category == "actuator" or _matches_any(id_txt, INDUCTIVE_KEYWORDS)
        if is_inductive:
            is_self_driven = _matches_any(id_txt, SELF_DRIVEN_INDUCTIVE_KEYWORDS)
            missing_parts: list[str] = []

            if not is_self_driven:
                if not has_driver:
                    missing_parts.append("driver/MOSFET/Ponte H")
                    if has_in_stock(DRIVER_KEYWORDS, category="driver"):
                        available_support_in_stock.append("Driver / MOSFET / Ponte H")
                    else:
                        missing_support_to_buy.append("Driver Ponte H ou MOSFET logic-level")
                if not has_flyback:
                    missing_parts.append("diodo flyback (ex: 1N4007)")
                    if has_in_stock(FLYBACK_KEYWORDS):
                        available_support_in_stock.append("Diodo Flyback 1N4007")
                    else:
                        missing_support_to_buy.append("Diodo Flyback (1N4007)")

            if not has_external_power and (it.peak_current_ma >= 200 or not is_self_driven):
                missing_parts.append("fonte externa dedicada (com GND comum)")
                if has_in_stock(POWER_KEYWORDS, category="power"):
                    available_support_in_stock.append("Fonte Externa 5V")
                else:
                    missing_support_to_buy.append("Fonte Externa 5V (mín. 2A)")

            if missing_parts:
                issues.append(
                    {
                        "severity": "error",
                        "code": "INDUCTIVE_LOAD_UNPROTECTED",
                        "item": it.name,
                        "message": (
                            f"BLOQUEANTE: Carga indutiva '{it.name}' sem proteção completa no projeto! "
                            f"Adicione: {', '.join(missing_parts)}."
                        ),
                    }
                )

        # 3. Check explicit support hardware notes
        for req in it.support_hardware_list:
            req_low = req.lower()
            matched_in_stock = any(
                any(tok in _item_identity_text(inv) for tok in req_low.split() if len(tok) > 3)
                and inv.quantity > 0
                for inv in all_inventory
            )
            if matched_in_stock:
                available_support_in_stock.append(f"{req} (para {it.name})")
            else:
                missing_support_to_buy.append(f"{req} (para {it.name})")

    # 4. USB 500mA power budget warning
    if recommended_supply_ma > 500 and not has_external_power:
        issues.append(
            {
                "severity": "warning",
                "code": "EXCEEDS_USB_500MA",
                "item": None,
                "message": (
                    f"Fonte recomendada ({recommended_supply_ma} mA com 30% de margem) excede o limite "
                    f"típico de 500 mA de uma porta USB 2.0. Use fonte externa regulada com GND comum "
                    f"e capacitor de desacoplamento (470uF) para evitar Brownout."
                ),
            }
        )

    # Stock vs Buy summary
    in_stock = [
        {"id": it.id, "name": it.name, "quantity": it.quantity, "category": it.category}
        for it in selected_items
        if it.quantity > 0
    ]
    out_of_stock = [
        {"id": it.id, "name": it.name, "quantity": it.quantity, "category": it.category}
        for it in selected_items
        if it.quantity <= 0
    ]

    # Check if selected board exists in inventory
    board_in_stock = any(
        it.category == "board"
        and it.quantity > 0
        and (
            board["id"].split("_")[0] in it.name.lower()
            or board["mcu"].lower().split()[0] in it.name.lower()
        )
        for it in all_inventory
    )

    blocking_errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]

    return {
        "board_id": board_id,
        "board_name": board["name"],
        "board_logic_voltage": board_logic,
        "board_in_stock": board_in_stock,
        "wifi_enabled": wifi_enabled,
        "safe_to_build": len(blocking_errors) == 0,
        "power_budget": {
            "board_typical_ma": board_typical,
            "board_peak_ma": board_peak,
            "peripherals_typical_ma": round(periph_typical, 1),
            "peripherals_peak_ma": round(periph_peak, 1),
            "total_typical_ma": total_typical_ma,
            "total_peak_ma": total_peak_ma,
            "safety_margin_percent": 30,
            "recommended_supply_ma": recommended_supply_ma,
        },
        "error_count": len(blocking_errors),
        "warning_count": len(warnings),
        "issues": issues,
        "bom": {
            "in_stock": in_stock,
            "out_of_stock": out_of_stock,
            "support_in_stock": sorted(set(available_support_in_stock)),
            "support_to_buy": sorted(set(missing_support_to_buy)),
        },
    }
