from __future__ import annotations

import json
import os
from typing import Any

from dotenv import dotenv_values
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT, settings
from app.services import inventory_service, pinout_service
from app.services.builder_service import builder_service
from app.services.serial_manager import serial_manager

SYSTEM_INSTRUCTION = """Você é o BenchMate, um Engenheiro Sênior de Sistemas Embarcados operando localmente na bancada do usuário.
Regras obrigatórias de resposta:
1. Priorize segurança elétrica: sempre confira tensão lógica (3.3V vs 5V), GND comum, corrente de pico (ESP32 Wi-Fi ~450 mA), cargas indutivas (driver/MOSFET + diodo flyback + fonte externa) e pinos críticos do ESP32 (Flash 6-11, input-only 34/35/36/39, strapping 0/2/12/15, ADC2+Wi-Fi).
2. Baseie-se estritamente no estoque real e nos logs reais fornecidos no contexto. Nunca invente peças que o usuário não tem sem marcar claramente como "Falta Comprar".
3. Responda em português do Brasil, de forma objetiva, técnica e estruturada em Markdown.
4. Ao gerar código C++ para ESP32, considere a versão do Core ESP32 detectada (v2.x vs v3.x) e inclua diretivas de compatibilidade quando necessário.
"""


def _resolve_api_key() -> str:
    env_file = PROJECT_ROOT / ".env"
    file_vals = dotenv_values(env_file) if env_file.exists() else {}
    return (
        os.getenv("GEMINI_API_KEY")
        or str(file_vals.get("GEMINI_API_KEY") or "")
        or settings.gemini_api_key
        or ""
    ).strip()


def _resolve_model() -> str:
    env_file = PROJECT_ROOT / ".env"
    file_vals = dotenv_values(env_file) if env_file.exists() else {}
    return (
        os.getenv("GEMINI_MODEL")
        or str(file_vals.get("GEMINI_MODEL") or "")
        or settings.gemini_model
        or "gemini-2.5-flash"
    ).strip()


def build_workbench_context(
    db: Session,
    mode: str,
    board_id: str,
    user_prompt: str,
    selected_item_ids: list[int] | None = None,
    candidate_part: str | None = None,
) -> dict[str, Any]:
    board = pinout_service.get_board(board_id)
    inventory = inventory_service.list_items(db)
    env = builder_service.get_environment_status()
    serial_tail = serial_manager.get_tail(60)
    crashes = serial_manager.analyzer.get_events()
    last_compile = builder_service.last_compile_result

    context: dict[str, Any] = {
        "mode": mode,
        "board": {
            "id": board["id"],
            "name": board["name"],
            "mcu": board["mcu"],
            "fqbn": board["fqbn"],
            "logic_voltage": board["logic_voltage"],
            "has_wifi": board["has_wifi"],
            "notes": board["notes"],
        },
        "environment": {
            "arduino_cli_available": env["arduino_cli_available"],
            "esp32_core_version": env["esp32_core_version"],
            "esp32_core_major": env["esp32_core_major"],
        },
    }

    if mode == "new_project":
        context["inventory_in_stock"] = [i for i in inventory if i["quantity"] > 0]
        if selected_item_ids:
            context["power_validation"] = inventory_service.validate_project_power_and_voltage(
                db, board_id=board_id, item_ids=selected_item_ids, wifi_enabled=board["has_wifi"]
            )
        structured_prompt = (
            f"MODO: NOVO PROJETO NA BANCADA\n"
            f"Pedido do usuário: {user_prompt}\n\n"
            f"Entregue obrigatoriamente:\n"
            f"1. **Plano Viável & BOM**: separe claramente o que JÁ ESTÁ NO ESTOQUE vs o que FALTA COMPRAR.\n"
            f"2. **Validação Elétrica**: tensões (3.3V/5V), corrente típica/pico, fonte recomendada (+30% margem) e GND comum.\n"
            f"3. **Tabela de Pinagem Segura**: respeitando regras determinísticas da placa.\n"
            f"4. **Código C++ Pronto**: compilável no core atual.\n"
            f"5. **Roteiro de Validação em 3 Passos** (começando por micro-testes isolados).\n\n"
            f"Contexto real da bancada (JSON):\n```json\n{json.dumps(context, ensure_ascii=False, indent=2)}\n```"
        )
    elif mode == "debug_error":
        context["last_compile_result"] = (
            {
                "success": last_compile.get("success"),
                "fqbn": last_compile.get("fqbn"),
                "stderr": (last_compile.get("stderr") or "")[-3000:],
            }
            if last_compile
            else None
        )
        context["serial_tail_last_60"] = [ln["text"] for ln in serial_tail]
        context["detected_crashes"] = crashes[-10:]
        context["i2c_devices_found"] = serial_manager.analyzer.get_i2c_devices()
        structured_prompt = (
            f"MODO: DEBUGAR ERRO ATUAL DA BANCADA\n"
            f"Descrição do usuário: {user_prompt or 'Analise o erro atual do compilador ou monitor serial.'}\n\n"
            f"Entregue:\n"
            f"1. **Causa Raiz Provável** (hardware/alimentação vs firmware/core).\n"
            f"2. **Correção Imediata** (passos de bancada e/ou patch de código).\n"
            f"3. **Micro-Teste de Confirmação** para validar que o problema foi eliminado.\n\n"
            f"Contexto real da bancada (JSON):\n```json\n{json.dumps(context, ensure_ascii=False, indent=2)}\n```"
        )
    else:  # replace_part / choose_part
        context["inventory"] = inventory
        context["candidate_part"] = candidate_part or user_prompt
        structured_prompt = (
            f"MODO: ESCOLHER / SUBSTITUIR COMPONENTE\n"
            f"Peça/Objetivo: {candidate_part or user_prompt}\n"
            f"Detalhes adicionais: {user_prompt}\n\n"
            f"Entregue:\n"
            f"1. **Compatibilidade Elétrica** com {board['name']} ({board['logic_voltage']}).\n"
            f"2. **Peças de Apoio Obrigatórias** (conversor de nível, divisor resistivo, MOSFET/driver, diodo flyback, capacitor, fonte externa).\n"
            f"3. **Alternativas Disponíveis no Estoque Atual** (ou melhor substituto para comprar).\n\n"
            f"Contexto real da bancada (JSON):\n```json\n{json.dumps(context, ensure_ascii=False, indent=2)}\n```"
        )

    return {"context": context, "prompt": structured_prompt}


def get_copilot_status() -> dict[str, Any]:
    key = _resolve_api_key()
    return {
        "configured": bool(key),
        "model": _resolve_model(),
        "provider": "Google Gemini (BYOK via .env)",
    }


async def run_copilot(
    db: Session,
    mode: str,
    board_id: str,
    user_prompt: str,
    selected_item_ids: list[int] | None = None,
    candidate_part: str | None = None,
) -> dict[str, Any]:
    bundle = build_workbench_context(
        db=db,
        mode=mode,
        board_id=board_id,
        user_prompt=user_prompt,
        selected_item_ids=selected_item_ids,
        candidate_part=candidate_part,
    )
    api_key = _resolve_api_key()
    model_name = _resolve_model()

    if not api_key:
        # Graceful offline mode: still returns the enriched prompt + deterministic summary
        crashes = serial_manager.analyzer.get_events()
        fallback_lines = [
            "### Modo Offline (Chave `GEMINI_API_KEY` não configurada no `.env`)",
            "",
            "O BenchMate montou automaticamente todo o contexto real da sua bancada, mas nenhuma chave BYOK foi definida em `.env`.",
            "Para ativar respostas da IA Gemini:",
            "1. Edite o arquivo `.env` na raiz do projeto e preencha `GEMINI_API_KEY=sua_chave_aqui`.",
            "2. Clique em **Executar Copiloto** novamente.",
            "",
            f"**Placa ativa:** `{bundle['context']['board']['name']}` (`{bundle['context']['board']['logic_voltage']}`)",
            f"**Modo selecionado:** `{mode}`",
        ]
        if crashes:
            fallback_lines.append(f"**Falhas detectadas no Monitor Serial:** {len(crashes)} evento(s)")
            for c in crashes[-3:]:
                fallback_lines.append(f"- **{c['title']}**: {c['diagnosis']}")
        fallback_lines.append("")
        fallback_lines.append(
            "Você também pode copiar o prompt estruturado abaixo ou usar o **Servidor MCP Local** (`backend/mcp_server.py`) diretamente no seu agente de código."
        )
        return {
            "configured": False,
            "model": model_name,
            "mode": mode,
            "response": "\n".join(fallback_lines),
            "injected_context": bundle["context"],
            "assembled_prompt": bundle["prompt"],
        }

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=bundle["prompt"],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.3,
            ),
        )
        text = getattr(response, "text", None) or "Sem resposta retornada pelo modelo."
        return {
            "configured": True,
            "model": model_name,
            "mode": mode,
            "response": text,
            "injected_context": bundle["context"],
        }
    except Exception as exc:
        return {
            "configured": True,
            "model": model_name,
            "mode": mode,
            "error": str(exc),
            "response": f"Erro ao consultar a API Gemini: `{exc}`\n\nVerifique sua `GEMINI_API_KEY` e conexão com a internet.",
            "injected_context": bundle["context"],
        }
