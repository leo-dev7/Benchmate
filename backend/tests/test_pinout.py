from __future__ import annotations

from app.services import pinout_service


def test_esp32_flash_pins_blocked():
    res = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [{"gpio": 6, "component_name": "LED", "signal_name": "OUT", "mode": "digital_out"}],
    )
    assert res["valid"] is False
    assert any(i["code"] == "FLASH_RESERVED_PIN" for i in res["issues"])


def test_esp32_input_only_pins_block_output_and_pullup():
    res = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 34, "component_name": "Rele", "signal_name": "IN", "mode": "digital_out"},
            {"gpio": 35, "component_name": "Botao", "signal_name": "BTN", "mode": "input_pullup"},
            {"gpio": 36, "component_name": "Pot", "signal_name": "SIG", "mode": "adc"},
        ],
        wifi_enabled=True,
    )
    assert res["valid"] is False
    codes = {i["code"] for i in res["issues"]}
    assert "INPUT_ONLY_OUTPUT_BLOCKED" in codes
    assert "INPUT_ONLY_NO_PULLUP" in codes
    # GPIO 36 as ADC1 should have no error
    assert not any(i["gpio"] == 36 and i["severity"] == "error" for i in res["issues"])


def test_esp32_strapping_pins_warn():
    res = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 12, "component_name": "Sensor", "signal_name": "OUT", "mode": "digital_in"},
            {"gpio": 2, "component_name": "LED", "signal_name": "STAT", "mode": "digital_out"},
            {"gpio": 15, "component_name": "Buzzer", "signal_name": "PWM", "mode": "pwm"},
        ],
        wifi_enabled=False,
    )
    assert res["valid"] is True
    strapping_warnings = [i for i in res["issues"] if i["code"] == "STRAPPING_PIN"]
    assert len(strapping_warnings) == 3


def test_esp32_adc2_wifi_conflict():
    # Wi-Fi ON -> ADC2 on GPIO 25 must fail
    res_on = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [{"gpio": 25, "component_name": "LDR", "signal_name": "AO", "mode": "adc"}],
        wifi_enabled=True,
    )
    assert res_on["valid"] is False
    assert any(i["code"] == "ADC2_WIFI_CONFLICT" for i in res_on["issues"])

    # Wi-Fi OFF -> ADC2 on GPIO 25 allowed
    res_off = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [{"gpio": 25, "component_name": "LDR", "signal_name": "AO", "mode": "adc"}],
        wifi_enabled=False,
    )
    assert res_off["valid"] is True


def test_i2c_shared_bus_allowed_vs_collision():
    # Valid shared I2C bus (0x3C and 0x76)
    valid_i2c = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 21, "component_name": "OLED", "signal_name": "SDA", "mode": "i2c_sda", "i2c_address": "0x3C"},
            {"gpio": 22, "component_name": "OLED", "signal_name": "SCL", "mode": "i2c_scl", "i2c_address": "0x3C"},
            {"gpio": 21, "component_name": "BME280", "signal_name": "SDA", "mode": "i2c_sda", "i2c_address": "0x76"},
            {"gpio": 22, "component_name": "BME280", "signal_name": "SCL", "mode": "i2c_scl", "i2c_address": "0x76"},
        ],
    )
    assert valid_i2c["valid"] is True

    # Same I2C address collision
    dup_addr = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 21, "component_name": "OLED1", "signal_name": "SDA", "mode": "i2c_sda", "i2c_address": "0x3C"},
            {"gpio": 21, "component_name": "OLED2", "signal_name": "SDA", "mode": "i2c_sda", "i2c_address": "0x3C"},
        ],
    )
    assert dup_addr["valid"] is False
    assert any(i["code"] == "I2C_ADDRESS_COLLISION" for i in dup_addr["issues"])

    # Non-I2C pin collision
    collision = pinout_service.validate_pinout(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 18, "component_name": "Servo", "signal_name": "PWM", "mode": "pwm"},
            {"gpio": 18, "component_name": "Buzzer", "signal_name": "OUT", "mode": "digital_out"},
        ],
    )
    assert collision["valid"] is False
    assert any(i["code"] == "PIN_COLLISION" for i in collision["issues"])


def test_export_pins_header_and_markdown():
    exported = pinout_service.export_pins_header(
        "esp32_devkit_v1_30p",
        [
            {"gpio": 21, "component_name": "OLED", "signal_name": "SDA", "mode": "i2c_sda", "i2c_address": "0x3C"},
            {"gpio": 22, "component_name": "OLED", "signal_name": "SCL", "mode": "i2c_scl", "i2c_address": "0x3C"},
            {"gpio": 32, "component_name": "Pot", "signal_name": "ADC", "mode": "adc"},
        ],
    )
    assert exported["valid"] is True
    assert "#define PIN_OLED_SDA" in exported["header_code"]
    assert "#define PIN_POT_ADC" in exported["header_code"]
    assert "GND comum" in exported["wiring_markdown"]
