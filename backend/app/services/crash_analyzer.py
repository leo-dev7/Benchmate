from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import ARDUINO_BUILDS_DIR, ARDUINO_DATA_DIR

KNOWN_I2C_DEVICES: dict[str, str] = {
    "0x20": "Expansor I/O PCF8574 / MCP23017",
    "0x23": "Sensor de Luminosidade BH1750",
    "0x27": "Display LCD 16x2/20x4 (PCF8574)",
    "0x3c": "Display OLED SSD1306 / SH1106 (128x64)",
    "0x3d": "Display OLED SSD1306 (Endereço alt.)",
    "0x3f": "Display LCD 16x2/20x4 (PCF8574A)",
    "0x40": "Sensor INA219 / HTU21D / Driver PWM PCA9685",
    "0x48": "ADC 16-bit ADS1115 / Sensor TMP102",
    "0x50": "Memória EEPROM AT24Cxx",
    "0x57": "Oxímetro MAX30102 / EEPROM AT24C32",
    "0x68": "IMU MPU6050 / RTC DS3231 / DS1307",
    "0x69": "IMU MPU6050 (AD0=HIGH)",
    "0x76": "Sensor BME280 / BMP280",
    "0x77": "Sensor BME280 / BMP280 / BMP180",
}

PANIC_EXPLANATIONS: dict[str, str] = {
    "LoadProhibited": "Tentativa de leitura de endereço de memória inválido (geralmente ponteiro NULL, não inicializado ou já liberado).",
    "StoreProhibited": "Tentativa de escrita em endereço de memória inválido (ponteiro NULL, buffer overflow ou escrita em memória somente leitura).",
    "InstrFetchProhibited": "Salto de execução para endereço inválido (callback corrompido, ponteiro de função NULL ou pilha corrompida).",
    "IllegalInstruction": "Instrução de CPU inválida (corrupção de stack/heap ou incompatibilidade de binário).",
    "IntegerDivideByZero": "Divisão inteira por zero detectada no firmware.",
    "LoadStoreAlignment": "Acesso desalinhado à memória (cast inválido de ponteiro de bytes para int32/struct).",
    "DoubleException": "Exceção dupla (falha ocorrida dentro do próprio tratador de exceção, comum em stack overflow).",
    "Unhandled debug exception": "Stack overflow ou breakpoint de hardware disparado.",
}

RE_BROWNOUT = re.compile(r"Brownout detector was triggered", re.IGNORECASE)
RE_GURU = re.compile(
    r"Guru Meditation Error:\s*Core\s*(\d+)\s*panic'ed\s*\(([^)]+)\)", re.IGNORECASE
)
RE_BACKTRACE = re.compile(r"Backtrace:\s*(.+)", re.IGNORECASE)
RE_HEX_ADDR = re.compile(r"(0x[0-9a-fA-F]{6,8})(?::0x[0-9a-fA-F]{6,8})?")
RE_WDT = re.compile(
    r"(Task watchdog got triggered|Interrupt wdt timeout|wdt reset|TG\dWDT_SYS_RESET)",
    re.IGNORECASE,
)
RE_UPLOAD_CONNECT = re.compile(
    r"(Failed to connect to ESP32|Timed out waiting for packet header|Wrong boot mode detected)",
    re.IGNORECASE,
)
RE_PERMISSION = re.compile(
    r"(Permission denied.*tty|could not open port.*Permission|Access is denied|Resource busy)",
    re.IGNORECASE,
)
RE_I2C_ADDR = re.compile(
    r"(?:I2C\s+device\s+found\s+at\s+address|Found\s+I2C\s+device\s+at|I2C_FOUND[:=])\s*(0x[0-9a-fA-F]{2})",
    re.IGNORECASE,
)
RE_ADC_SAMPLE = re.compile(r"ADC_SAMPLE[:=]\s*(\d+)(?:[,;\s]+mV[:=]\s*(\d+))?", re.IGNORECASE)


def find_addr2line_binary(arch_hint: str = "esp32") -> Path | None:
    """Search for addr2line inside .arduino-local/data/packages/ first, then PATH."""
    exe_suffix = ".exe" if os.name == "nt" else ""
    preferred_names = [
        f"xtensa-esp32-elf-addr2line{exe_suffix}",
        f"xtensa-esp-elf-addr2line{exe_suffix}",
        f"riscv32-esp-elf-addr2line{exe_suffix}",
        f"arm-none-eabi-addr2line{exe_suffix}",
    ]
    if "pico" in arch_hint.lower() or "rp2040" in arch_hint.lower():
        preferred_names = [f"arm-none-eabi-addr2line{exe_suffix}"] + preferred_names

    packages_dir = ARDUINO_DATA_DIR / "packages"
    if packages_dir.exists():
        for bin_name in preferred_names:
            for match in packages_dir.rglob(bin_name):
                if match.is_file():
                    return match

    for bin_name in preferred_names:
        found = shutil.which(bin_name)
        if found:
            return Path(found)
    return None


def find_latest_elf() -> Path | None:
    if not ARDUINO_BUILDS_DIR.exists():
        return None
    elves = sorted(
        ARDUINO_BUILDS_DIR.rglob("*.elf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return elves[0] if elves else None


def decode_backtrace(
    backtrace_line: str,
    elf_path: str | Path | None = None,
    arch_hint: str = "esp32",
) -> dict[str, Any]:
    addresses = RE_HEX_ADDR.findall(backtrace_line)
    if not addresses:
        return {
            "decoded": False,
            "reason": "Nenhum endereço hexadecimal válido encontrado no Backtrace.",
            "raw_addresses": [],
            "frames": [],
        }

    resolved_elf = Path(elf_path) if elf_path else find_latest_elf()
    if resolved_elf is None or not resolved_elf.exists():
        return {
            "decoded": False,
            "reason": (
                "Arquivo .elf da última compilação não encontrado em .arduino-local/builds/. "
                "Compile o firmware pelo BenchMate para habilitar decodificação automática."
            ),
            "raw_addresses": addresses,
            "frames": [],
        }

    addr2line = find_addr2line_binary(arch_hint=arch_hint)
    if addr2line is None:
        return {
            "decoded": False,
            "reason": (
                "Binário addr2line não encontrado em .arduino-local/data/packages/ nem no PATH. "
                "Instale o core ESP32 via arduino-cli local."
            ),
            "raw_addresses": addresses,
            "elf_path": str(resolved_elf),
            "frames": [],
        }

    try:
        proc = subprocess.run(
            [str(addr2line), "-pfiaC", "-e", str(resolved_elf), *addresses],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return {
                "decoded": False,
                "reason": f"addr2line retornou código {proc.returncode}: {proc.stderr.strip()}",
                "raw_addresses": addresses,
                "elf_path": str(resolved_elf),
                "frames": [],
            }
        frames = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        return {
            "decoded": True,
            "tool": str(addr2line),
            "elf_path": str(resolved_elf),
            "raw_addresses": addresses,
            "frames": frames,
        }
    except Exception as exc:  # pragma: no cover
        return {
            "decoded": False,
            "reason": f"Falha ao executar addr2line: {exc}",
            "raw_addresses": addresses,
            "frames": [],
        }


class CrashAnalyzer:
    """Stateful real-time serial/build output analyzer for BenchMate."""

    def __init__(self, max_events: int = 100) -> None:
        self.max_events = max_events
        self.events: list[dict[str, Any]] = []
        self.i2c_devices: dict[str, dict[str, str]] = {}
        self.last_elf_path: Path | None = None
        self._last_guru_event: dict[str, Any] | None = None

    def reset(self) -> None:
        self.events.clear()
        self.i2c_devices.clear()
        self._last_guru_event = None

    def set_last_elf(self, elf_path: Path | None) -> None:
        self.last_elf_path = elf_path

    def _record_event(self, event: dict[str, Any]) -> dict[str, Any]:
        event.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        self.events.append(event)
        if len(self.events) > self.max_events:
            self.events = self.events[-self.max_events :]
        return event

    def analyze_line(self, line: str) -> dict[str, Any]:
        """Analyze a single line and return any detected crash event, I2C device, or ADC sample."""
        text = line.strip()
        result: dict[str, Any] = {
            "event": None,
            "i2c_device": None,
            "adc_sample": None,
        }
        if not text:
            return result

        # 1. I2C Scanner match
        i2c_match = RE_I2C_ADDR.search(text)
        if i2c_match:
            addr_norm = i2c_match.group(1).lower()
            addr_disp = f"0x{addr_norm[2:].upper()}"
            likely = KNOWN_I2C_DEVICES.get(addr_norm, "Dispositivo I2C genérico")
            dev = {"address": addr_disp, "likely_device": likely, "raw_line": text}
            self.i2c_devices[addr_disp] = dev
            result["i2c_device"] = dev

        # 2. ADC Live Sample match
        adc_match = RE_ADC_SAMPLE.search(text)
        if adc_match:
            raw_val = int(adc_match.group(1))
            mv_val = int(adc_match.group(2)) if adc_match.group(2) else None
            result["adc_sample"] = {
                "raw": raw_val,
                "mv": mv_val,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        # 3. Brownout Detector
        if RE_BROWNOUT.search(text):
            ev = self._record_event(
                {
                    "type": "brownout",
                    "severity": "critical",
                    "title": "Brownout Detector Disparado (Queda de Tensão)",
                    "raw_line": text,
                    "diagnosis": (
                        "A tensão de alimentação do ESP32 caiu abaixo do limiar seguro (~2.43V) "
                        "durante um pico de corrente (comum ao ligar o rádio Wi-Fi, acionar servo/relé ou usar cabo USB fino)."
                    ),
                    "actions": [
                        "Troque por um cabo USB curto e de boa qualidade (dados + potência).",
                        "Adicione um capacitor eletrolítico de 470µF (ou 100µF + 100nF) entre VIN/3V3 e GND.",
                        "Se houver motores, relés ou servos, use fonte externa 5V 2A com GND comum.",
                        "Evite desabilitar o brownout via código sem antes corrigir a alimentação.",
                    ],
                }
            )
            result["event"] = ev
            return result

        # 4. Guru Meditation Error
        guru_match = RE_GURU.search(text)
        if guru_match:
            core_id = guru_match.group(1)
            panic_reason = guru_match.group(2).strip()
            explanation = PANIC_EXPLANATIONS.get(
                panic_reason,
                f"Exceção de CPU '{panic_reason}' no Core {core_id}.",
            )
            ev = self._record_event(
                {
                    "type": "guru_meditation",
                    "severity": "critical",
                    "title": f"Guru Meditation Error — Core {core_id} ({panic_reason})",
                    "core": int(core_id),
                    "panic_reason": panic_reason,
                    "raw_line": text,
                    "diagnosis": explanation,
                    "backtrace": None,
                    "decoded_backtrace": None,
                    "actions": [
                        "Verifique ponteiros nulos, limites de arrays e strings antes de dereferenciar.",
                        "Confira o Backtrace capturado na linha seguinte (e o arquivo:linha decodificado se houver .elf).",
                        "Em tarefas FreeRTOS, confirme se o tamanho de stack da task é suficiente (>= 4096 bytes).",
                    ],
                }
            )
            self._last_guru_event = ev
            result["event"] = ev
            return result

        # 5. Backtrace line (attach to last Guru Meditation or create standalone)
        bt_match = RE_BACKTRACE.search(text)
        if bt_match:
            bt_payload = bt_match.group(1).strip()
            decoded = decode_backtrace(bt_payload, elf_path=self.last_elf_path)
            if self._last_guru_event is not None and self._last_guru_event.get("backtrace") is None:
                self._last_guru_event["backtrace"] = bt_payload
                self._last_guru_event["decoded_backtrace"] = decoded
                result["event"] = self._last_guru_event
            else:
                ev = self._record_event(
                    {
                        "type": "backtrace",
                        "severity": "high",
                        "title": "Backtrace Capturado",
                        "raw_line": text,
                        "diagnosis": "Pilha de chamadas capturada após exceção do microcontrolador.",
                        "backtrace": bt_payload,
                        "decoded_backtrace": decoded,
                        "actions": [
                            "Use os endereços decodificados para localizar a função e linha exatas no código.",
                        ],
                    }
                )
                result["event"] = ev
            return result

        # 6. Watchdog Timer Triggered
        if RE_WDT.search(text):
            ev = self._record_event(
                {
                    "type": "watchdog_timeout",
                    "severity": "critical",
                    "title": "Watchdog Timer Disparado (Bloqueio de CPU)",
                    "raw_line": text,
                    "diagnosis": (
                        "Uma tarefa prendeu a CPU por tempo excessivo sem ceder controle ao escalonador "
                        "FreeRTOS (ex: loop `while(...)` travado aguardando sensor ou falta de `delay(1)`/`yield()`)."
                    ),
                    "actions": [
                        "Adicione `delay(1)` ou `vTaskDelay(pdMS_TO_TICKS(10))` dentro de loops longos.",
                        "Adicione timeout explícito em leituras bloqueantes (I2C, pulso ultrassônico, Wi-Fi).",
                        "Evite operações pesadas ou `Serial.println()` dentro de rotinas de interrupção (ISR).",
                    ],
                }
            )
            result["event"] = ev
            return result

        # 7. Upload / Flash Connection Failure
        if RE_UPLOAD_CONNECT.search(text):
            ev = self._record_event(
                {
                    "type": "upload_failed",
                    "severity": "high",
                    "title": "Falha ao Conectar no Bootloader da Placa",
                    "raw_line": text,
                    "diagnosis": (
                        "O gravador (esptool) não conseguiu sincronizar com o bootloader da placa."
                    ),
                    "actions": [
                        "Segure o botão BOOT na placa enquanto aparece 'Connecting...' e solte ao iniciar a gravação.",
                        "Verifique se o cabo USB transmite dados (muitos cabos são apenas carga).",
                        "Remova ligações nos strapping pins (GPIO 0, GPIO 2, GPIO 12) durante o upload.",
                        "Tente reduzir a velocidade de upload para 115200 baud.",
                    ],
                }
            )
            result["event"] = ev
            return result

        # 8. Port Permission / Busy Error
        if RE_PERMISSION.search(text):
            ev = self._record_event(
                {
                    "type": "port_access_error",
                    "severity": "high",
                    "title": "Erro de Permissão ou Porta Serial Ocupada",
                    "raw_line": text,
                    "diagnosis": (
                        "A porta serial está bloqueada por outro programa (Arduino IDE, PlatformIO, outro terminal) "
                        "ou o usuário não tem permissão de acesso no sistema operacional."
                    ),
                    "actions": [
                        "Feche outros monitores seriais (Arduino IDE, PuTTY, VS Code Serial Monitor).",
                        "No Linux: adicione seu usuário ao grupo dialout (`sudo usermod -aG dialout $USER`) e reinicie a sessão.",
                        "No Windows: verifique o Gerenciador de Dispositivos (drivers CP2102 / CH340).",
                    ],
                }
            )
            result["event"] = ev
            return result

        return result

    def analyze_text_block(self, text: str) -> list[dict[str, Any]]:
        detected: list[dict[str, Any]] = []
        for line in text.splitlines():
            res = self.analyze_line(line)
            if res["event"] is not None and res["event"] not in detected:
                detected.append(res["event"])
        return detected

    def get_events(self) -> list[dict[str, Any]]:
        return list(self.events)

    def get_i2c_devices(self) -> list[dict[str, str]]:
        return list(self.i2c_devices.values())
