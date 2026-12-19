from __future__ import annotations

from app.services import inventory_service


def test_seed_inventory_and_crud(db_session):
    items = inventory_service.list_items(db_session)
    assert len(items) >= 10

    created = inventory_service.create_item(
        db_session,
        {
            "name": "Sensor Teste INA219",
            "category": "sensor",
            "quantity": 3,
            "logic_voltage": "3.3V-5V",
            "supply_voltage_min": 3.0,
            "supply_voltage_max": 5.5,
            "typical_current_ma": 1.0,
            "peak_current_ma": 2.0,
            "protocol": "I2C",
            "i2c_default_address": "0x40",
            "requires_support_hardware": [],
            "notes": "Monitor de corrente I2C",
        },
    )
    assert created["id"] is not None
    assert created["name"] == "Sensor Teste INA219"

    updated = inventory_service.update_item(db_session, created["id"], {"quantity": 5})
    assert updated is not None
    assert updated["quantity"] == 5

    assert inventory_service.delete_item(db_session, created["id"]) is True
    assert inventory_service.get_item(db_session, created["id"]) is None


def test_power_budget_esp32_wifi_margin(db_session):
    items = inventory_service.list_items(db_session)
    oled = next(i for i in items if "SSD1306" in i["name"])
    bme = next(i for i in items if "BME280" in i["name"])

    report = inventory_service.validate_project_power_and_voltage(
        db_session,
        board_id="esp32_devkit_v1_30p",
        item_ids=[oled["id"], bme["id"]],
        wifi_enabled=True,
    )
    assert report["safe_to_build"] is True
    budget = report["power_budget"]
    assert budget["board_peak_ma"] == 450.0
    assert budget["total_peak_ma"] == round(450.0 + oled["peak_current_ma"] + bme["peak_current_ma"], 1)
    assert budget["recommended_supply_ma"] >= int(budget["total_peak_ma"] * 1.30)


def test_blocking_error_5v_sensor_on_3v3_esp32(db_session):
    items = inventory_service.list_items(db_session)
    hcsr04 = next(i for i in items if "HC-SR04" in i["name"])
    level_shifter = next(i for i in items if "Conversor de Nível" in i["name"])

    # Without level shifter -> blocking error
    bad_report = inventory_service.validate_project_power_and_voltage(
        db_session,
        board_id="esp32_devkit_v1_30p",
        item_ids=[hcsr04["id"]],
        wifi_enabled=False,
    )
    assert bad_report["safe_to_build"] is False
    assert any(i["code"] == "VOLTAGE_5V_ON_3V3_BOARD" for i in bad_report["issues"])

    # With level shifter -> safe
    ok_report = inventory_service.validate_project_power_and_voltage(
        db_session,
        board_id="esp32_devkit_v1_30p",
        item_ids=[hcsr04["id"], level_shifter["id"]],
        wifi_enabled=False,
    )
    assert ok_report["safe_to_build"] is True


def test_blocking_error_inductive_motor_without_driver_flyback_power(db_session):
    items = inventory_service.list_items(db_session)
    motor = next(i for i in items if "Motor DC" in i["name"])
    driver = next(i for i in items if "L298N" in i["name"])
    flyback = next(i for i in items if "1N4007" in i["name"])
    power = next(i for i in items if "Fonte Chaveada" in i["name"])
    level_shifter = next(i for i in items if "Conversor de Nível" in i["name"])

    bad_report = inventory_service.validate_project_power_and_voltage(
        db_session,
        board_id="esp32_devkit_v1_30p",
        item_ids=[motor["id"]],
        wifi_enabled=True,
    )
    assert bad_report["safe_to_build"] is False
    assert any(i["code"] == "INDUCTIVE_LOAD_UNPROTECTED" for i in bad_report["issues"])

    ok_report = inventory_service.validate_project_power_and_voltage(
        db_session,
        board_id="esp32_devkit_v1_30p",
        item_ids=[motor["id"], driver["id"], flyback["id"], power["id"], level_shifter["id"]],
        wifi_enabled=True,
    )
    assert ok_report["safe_to_build"] is True
