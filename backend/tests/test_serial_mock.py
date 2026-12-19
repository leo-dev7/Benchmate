from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.serial_manager import MOCK_PORT_NAME, serial_manager


def test_ports_include_mock_and_connect_inject_crashes():
    serial_manager.clear_buffer()
    with TestClient(app) as client:
        ports_res = client.get("/api/serial/ports")
        assert ports_res.status_code == 200
        ports = ports_res.json()["ports"]
        assert any(p["device"] == MOCK_PORT_NAME and p["is_mock"] is True for p in ports)

        conn = client.post("/api/serial/connect", json={"port": MOCK_PORT_NAME, "baudrate": 115200})
        assert conn.status_code == 200
        assert conn.json()["connected"] is True
        assert conn.json()["port"] == MOCK_PORT_NAME

        # Inject brownout + guru meditation + i2c scan
        r_brown = client.post("/api/serial/mock/inject", json={"scenario": "brownout", "delay_ms": 0})
        assert r_brown.status_code == 200
        r_guru = client.post("/api/serial/mock/inject", json={"scenario": "guru_meditation", "delay_ms": 0})
        assert r_guru.status_code == 200
        r_i2c = client.post("/api/serial/mock/inject", json={"scenario": "i2c_scan", "delay_ms": 0})
        assert r_i2c.status_code == 200

        crashes_res = client.get("/api/serial/crashes")
        assert crashes_res.status_code == 200
        data = crashes_res.json()
        crash_types = {c["type"] for c in data["crashes"]}
        assert "brownout" in crash_types
        assert "guru_meditation" in crash_types
        i2c_addrs = {d["address"] for d in data["i2c_devices"]}
        assert "0x3C" in i2c_addrs
        assert "0x76" in i2c_addrs

        # Check tail & send command
        send_res = client.post("/api/serial/send", json={"data": "ping"})
        assert send_res.status_code == 200
        tail_res = client.get("/api/serial/tail?lines=30")
        assert tail_res.status_code == 200
        assert any("PONG" in ln["text"] for ln in tail_res.json()["lines"])


def test_exclusive_port_lock_during_upload_and_micro_test():
    serial_manager.clear_buffer()
    serial_manager.lock_audit_log.clear()

    with TestClient(app) as client:
        # Connect to MOCK_ESP32 first
        conn = client.post("/api/serial/connect", json={"port": MOCK_PORT_NAME, "baudrate": 115200})
        assert conn.status_code == 200
        assert conn.json()["connected"] is True

        # Trigger upload on MOCK_ESP32 -> must release port, upload, and reopen automatically
        upl = client.post(
            "/api/builder/upload",
            json={
                "fqbn": "esp32:esp32:esp32",
                "port": MOCK_PORT_NAME,
                "code": "void setup() {} void loop() {}",
            },
        )
        assert upl.status_code == 200
        assert upl.json()["success"] is True
        assert f"release:{MOCK_PORT_NAME}" in serial_manager.lock_audit_log
        assert f"reopen:{MOCK_PORT_NAME}" in serial_manager.lock_audit_log

        # Port must be back online after upload
        status = client.get("/api/serial/status").json()
        assert status["connected"] is True
        assert status["port"] == MOCK_PORT_NAME

        # Trigger ADC micro-test in mock mode
        mt = client.post(
            "/api/builder/micro-test/adc_reader",
            json={"fqbn": "esp32:esp32:esp32", "port": MOCK_PORT_NAME, "adc_pin": 34},
        )
        assert mt.status_code == 200
        assert mt.json()["success"] is True
        assert len(mt.json()["adc_samples"]) >= 10


def test_websocket_serial_stream_and_builder_env():
    serial_manager.clear_buffer()
    with TestClient(app) as client:
        env = client.get("/api/builder/env")
        assert env.status_code == 200
        env_data = env.json()
        assert ".arduino-local" in env_data["config_file"]
        assert "arduino_cli_available" in env_data

        with client.websocket_connect("/ws/serial") as ws:
            init_msg = ws.receive_json()
            assert init_msg["kind"] == "init"
            ws.send_json({"action": "ping"})
            pong = ws.receive_json()
            assert pong["kind"] == "pong"


def test_copilot_graceful_response_and_boards_api():
    with TestClient(app) as client:
        boards = client.get("/api/boards").json()["boards"]
        assert len(boards) == 3
        board_ids = {b["id"] for b in boards}
        assert {"esp32_devkit_v1_30p", "arduino_uno", "rp2040_pico"} == board_ids

        cop = client.post(
            "/api/copilot/ask",
            json={
                "mode": "new_project",
                "board_id": "esp32_devkit_v1_30p",
                "prompt": "Estação meteorológica com BME280 e OLED",
            },
        )
        assert cop.status_code == 200
        assert "response" in cop.json()
        assert "injected_context" in cop.json()
