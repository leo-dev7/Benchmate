from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import (
    ARDUINO_BUILDS_DIR,
    ARDUINO_CONFIG_FILE,
    ARDUINO_DATA_DIR,
    ARDUINO_DOWNLOADS_DIR,
    ARDUINO_LOCAL_DIR,
    ARDUINO_USER_DIR,
    MICRO_TESTS_DIR,
    TOOLS_ARDUINO_DIR,
)
from app.services.crash_analyzer import CrashAnalyzer, find_addr2line_binary
from app.services.serial_manager import MOCK_PORT_NAME, serial_manager

MICRO_TEST_CATALOG: dict[str, dict[str, str]] = {
    "serial_heartbeat": {
        "name": "Serial Heartbeat + Blink",
        "file": "serial_heartbeat.ino",
        "description": "Confirma upload, cabo USB, baud rate 115200 e pisca o LED onboard.",
        "mock_scenario": "boot",
    },
    "i2c_scanner": {
        "name": "I2C Scanner",
        "file": "i2c_scanner.ino",
        "description": "Varre o barramento I2C (0x03-0x77) e identifica módulos como OLED 0x3C e BME280 0x76.",
        "mock_scenario": "i2c_scan",
    },
    "adc_reader": {
        "name": "ADC Live Reader",
        "file": "adc_reader.ino",
        "description": "Lê continuamente um pino ADC1 e envia amostras para gráfico em tempo real.",
        "mock_scenario": "adc_stream",
    },
    "wifi_24ghz_scan": {
        "name": "Wi-Fi 2.4 GHz + Estabilidade",
        "file": "wifi_24ghz_scan.ino",
        "description": "Ativa rádio Wi-Fi 2.4 GHz, escaneia redes e testa estabilidade de alimentação contra brownout.",
        "mock_scenario": "wifi_scan",
    },
}


class BuilderService:
    """Isolated arduino-cli wrapper strictly using ./.arduino-local/arduino-cli.yaml."""

    def __init__(self) -> None:
        self.last_compile_result: dict[str, Any] | None = None
        self.last_upload_result: dict[str, Any] | None = None

    def ensure_local_config(self) -> Path:
        for d in (
            ARDUINO_LOCAL_DIR,
            ARDUINO_DATA_DIR,
            ARDUINO_DOWNLOADS_DIR,
            ARDUINO_USER_DIR,
            ARDUINO_BUILDS_DIR,
            TOOLS_ARDUINO_DIR,
        ):
            d.mkdir(parents=True, exist_ok=True)

        if not ARDUINO_CONFIG_FILE.exists():
            yaml_content = (
                "board_manager:\n"
                "  additional_urls:\n"
                "    - https://espressif.github.io/arduino-esp32/package_esp32_index.json\n"
                "    - https://github.com/earlephilhower/arduino-pico/releases/download/global/package_rp2040_index.json\n"
                "directories:\n"
                f"  data: {ARDUINO_DATA_DIR.resolve().as_posix()}\n"
                f"  downloads: {ARDUINO_DOWNLOADS_DIR.resolve().as_posix()}\n"
                f"  user: {ARDUINO_USER_DIR.resolve().as_posix()}\n"
                "telemetry:\n"
                "  enabled: false\n"
            )
            ARDUINO_CONFIG_FILE.write_text(yaml_content, encoding="utf-8")
        return ARDUINO_CONFIG_FILE

    def resolve_arduino_cli(self) -> tuple[Path | None, str]:
        """Prioritize ./tools/arduino-cli/arduino-cli(.exe), then fallback to PATH."""
        exe_name = "arduino-cli.exe" if os.name == "nt" else "arduino-cli"
        local_bin = TOOLS_ARDUINO_DIR / exe_name
        if local_bin.is_file():
            return local_bin.resolve(), "local_tools"

        path_bin = shutil.which("arduino-cli")
        if path_bin:
            return Path(path_bin).resolve(), "system_path"

        return None, "missing"

    def _base_cmd(self, cli_bin: Path) -> list[str]:
        cfg = self.ensure_local_config()
        return [str(cli_bin), "--config-file", str(cfg.resolve())]

    def _run_cli_sync(self, args: list[str], timeout: int = 180) -> tuple[int, str, str]:
        cli_bin, _ = self.resolve_arduino_cli()
        if cli_bin is None:
            return (
                127,
                "",
                (
                    "arduino-cli não encontrado em ./tools/arduino-cli/ nem no PATH. "
                    "O BenchMate continua funcional no modo offline/MOCK_ESP32. "
                    "Consulte o README.md para baixar o binário localmente em ./tools/arduino-cli/."
                ),
            )
        cmd = [*self._base_cmd(cli_bin), *args]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def get_environment_status(self) -> dict[str, Any]:
        cfg = self.ensure_local_config()
        cli_bin, source = self.resolve_arduino_cli()
        addr2line = find_addr2line_binary()

        status: dict[str, Any] = {
            "arduino_cli_available": cli_bin is not None,
            "arduino_cli_path": str(cli_bin) if cli_bin else None,
            "arduino_cli_source": source,
            "arduino_cli_version": None,
            "config_file": str(cfg.resolve()),
            "isolated_directories": {
                "data": str(ARDUINO_DATA_DIR.resolve()),
                "downloads": str(ARDUINO_DOWNLOADS_DIR.resolve()),
                "user": str(ARDUINO_USER_DIR.resolve()),
                "builds": str(ARDUINO_BUILDS_DIR.resolve()),
            },
            "installed_cores": [],
            "esp32_core_version": None,
            "esp32_core_major": None,
            "addr2line_available": addr2line is not None,
            "addr2line_path": str(addr2line) if addr2line else None,
        }

        if cli_bin is None:
            return status

        rc, out, _ = self._run_cli_sync(["version", "--format", "json"], timeout=15)
        if rc == 0 and out.strip():
            try:
                vdata = json.loads(out)
                status["arduino_cli_version"] = vdata.get("VersionString") or out.strip()
            except ValueError:
                status["arduino_cli_version"] = out.strip()

        rc_core, out_core, _ = self._run_cli_sync(["core", "list", "--format", "json"], timeout=20)
        if rc_core == 0 and out_core.strip():
            try:
                parsed = json.loads(out_core)
                # arduino-cli v1.x wraps under {"platforms": [...]}, older returns list
                platforms = parsed.get("platforms", parsed) if isinstance(parsed, dict) else parsed
                if isinstance(platforms, list):
                    for plat in platforms:
                        cid = plat.get("id") or plat.get("ID") or ""
                        cver = plat.get("installed_version") or plat.get("Installed") or ""
                        cname = plat.get("name") or plat.get("Name") or cid
                        status["installed_cores"].append(
                            {"id": cid, "version": cver, "name": cname}
                        )
                        if cid == "esp32:esp32" and cver:
                            status["esp32_core_version"] = cver
                            m = re.match(r"(\d+)\.", str(cver))
                            if m:
                                status["esp32_core_major"] = f"v{m.group(1)}.x"
            except ValueError:
                pass

        return status

    def list_micro_tests(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for test_id, meta in MICRO_TEST_CATALOG.items():
            ino_path = MICRO_TESTS_DIR / meta["file"]
            code = ino_path.read_text(encoding="utf-8") if ino_path.exists() else ""
            result.append(
                {
                    "id": test_id,
                    "name": meta["name"],
                    "description": meta["description"],
                    "filename": meta["file"],
                    "code": code,
                }
            )
        return result

    def _prepare_sketch_dir(self, code: str, sketch_name: str) -> tuple[Path, Path]:
        self.ensure_local_config()
        safe_name = re.sub(r"[^A-Za-z0-9_]", "_", sketch_name).strip("_") or "benchmate_sketch"
        sketch_dir = ARDUINO_BUILDS_DIR / safe_name
        output_dir = sketch_dir / "out"
        sketch_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)
        ino_file = sketch_dir / f"{safe_name}.ino"
        ino_file.write_text(code, encoding="utf-8")
        return sketch_dir, output_dir

    async def compile_sketch(
        self,
        fqbn: str,
        code: str,
        sketch_name: str = "benchmate_sketch",
    ) -> dict[str, Any]:
        sketch_dir, output_dir = self._prepare_sketch_dir(code, sketch_name)
        cli_bin, source = self.resolve_arduino_cli()
        cfg = self.ensure_local_config()

        if cli_bin is None:
            result = {
                "success": False,
                "fqbn": fqbn,
                "sketch_dir": str(sketch_dir),
                "config_file": str(cfg.resolve()),
                "cli_source": source,
                "stdout": "",
                "stderr": (
                    "arduino-cli não está instalado em ./tools/arduino-cli/ nem no PATH. "
                    "Baixe o binário em ./tools/arduino-cli/ para compilar firmwares reais."
                ),
                "elf_path": None,
                "detected_issues": [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            self.last_compile_result = result
            return result

        rc, stdout, stderr = await asyncio.to_thread(
            self._run_cli_sync,
            [
                "compile",
                "--fqbn",
                fqbn,
                "--output-dir",
                str(output_dir),
                str(sketch_dir),
            ],
            240,
        )

        elf_files = sorted(output_dir.glob("*.elf"), key=lambda p: p.stat().st_mtime, reverse=True)
        elf_path = elf_files[0] if elf_files else None
        if elf_path:
            serial_manager.analyzer.set_last_elf(elf_path)

        temp_analyzer = CrashAnalyzer()
        detected_issues = temp_analyzer.analyze_text_block(f"{stdout}\n{stderr}")

        result = {
            "success": rc == 0,
            "return_code": rc,
            "fqbn": fqbn,
            "sketch_dir": str(sketch_dir),
            "config_file": str(cfg.resolve()),
            "cli_source": source,
            "stdout": stdout,
            "stderr": stderr,
            "elf_path": str(elf_path) if elf_path else None,
            "detected_issues": detected_issues,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.last_compile_result = result
        return result

    async def upload_sketch(
        self,
        fqbn: str,
        port: str,
        code: str,
        sketch_name: str = "benchmate_sketch",
    ) -> dict[str, Any]:
        cfg = self.ensure_local_config()

        # Mock Mode upload path: exercises the exclusive serial lock cleanly without physical board
        if port == MOCK_PORT_NAME:
            sketch_dir, _ = self._prepare_sketch_dir(code, sketch_name)
            async with serial_manager.suspend_for_upload(MOCK_PORT_NAME):
                await asyncio.sleep(0.08)
            serial_manager.push_line(
                f"[Builder MOCK] Upload simulado concluído ({fqbn}) -> {MOCK_PORT_NAME} (sketch salvo em {sketch_dir.name}).",
                source="system",
            )
            await serial_manager.inject_mock_scenario("boot", delay_ms=10)
            result = {
                "success": True,
                "mock": True,
                "fqbn": fqbn,
                "port": port,
                "config_file": str(cfg.resolve()),
                "stdout": f"[MOCK] Compiled & uploaded {sketch_name}.ino to {MOCK_PORT_NAME} ({fqbn}).",
                "stderr": "",
                "detected_issues": [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            self.last_upload_result = result
            return result

        # Real hardware upload: compile first, then exclusively lock & release serial port before upload
        compile_res = await self.compile_sketch(fqbn=fqbn, code=code, sketch_name=sketch_name)
        if not compile_res["success"]:
            self.last_upload_result = {
                **compile_res,
                "port": port,
                "stage": "compile",
            }
            return self.last_upload_result

        sketch_dir = Path(compile_res["sketch_dir"])
        output_dir = sketch_dir / "out"

        async with serial_manager.suspend_for_upload(port):
            rc, stdout, stderr = await asyncio.to_thread(
                self._run_cli_sync,
                [
                    "upload",
                    "-p",
                    port,
                    "--fqbn",
                    fqbn,
                    "--input-dir",
                    str(output_dir),
                ],
                180,
            )

        detected_issues = serial_manager.analyzer.analyze_text_block(f"{stdout}\n{stderr}")
        if stdout:
            for ln in stdout.splitlines()[-8:]:
                serial_manager.push_line(f"[upload] {ln}", source="system")
        if stderr and rc != 0:
            for ln in stderr.splitlines()[-8:]:
                serial_manager.push_line(f"[upload-err] {ln}", source="system")

        result = {
            "success": rc == 0,
            "mock": False,
            "return_code": rc,
            "fqbn": fqbn,
            "port": port,
            "config_file": str(cfg.resolve()),
            "compile_stdout": compile_res["stdout"],
            "stdout": stdout,
            "stderr": stderr,
            "elf_path": compile_res.get("elf_path"),
            "detected_issues": detected_issues,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.last_upload_result = result
        return result

    async def run_micro_test(
        self,
        test_name: str,
        fqbn: str,
        port: str,
        adc_pin: int = 34,
    ) -> dict[str, Any]:
        meta = MICRO_TEST_CATALOG.get(test_name)
        if meta is None:
            raise ValueError(
                f"Micro-teste desconhecido: '{test_name}'. Disponíveis: {list(MICRO_TEST_CATALOG.keys())}"
            )

        ino_path = MICRO_TESTS_DIR / meta["file"]
        code = ino_path.read_text(encoding="utf-8")
        if test_name == "adc_reader":
            code = f"#define BENCHMATE_ADC_PIN {int(adc_pin)}\n" + code

        if port == MOCK_PORT_NAME:
            async with serial_manager.suspend_for_upload(MOCK_PORT_NAME):
                await asyncio.sleep(0.05)
            serial_manager.push_line(
                f"[Micro-Test MOCK] Executando '{meta['name']}' em {MOCK_PORT_NAME} ({fqbn})...",
                source="system",
            )
            mock_res = await serial_manager.inject_mock_scenario(meta["mock_scenario"], delay_ms=15)
            return {
                "success": True,
                "mock": True,
                "test_name": test_name,
                "display_name": meta["name"],
                "fqbn": fqbn,
                "port": port,
                "i2c_devices": serial_manager.analyzer.get_i2c_devices(),
                "adc_samples": serial_manager.get_adc_samples()[-16:],
                "crashes": serial_manager.analyzer.get_events(),
                "mock_result": mock_res,
            }

        upload_res = await self.upload_sketch(
            fqbn=fqbn,
            port=port,
            code=code,
            sketch_name=f"microtest_{test_name}",
        )
        if not upload_res["success"]:
            return {
                "success": False,
                "mock": False,
                "test_name": test_name,
                "display_name": meta["name"],
                "upload_result": upload_res,
            }

        # Ensure monitor is connected and listen briefly for test output
        if not serial_manager.is_connected:
            try:
                await serial_manager.connect(port, 115200)
            except Exception:
                pass
        await asyncio.sleep(2.5)
        return {
            "success": True,
            "mock": False,
            "test_name": test_name,
            "display_name": meta["name"],
            "fqbn": fqbn,
            "port": port,
            "upload_result": upload_res,
            "tail": serial_manager.get_tail(25),
            "i2c_devices": serial_manager.analyzer.get_i2c_devices(),
            "adc_samples": serial_manager.get_adc_samples()[-20:],
            "crashes": serial_manager.analyzer.get_events(),
        }


builder_service = BuilderService()
