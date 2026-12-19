from __future__ import annotations

import asyncio

import mcp_server


EXPECTED_TOOLS = {
    "list_inventory",
    "validate_project_power_and_voltage",
    "validate_pinout",
    "export_pins_header",
    "list_serial_ports",
    "get_serial_tail",
    "get_detected_crashes",
    "compile_sketch",
    "upload_sketch",
    "run_micro_test",
}


def test_mcp_registers_all_required_tools():
    async def _list():
        tools = await mcp_server.mcp.list_tools()
        return {t.name for t in tools}

    registered = asyncio.run(_list())
    assert EXPECTED_TOOLS.issubset(registered)


def test_mcp_tool_direct_execution():
    ports = mcp_server.list_serial_ports()
    assert any(p["device"] == "MOCK_ESP32" for p in ports)

    inv = mcp_server.list_inventory()
    assert len(inv) >= 10

    pin_res = mcp_server.validate_pinout(
        "esp32_devkit_v1_30p",
        [{"gpio": 34, "component_name": "LED", "signal_name": "OUT", "mode": "digital_out"}],
        wifi_enabled=True,
    )
    assert pin_res["valid"] is False
