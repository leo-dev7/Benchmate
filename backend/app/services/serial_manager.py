from __future__ import annotations

import asyncio
import math
import random
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator

import serial
import serial.tools.list_ports

from app.services.crash_analyzer import CrashAnalyzer

MOCK_PORT_NAME = "MOCK_ESP32"

USB_CHIP_BY_VID: dict[int, str] = {
    0x10C4: "CP2102 / CP210x (Silicon Labs)",
    0x1A86: "CH340 / CH341 / CH9102 (WCH)",
    0x0403: "FTDI FT232R",
    0x303A: "ESP32-S2 / S3 / C3 Native USB (Espressif)",
    0x2341: "Arduino Official USB",
    0x2A03: "Arduino Compatible USB",
    0x2E8A: "Raspberry Pi Pico (RP2040)",
}

MOCK_SCENARIOS: dict[str, list[str]] = {
    "boot": [
        "ets Jul 29 2019 12:21:46",
        "rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
        "configsip: 0, SPIWP:0xee",
        "mode:DIO, clock div:1, load:0x3fff0030,len:1344",
        "[BenchMate] === SERIAL HEARTBEAT + BLINK TEST ===",
        "[BenchMate] LED Pin: 2 | Core: ESP32 Arduino Core v3.x",
        "[HEARTBEAT] tick=0 uptime_ms=412 free_heap=298412 status=OK",
        "[HEARTBEAT] tick=1 uptime_ms=1413 free_heap=298412 status=OK",
    ],
    "i2c_scan": [
        "[BenchMate] === I2C SCANNER STARTED ===",
        "[I2C] Scanning bus 0x03..0x77...",
        "I2C device found at address 0x3C !",
        "I2C device found at address 0x76 !",
        "[I2C] Scan done. Total devices: 2",
    ],
    "brownout": [
        "ets Jul 29 2019 12:21:46",
        "rst:0xf (BROWNOUT_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
        "[WiFi] Enabling 2.4 GHz TX radio...",
        "Brownout detector was triggered",
    ],
    "guru_meditation": [
        "[App] Reading telemetry buffer pointer...",
        "Guru Meditation Error: Core  1 panic'ed (LoadProhibited). Exception was unhandled.",
        "Core  1 register dump:",
        "PC      : 0x400d12a4  PS      : 0x00060b30  A0      : 0x800d15f0  A1      : 0x3ffb2210",
        "Backtrace: 0x400d12a4:0x3ffb2210 0x400d15f0:0x3ffb2230 0x400e0118:0x3ffb2250",
        "ELF file SHA256: 0000000000000000",
        "Rebooting...",
    ],
    "watchdog": [
        "[Sensor] Waiting for echo pulse in blocking while()...",
        "E (10540) task_wdt: Task watchdog got triggered. The following tasks did not reset the watchdog in time:",
        "E (10540) task_wdt:  - IDLE0 (CPU 0)",
        "E (10540) task_wdt: Tasks currently running: CPU 0: loopTask",
    ],
    "wifi_scan": [
        "[BenchMate] === WI-FI 2.4GHZ + POWER STABILITY TEST ===",
        "[WiFi] Radio initialized without brownout.",
        "[WiFi] Starting 2.4GHz scan cycle #1",
        "[WiFi] Scan complete: 3 networks found.",
        "  - Bancada_Lab_2G (RSSI: -46 dBm, Ch: 6)",
        "  - IoT_Test_Net (RSSI: -62 dBm, Ch: 1)",
        "  - Oficina_Mesh (RSSI: -74 dBm, Ch: 11)",
        "[WiFi] Power rail stable after RF peak. Free heap=242180",
    ],
}


def identify_usb_chip(port_info: Any) -> str:
    vid = getattr(port_info, "vid", None)
    if vid in USB_CHIP_BY_VID:
        return USB_CHIP_BY_VID[vid]
    desc = f"{getattr(port_info, 'description', '')} {getattr(port_info, 'manufacturer', '')}".upper()
    if "CP210" in desc:
        return "CP2102 / CP210x (Silicon Labs)"
    if "CH340" in desc or "CH341" in desc or "CH9102" in desc:
        return "CH340 / CH341 (WCH)"
    if "FTDI" in desc or "FT232" in desc:
        return "FTDI FT232R"
    if "ESP32" in desc or "JTAG" in desc:
        return "ESP32-S3 / Native USB"
    if "ARDUINO" in desc:
        return "Arduino USB-Serial"
    if "PICO" in desc or "RP2040" in desc:
        return "Raspberry Pi Pico"
    return "USB-Serial Genérico"


class SerialManager:
    """Singleton async Serial Manager with exclusive port lock, 500-line ring buffer, and Mock Mode."""

    def __init__(self, max_lines: int = 500) -> None:
        self._port_lock = asyncio.Lock()
        self._buffer: deque[dict[str, Any]] = deque(maxlen=max_lines)
        self._adc_samples: deque[dict[str, Any]] = deque(maxlen=80)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._line_counter: int = 0

        self.analyzer = CrashAnalyzer()
        self.active_port: str | None = None
        self.active_baudrate: int = 115200
        self.is_connected: bool = False
        self.is_mock: bool = False
        self.is_suspended_for_upload: bool = False
        self.last_error: str | None = None

        self._serial_obj: serial.Serial | None = None
        self._reader_thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._loop: asyncio.AbstractEventLoop | None = None

        # Track suspend/resume lifecycle for observability and testing
        self.lock_audit_log: list[str] = []

    def list_ports(self) -> list[dict[str, Any]]:
        ports: list[dict[str, Any]] = []
        try:
            for p in serial.tools.list_ports.comports():
                ports.append(
                    {
                        "device": p.device,
                        "description": p.description or p.device,
                        "chip": identify_usb_chip(p),
                        "vid": f"0x{p.vid:04X}" if p.vid else None,
                        "pid": f"0x{p.pid:04X}" if p.pid else None,
                        "manufacturer": p.manufacturer,
                        "is_mock": False,
                    }
                )
        except Exception:
            pass

        ports.append(
            {
                "device": MOCK_PORT_NAME,
                "description": "Simulador Virtual ESP32 (Mock Mode offline)",
                "chip": "Simulador BenchMate (CP2102 virtual)",
                "vid": "0x10C4",
                "pid": "0xEA60",
                "manufacturer": "BenchMate Virtual Lab",
                "is_mock": True,
            }
        )
        return ports

    def get_status(self) -> dict[str, Any]:
        return {
            "connected": self.is_connected,
            "port": self.active_port,
            "baudrate": self.active_baudrate,
            "is_mock": self.is_mock,
            "suspended_for_upload": self.is_suspended_for_upload,
            "buffered_lines": len(self._buffer),
            "crash_count": len(self.analyzer.events),
            "i2c_devices": self.analyzer.get_i2c_devices(),
            "last_error": self.last_error,
        }

    def get_tail(self, lines: int = 60) -> list[dict[str, Any]]:
        n = max(1, min(lines, 500))
        return list(self._buffer)[-n:]

    def get_adc_samples(self) -> list[dict[str, Any]]:
        return list(self._adc_samples)

    def clear_buffer(self) -> None:
        self._buffer.clear()
        self._adc_samples.clear()
        self.analyzer.reset()
        self._broadcast_now({"kind": "cleared"})

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=250)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    def _broadcast_now(self, payload: dict[str, Any]) -> None:
        dead: list[asyncio.Queue[dict[str, Any]]] = []
        for q in list(self._subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except Exception:
                    dead.append(q)
        for q in dead:
            self._subscribers.discard(q)

    def push_line(self, text: str, source: str = "device") -> dict[str, Any]:
        self._line_counter += 1
        analysis = self.analyzer.analyze_line(text)
        entry: dict[str, Any] = {
            "id": self._line_counter,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "text": text,
            "source": source,
            "event": analysis["event"],
            "i2c_device": analysis["i2c_device"],
            "adc_sample": analysis["adc_sample"],
        }
        self._buffer.append(entry)
        if analysis["adc_sample"] is not None:
            self._adc_samples.append(analysis["adc_sample"])

        msg = {"kind": "line", "data": entry}
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._broadcast_now, msg)
        else:
            self._broadcast_now(msg)
        return entry

    def _close_physical_sync(self) -> None:
        self._stop_event.set()
        ser = self._serial_obj
        self._serial_obj = None
        try:
            if ser is not None and ser.is_open:
                ser.close()
        except Exception:
            pass
        thread = self._reader_thread
        self._reader_thread = None
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.5)

    def _reader_loop(self, ser: serial.Serial, port_name: str) -> None:
        try:
            while not self._stop_event.is_set() and ser.is_open:
                try:
                    raw = ser.readline()
                    if raw:
                        decoded = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                        self.push_line(decoded, source="device")
                except serial.SerialException as exc:
                    if not self._stop_event.is_set():
                        self.last_error = str(exc)
                        self.push_line(f"[BenchMate] Erro serial em {port_name}: {exc}", source="system")
                    break
                except Exception as exc:
                    if not self._stop_event.is_set():
                        self.last_error = str(exc)
                        self.push_line(f"[BenchMate] Falha na leitura serial: {exc}", source="system")
                    break
        finally:
            try:
                if ser.is_open:
                    ser.close()
            except Exception:
                pass
            if not self.is_suspended_for_upload:
                self.is_connected = False
                if self._loop and self._loop.is_running():
                    self._loop.call_soon_threadsafe(
                        self._broadcast_now, {"kind": "status", "data": self.get_status()}
                    )

    async def _connect_unlocked(self, port: str, baudrate: int = 115200) -> dict[str, Any]:
        self._loop = asyncio.get_running_loop()
        await asyncio.to_thread(self._close_physical_sync)
        self.last_error = None

        if port == MOCK_PORT_NAME:
            self.active_port = MOCK_PORT_NAME
            self.active_baudrate = baudrate
            self.is_connected = True
            self.is_mock = True
            self.push_line(
                f"[BenchMate] Conectado à porta virtual {MOCK_PORT_NAME} @ {baudrate} baud (Mock Mode).",
                source="system",
            )
            self._broadcast_now({"kind": "status", "data": self.get_status()})
            return self.get_status()

        def _open() -> serial.Serial:
            return serial.Serial(port=port, baudrate=baudrate, timeout=0.25)

        try:
            ser = await asyncio.to_thread(_open)
        except Exception as exc:
            self.is_connected = False
            self.is_mock = False
            self.last_error = str(exc)
            self.push_line(f"could not open port {port}: {exc}", source="system")
            raise RuntimeError(f"Não foi possível abrir {port}: {exc}") from exc

        self._serial_obj = ser
        self.active_port = port
        self.active_baudrate = baudrate
        self.is_connected = True
        self.is_mock = False
        self._stop_event.clear()

        self._reader_thread = threading.Thread(
            target=self._reader_loop,
            args=(ser, port),
            name=f"benchmate-serial-{port}",
            daemon=True,
        )
        self._reader_thread.start()
        self.push_line(f"[BenchMate] Monitor conectado em {port} @ {baudrate} baud.", source="system")
        self._broadcast_now({"kind": "status", "data": self.get_status()})
        return self.get_status()

    async def connect(self, port: str, baudrate: int = 115200) -> dict[str, Any]:
        async with self._port_lock:
            return await self._connect_unlocked(port, baudrate)

    async def _disconnect_unlocked(self, silent: bool = False) -> dict[str, Any]:
        prev_port = self.active_port
        await asyncio.to_thread(self._close_physical_sync)
        self.is_connected = False
        self.is_mock = False
        self.active_port = None
        if prev_port and not silent:
            self.push_line(f"[BenchMate] Porta {prev_port} desconectada.", source="system")
        self._broadcast_now({"kind": "status", "data": self.get_status()})
        return self.get_status()

    async def disconnect(self) -> dict[str, Any]:
        async with self._port_lock:
            return await self._disconnect_unlocked()

    async def send_data(self, data: str, add_newline: bool = True) -> dict[str, Any]:
        async with self._port_lock:
            if not self.is_connected:
                raise RuntimeError("Nenhuma porta serial conectada.")
            payload = f"{data}\n" if add_newline and not data.endswith("\n") else data
            self.push_line(f">> {data}", source="tx")
            if self.is_mock:
                # Simple echo/command handler in mock mode
                cmd = data.strip().lower()
                if cmd in {"ping", "status"}:
                    self.push_line("[MOCK_ESP32] PONG heap=295120 status=OK", source="device")
                elif cmd == "i2c":
                    for ln in MOCK_SCENARIOS["i2c_scan"]:
                        self.push_line(ln, source="device")
                else:
                    self.push_line(f"[MOCK_ESP32] RX: {data.strip()}", source="device")
                return {"sent": True, "port": self.active_port}

            ser = self._serial_obj
            if ser is None or not ser.is_open:
                raise RuntimeError("Porta serial física não está aberta.")

            def _write() -> None:
                ser.write(payload.encode("utf-8"))
                ser.flush()

            await asyncio.to_thread(_write)
            return {"sent": True, "port": self.active_port}

    @asynccontextmanager
    async def suspend_for_upload(self, target_port: str) -> AsyncIterator[None]:
        """
        Exclusive port lock for arduino-cli uploads & micro-tests.
        Cleanly releases the active serial port before flashing, waits for OS release,
        and automatically reopens the monitor after upload completes.
        """
        async with self._port_lock:
            was_connected = self.is_connected
            prev_port = self.active_port
            prev_baud = self.active_baudrate
            should_release = was_connected and (prev_port == target_port or not self.is_mock)

            self.is_suspended_for_upload = True
            if should_release and prev_port:
                self.lock_audit_log.append(f"release:{prev_port}")
                self.push_line(
                    f"[BenchMate] Liberando porta {prev_port} exclusivamente para upload...",
                    source="system",
                )
                await self._disconnect_unlocked(silent=True)
                # Give OS driver time to release COM/tty handle
                await asyncio.sleep(0.35 if prev_port != MOCK_PORT_NAME else 0.05)

            try:
                yield
            finally:
                self.is_suspended_for_upload = False
                if should_release and prev_port:
                    await asyncio.sleep(0.45 if prev_port != MOCK_PORT_NAME else 0.05)
                    self.lock_audit_log.append(f"reopen:{prev_port}")
                    try:
                        await self._connect_unlocked(prev_port, prev_baud)
                        self.push_line(
                            f"[BenchMate] Monitor reaberto automaticamente em {prev_port} após upload.",
                            source="system",
                        )
                    except Exception as exc:
                        self.push_line(
                            f"[BenchMate] Aviso: não foi possível reabrir {prev_port} automaticamente: {exc}",
                            source="system",
                        )

    async def inject_mock_scenario(self, scenario: str, delay_ms: int = 35) -> dict[str, Any]:
        self._loop = asyncio.get_running_loop()
        if not self.is_connected:
            await self.connect(MOCK_PORT_NAME, 115200)

        scenario_key = scenario.strip().lower()
        emitted: list[dict[str, Any]] = []

        if scenario_key == "adc_stream":
            self.push_line("[BenchMate] === ADC LIVE READER ON PIN 34 (MOCK) ===", source="device")
            base = 2048
            for i in range(16):
                wave = int(900 * math.sin(i * 0.55) + random.randint(-45, 45))
                raw = max(0, min(4095, base + wave))
                mv = int((raw * 3300) / 4095)
                entry = self.push_line(f"ADC_SAMPLE={raw} mV={mv}", source="device")
                emitted.append(entry)
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
        elif scenario_key in MOCK_SCENARIOS:
            for line in MOCK_SCENARIOS[scenario_key]:
                entry = self.push_line(line, source="device")
                emitted.append(entry)
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
        else:
            raise ValueError(
                f"Cenário mock desconhecido: '{scenario}'. "
                f"Disponíveis: {sorted(list(MOCK_SCENARIOS.keys()) + ['adc_stream'])}"
            )

        return {
            "scenario": scenario_key,
            "lines_emitted": len(emitted),
            "crashes_detected": len(self.analyzer.events),
            "i2c_devices": self.analyzer.get_i2c_devices(),
            "adc_samples_count": len(self._adc_samples),
        }

    async def shutdown(self) -> None:
        async with self._port_lock:
            await self._disconnect_unlocked(silent=True)


serial_manager = SerialManager()
