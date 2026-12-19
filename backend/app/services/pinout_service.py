from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from app.config import BOARDS_DIR

OUTPUT_MODES = {"digital_out", "pwm", "i2c_sda", "i2c_scl", "spi", "uart"}
I2C_MODES = {"i2c_sda", "i2c_scl"}

STRAPPING_HINTS: dict[int, str] = {
    0: "GPIO 0 (strapping/BOOT): se estiver em LOW no reset, o ESP32 entra em modo bootloader e não executa o firmware.",
    2: "GPIO 2 (strapping/LED onboard): deve permanecer LOW ou flutuando durante a gravação (flash), senão o upload falha.",
    12: "GPIO 12 (strapping MTDI): se estiver em HIGH no boot, configura a tensão da Flash para 1.8V e o ESP32 falha ao iniciar.",
    15: "GPIO 15 (strapping MTDO): emite PWM breve no boot e silencia logs da ROM se puxado para LOW.",
}


@lru_cache(maxsize=16)
def _load_board_file(board_id: str) -> dict[str, Any]:
    path = BOARDS_DIR / f"{board_id}.json"
    if not path.exists():
        raise ValueError(f"Placa desconhecida: '{board_id}'")
    return json.loads(path.read_text(encoding="utf-8"))


def list_boards() -> list[dict[str, Any]]:
    boards: list[dict[str, Any]] = []
    if not BOARDS_DIR.exists():
        return boards
    for file_path in sorted(BOARDS_DIR.glob("*.json")):
        data = json.loads(file_path.read_text(encoding="utf-8"))
        boards.append(data)
    return boards


def get_board(board_id: str) -> dict[str, Any]:
    return _load_board_file(board_id)


def _sanitize_macro(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", text.strip().upper()).strip("_")
    if not cleaned:
        return "SIGNAL"
    if cleaned[0].isdigit():
        cleaned = f"P_{cleaned}"
    return cleaned


def validate_pinout(
    board_id: str,
    assignments: list[dict[str, Any]],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    board = get_board(board_id)
    pins_by_gpio: dict[int, dict[str, Any]] = {
        int(pin["gpio"]): pin for pin in board.get("pins", []) if pin.get("gpio") is not None
    }
    flash_reserved = set(board.get("flash_reserved_gpios", []))
    input_only = set(board.get("input_only_gpios", []))
    strapping = set(board.get("strapping_gpios", []))
    adc1 = set(board.get("adc1_gpios", []))
    adc2 = set(board.get("adc2_gpios", []))
    board_logic_v = board.get("logic_voltage", "3.3V")
    has_wifi = bool(board.get("has_wifi", False))
    default_uart = board.get("default_uart", {})
    uart0_gpios = {v for v in default_uart.values() if v is not None}

    issues: list[dict[str, Any]] = []
    by_gpio: dict[int, list[dict[str, Any]]] = {}

    for item in assignments:
        gpio = int(item["gpio"])
        component = str(item.get("component_name", "Componente")).strip() or "Componente"
        signal = str(item.get("signal_name", "SIG")).strip() or "SIG"
        mode = str(item.get("mode", "digital_out")).strip().lower()
        voltage = str(item.get("voltage", board_logic_v)).strip()

        by_gpio.setdefault(gpio, []).append(item)

        # 1. Flash reserved pins (blocking)
        if gpio in flash_reserved:
            issues.append(
                {
                    "severity": "error",
                    "code": "FLASH_RESERVED_PIN",
                    "gpio": gpio,
                    "component": component,
                    "message": (
                        f"GPIO {gpio} ({component}/{signal}) é reservado para a Flash SPI interna "
                        f"em {board['name']}. Usar este pino causa travamento/bootloop imediato."
                    ),
                }
            )
            continue

        pin_meta = pins_by_gpio.get(gpio)

        # 2. Strapping pins warning (even for GPIO 0 on ESP32 30-pin)
        if gpio in strapping:
            hint = STRAPPING_HINTS.get(
                gpio,
                f"GPIO {gpio} é um strapping pin de boot. Verifique o estado lógico na energização.",
            )
            issues.append(
                {
                    "severity": "warning",
                    "code": "STRAPPING_PIN",
                    "gpio": gpio,
                    "component": component,
                    "message": f"{hint} (Atribuído a {component}/{signal}).",
                }
            )

        # 3. Unknown pin check
        if pin_meta is None:
            if gpio not in strapping:
                issues.append(
                    {
                        "severity": "error",
                        "code": "INVALID_GPIO",
                        "gpio": gpio,
                        "component": component,
                        "message": f"GPIO {gpio} não está exposto no conector da placa {board['name']}.",
                    }
                )
            else:
                issues.append(
                    {
                        "severity": "warning",
                        "code": "PIN_NOT_ON_HEADER",
                        "gpio": gpio,
                        "component": component,
                        "message": (
                            f"GPIO {gpio} não está disponível nos headers laterais da versão 30 pinos "
                            f"de {board['name']} (conectado apenas ao botão BOOT interno)."
                        ),
                    }
                )
            continue

        capabilities = set(pin_meta.get("capabilities", []))
        is_input_only_pin = gpio in input_only or bool(pin_meta.get("is_input_only", False))

        # 4. Input-only pin rules (GPIO 34, 35, 36, 39 on ESP32)
        if is_input_only_pin:
            if mode in OUTPUT_MODES:
                issues.append(
                    {
                        "severity": "error",
                        "code": "INPUT_ONLY_OUTPUT_BLOCKED",
                        "gpio": gpio,
                        "component": component,
                        "message": (
                            f"GPIO {gpio} ({component}/{signal}) é SOMENTE ENTRADA em {board['name']}. "
                            f"Não pode ser usado no modo '{mode}'."
                        ),
                    }
                )
            elif mode == "input_pullup":
                issues.append(
                    {
                        "severity": "error",
                        "code": "INPUT_ONLY_NO_PULLUP",
                        "gpio": gpio,
                        "component": component,
                        "message": (
                            f"GPIO {gpio} ({component}/{signal}) não possui resistores internos de "
                            f"pull-up/pull-down. INPUT_PULLUP não funciona neste pino; use resistor externo de 10kΩ ou outro GPIO."
                        ),
                    }
                )

        # 5. ADC2 + Wi-Fi conflict & ADC capability check
        if mode == "adc":
            if gpio in adc2 and has_wifi and wifi_enabled:
                issues.append(
                    {
                        "severity": "error",
                        "code": "ADC2_WIFI_CONFLICT",
                        "gpio": gpio,
                        "component": component,
                        "message": (
                            f"Conflito ADC2 + Wi-Fi no GPIO {gpio} ({component}/{signal}): "
                            f"o ADC2 do ESP32 não pode ser lido enquanto o Wi-Fi estiver ativo. "
                            f"Mova para um pino ADC1 ({sorted(adc1)})."
                        ),
                    }
                )
            elif gpio not in adc1 and gpio not in adc2:
                issues.append(
                    {
                        "severity": "error",
                        "code": "NO_ADC_CAPABILITY",
                        "gpio": gpio,
                        "component": component,
                        "message": (
                            f"GPIO {gpio} ({component}/{signal}) não possui conversor ADC nesta placa. "
                            f"Use um dos pinos ADC disponíveis: {sorted(adc1)}."
                        ),
                    }
                )

        # 6. PWM / Touch capability checks
        if mode == "pwm" and "pwm" not in capabilities and not is_input_only_pin:
            issues.append(
                {
                    "severity": "error",
                    "code": "NO_PWM_CAPABILITY",
                    "gpio": gpio,
                    "component": component,
                    "message": f"GPIO {gpio} ({component}/{signal}) não suporta PWM de hardware em {board['name']}.",
                }
            )
        if mode == "touch" and "touch" not in capabilities:
            issues.append(
                {
                    "severity": "error",
                    "code": "NO_TOUCH_CAPABILITY",
                    "gpio": gpio,
                    "component": component,
                    "message": f"GPIO {gpio} ({component}/{signal}) não possui sensor capacitivo touch nesta placa.",
                }
            )

        # 7. UART0 USB-Serial sharing warning
        if gpio in uart0_gpios and board_id in {"esp32_devkit_v1_30p", "arduino_uno"}:
            issues.append(
                {
                    "severity": "warning",
                    "code": "UART0_USB_SHARED",
                    "gpio": gpio,
                    "component": component,
                    "message": (
                        f"GPIO {gpio} ({component}/{signal}) compartilha a UART0 com o conversor USB-Serial. "
                        f"Cargas neste pino podem corromper logs seriais ou impedir o upload."
                    ),
                }
            )

        # 8. Logic voltage check per pin
        if board_logic_v == "3.3V" and voltage == "5V":
            issues.append(
                {
                    "severity": "error",
                    "code": "LOGIC_VOLTAGE_MISMATCH",
                    "gpio": gpio,
                    "component": component,
                    "message": (
                        f"Sinal lógico de 5V em GPIO {gpio} ({component}/{signal}) de placa 3.3V! "
                        f"Risco de queimar o pino. Use conversor de nível lógico ou divisor resistivo."
                    ),
                }
            )
        elif board_logic_v == "5V" and voltage == "3.3V":
            issues.append(
                {
                    "severity": "warning",
                    "code": "LOGIC_VOLTAGE_CAUTION",
                    "gpio": gpio,
                    "component": component,
                    "message": (
                        f"Sinal 3.3V em GPIO {gpio} ({component}/{signal}) de placa 5V ({board['name']}). "
                        f"Confirme se o componente tolera 5V ou use conversor de nível."
                    ),
                }
            )

    # 9. Pin collision detection (allowing shared I2C bus with distinct addresses)
    for gpio, group in by_gpio.items():
        if len(group) <= 1:
            continue
        modes = {str(a.get("mode", "")).strip().lower() for a in group}
        comp_names = ", ".join(
            f"{a.get('component_name', '?')}.{a.get('signal_name', '?')}" for a in group
        )
        if len(modes) == 1 and next(iter(modes)) in I2C_MODES:
            # Valid I2C bus sharing if addresses are distinct
            seen_addrs: dict[str, str] = {}
            for a in group:
                addr = (a.get("i2c_address") or "").strip().lower()
                if addr:
                    if addr in seen_addrs:
                        issues.append(
                            {
                                "severity": "error",
                                "code": "I2C_ADDRESS_COLLISION",
                                "gpio": gpio,
                                "component": str(a.get("component_name", "")),
                                "message": (
                                    f"Colisão de endereço I2C ({addr.upper()}) no GPIO {gpio} entre "
                                    f"{seen_addrs[addr]} e {a.get('component_name', '?')}."
                                ),
                            }
                        )
                    else:
                        seen_addrs[addr] = str(a.get("component_name", "?"))
            issues.append(
                {
                    "severity": "info",
                    "code": "I2C_BUS_SHARED",
                    "gpio": gpio,
                    "component": comp_names,
                    "message": (
                        f"Barramento I2C ({next(iter(modes)).upper()}) compartilhado validamente no GPIO {gpio}: "
                        f"{comp_names}."
                    ),
                }
            )
        else:
            issues.append(
                {
                    "severity": "error",
                    "code": "PIN_COLLISION",
                    "gpio": gpio,
                    "component": comp_names,
                    "message": (
                        f"Colisão de pino no GPIO {gpio}: atribuído simultaneamente a {comp_names} "
                        f"(modos: {', '.join(sorted(modes))})."
                    ),
                }
            )

    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    infos = [i for i in issues if i["severity"] == "info"]

    return {
        "board_id": board_id,
        "board_name": board["name"],
        "wifi_enabled": wifi_enabled,
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "info_count": len(infos),
        "issues": issues,
    }


def export_pins_header(
    board_id: str,
    assignments: list[dict[str, Any]],
    wifi_enabled: bool = True,
) -> dict[str, Any]:
    board = get_board(board_id)
    validation = validate_pinout(board_id, assignments, wifi_enabled=wifi_enabled)

    lines: list[str] = [
        "// ============================================================================",
        f"// pins.h - Gerado automaticamente pelo BenchMate",
        f"// Placa: {board['name']} ({board['mcu']}) | Lógica: {board['logic_voltage']}",
        f"// FQBN:  {board['fqbn']} | Wi-Fi ativo: {'SIM' if wifi_enabled else 'NAO'}",
        "// ============================================================================",
        "#pragma once",
        "",
    ]

    if not validation["valid"]:
        lines.append("// [ATENCAO] FORAM DETECTADOS ERROS BLOQUEANTES DE PINAGEM:")
        for issue in validation["issues"]:
            if issue["severity"] == "error":
                lines.append(f"//   ERRO [{issue['code']}]: {issue['message']}")
        lines.append(
            '#error "BenchMate Pinout Guard: corrija os conflitos de pinos acima antes de compilar!"'
        )
        lines.append("")

    warnings = [i for i in validation["issues"] if i["severity"] == "warning"]
    if warnings:
        lines.append("// Avisos de segurança da bancada:")
        for w in warnings:
            lines.append(f"//   AVISO [{w['code']}]: {w['message']}")
        lines.append("")

    lines.append("// Definições de pinos")
    used_macros: dict[str, int] = {}
    for a in assignments:
        comp = _sanitize_macro(str(a.get("component_name", "DEV")))
        sig = _sanitize_macro(str(a.get("signal_name", "PIN")))
        macro = f"PIN_{comp}_{sig}"
        if macro in used_macros:
            used_macros[macro] += 1
            macro = f"{macro}_{used_macros[macro]}"
        else:
            used_macros[macro] = 1

        gpio = int(a["gpio"])
        mode = a.get("mode", "digital_out")
        addr_suffix = f" | I2C {a['i2c_address']}" if a.get("i2c_address") else ""
        note_suffix = f" | {a['notes']}" if a.get("notes") else ""
        lines.append(f"#define {macro:<32} {gpio}  // {mode}{addr_suffix}{note_suffix}")

    lines.append("")
    lines.append("// Lembrete obrigatório: interligue o GND comum entre a placa, módulos e fontes externas.")
    lines.append("")

    markdown = export_wiring_markdown(board_id, assignments)
    return {
        "board_id": board_id,
        "valid": validation["valid"],
        "header_code": "\n".join(lines),
        "wiring_markdown": markdown,
        "validation": validation,
    }


def export_wiring_markdown(board_id: str, assignments: list[dict[str, Any]]) -> str:
    board = get_board(board_id)
    pins_by_gpio = {
        int(pin["gpio"]): pin for pin in board.get("pins", []) if pin.get("gpio") is not None
    }
    rows = [
        f"### Tabela de Ligações — {board['name']}",
        "",
        "| Pino da Placa | Pino do Componente | Modo | Tensão | Observação |",
        "| --- | --- | --- | --- | --- |",
    ]
    for a in assignments:
        gpio = int(a["gpio"])
        pin_label = pins_by_gpio.get(gpio, {}).get("label", f"GPIO{gpio}")
        comp_sig = f"{a.get('component_name', 'Componente')} ({a.get('signal_name', 'SIG')})"
        mode = a.get("mode", "digital_out")
        voltage = a.get("voltage", board["logic_voltage"])
        obs_parts: list[str] = []
        if a.get("i2c_address"):
            obs_parts.append(f"End. I2C {a['i2c_address']}")
        if a.get("notes"):
            obs_parts.append(str(a["notes"]))
        if gpio in board.get("strapping_gpios", []):
            obs_parts.append("Strapping pin — conferir boot")
        obs = "; ".join(obs_parts) if obs_parts else "OK"
        rows.append(f"| `{pin_label}` | {comp_sig} | `{mode}` | {voltage} | {obs} |")

    rows.append(
        "| `GND` | Todos os módulos e fontes externas | `ground` | 0V | **GND comum obrigatório** |"
    )
    rows.append("")
    rows.append(
        "> **Regra de bancada:** Sempre una o **GND comum** entre placa, sensores, drivers e fontes externas antes de energizar."
    )
    return "\n".join(rows)
