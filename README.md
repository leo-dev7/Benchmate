# BenchMate — Copiloto Local de Bancada para Projetos Embarcados

O **BenchMate** é uma aplicação web local + servidor **MCP (Model Context Protocol)** local projetada para acompanhar o ciclo completo de projetos embarcados (**ESP32 DevKit V1**, **Arduino Uno R3** e **Raspberry Pi Pico RP2040**):

- **Inventário da Bancada + Validador Elétrico**: CRUD em SQLite local, orçamento de corrente (típica/pico com +30% de margem e pico Wi-Fi ~450 mA do ESP32), detecção bloqueante de incompatibilidade lógica (5V em placa 3.3V) e cargas indutivas sem driver/flyback/fonte externa.
- **Pinout Guard (SVG Interativo)**: Diagrama SVG clicável com regras determinísticas (bloqueio de Flash GPIO 6–11, Input-Only 34/35/36/39 sem saída ou `INPUT_PULLUP`, alertas em Strapping Pins 0/2/12/15, conflito ADC2 + Wi-Fi, detecção de colisões com compartilhamento válido de barramento I2C) e exportação 1-clique de `pins.h` + tabela Markdown com lembrete de **GND comum**.
- **Monitor Serial Inteligente + Auto-Debugger + Builder Isolado**: WebSocket ao vivo (`/ws/serial`) com ring buffer de 500 linhas, **lock exclusivo de porta** (libera a serial antes de uploads e reabre automaticamente), detector em tempo real de `Brownout`, `Guru Meditation Error` (+ `Backtrace` com `addr2line`), `Watchdog` e scanner I2C, além de **Modo Simulador (`MOCK_ESP32`)** 100% offline.
- **4 Micro-Testes 1-Clique**: Serial Heartbeat + Blink, I2C Scanner, ADC Live Reader (com gráfico em tempo real) e Wi-Fi 2.4 GHz + Estabilidade de Alimentação — compatíveis com ESP32 Core v2.x e v3.x.
- **Copiloto IA (Gemini BYOK) + Servidor MCP Local (`FastMCP`)**: Injeção automática do estoque real, último erro de compilação e logs seriais, além de 10 ferramentas MCP prontas para agentes de código.

---

## Isolamento 100% Local (Zero Instalações Globais)

Nenhuma biblioteca Python, pacote Node, core Arduino ou ferramenta auxiliar é instalado globalmente no sistema operacional:

| Recurso | Localização Isolada no Projeto |
| --- | --- |
| Python + dependências | `backend/.venv/` |
| Frontend React/Vite/Tailwind | `frontend/node_modules/` |
| Binário `arduino-cli` (opcional) | `tools/arduino-cli/` |
| Cores, bibliotecas C++ e builds Arduino | `.arduino-local/` (via `--config-file .arduino-local/arduino-cli.yaml`) |
| Banco de dados SQLite | `backend/benchmate.db` |
| Chave Gemini (BYOK) | `.env` (ignorado no Git) |

---

## 1. Clone, Setup e Execução

Pré-requisitos no sistema: **Python 3.10+** e **Node.js 18+**.

```bash
git clone https://github.com/leo-dev7/Benchmate.git
cd Benchmate

# 1) Cria backend/.venv, instala pip/npm localmente e gera .arduino-local/arduino-cli.yaml
python setup_local.py

# 2) Inicia Backend (http://127.0.0.1:8000) + Frontend (http://127.0.0.1:5173)
python start.py
```

Para ativar o **Copiloto IA (Gemini BYOK)**, edite o arquivo `.env` criado na raiz do projeto:

```env
GEMINI_API_KEY=sua_chave_gemini_aqui
GEMINI_MODEL=gemini-2.5-flash
```

> Sem `GEMINI_API_KEY`, o BenchMate continua funcionando normalmente (incluindo o Copiloto em modo de montagem de prompt estruturado offline).

---

## 2. Instalar `arduino-cli` e Core ESP32 de Forma 100% Isolada

Para compilar e gravar firmwares em placas físicas sem poluir `~/.arduino15` ou `%LOCALAPPDATA%\Arduino15`:

### A) Baixar o binário `arduino-cli` em `./tools/arduino-cli/`

- **Windows (PowerShell):**
  1. Baixe o `.zip` do `arduino-cli` para Windows 64-bit em: https://github.com/arduino/arduino-cli/releases
  2. Extraia `arduino-cli.exe` dentro de `tools\arduino-cli\arduino-cli.exe`.
- **Linux / macOS:**
  1. Baixe o tarball em https://github.com/arduino/arduino-cli/releases e extraia o binário em `./tools/arduino-cli/arduino-cli` (`chmod +x ./tools/arduino-cli/arduino-cli`).

### B) Instalar cores dentro de `./.arduino-local/`

Passe **sempre** `--config-file` apontando para `.arduino-local/arduino-cli.yaml`:

**Windows (PowerShell):**
```powershell
$CFG = (Resolve-Path ".\.arduino-local\arduino-cli.yaml").Path
.\tools\arduino-cli\arduino-cli.exe --config-file $CFG core update-index
.\tools\arduino-cli\arduino-cli.exe --config-file $CFG core install esp32:esp32
.\tools\arduino-cli\arduino-cli.exe --config-file $CFG core install arduino:avr
.\tools\arduino-cli\arduino-cli.exe --config-file $CFG core install rp2040:rp2040
```

**Linux / macOS:**
```bash
CFG="$(pwd)/.arduino-local/arduino-cli.yaml"
./tools/arduino-cli/arduino-cli --config-file "$CFG" core update-index
./tools/arduino-cli/arduino-cli --config-file "$CFG" core install esp32:esp32
./tools/arduino-cli/arduino-cli --config-file "$CFG" core install arduino:avr
./tools/arduino-cli/arduino-cli --config-file "$CFG" core install rp2040:rp2040
```

> O `builder_service` prioriza automaticamente `./tools/arduino-cli/arduino-cli(.exe)` e envia `--config-file <PROJETO>/.arduino-local/arduino-cli.yaml` em todas as chamadas.

---

## 3. Configuração do Servidor MCP Local (`.agents/mcp_config.json`)

Aponte **sempre** o campo `command` diretamente para o Python interno de `backend/.venv` (nunca para o `python` global):

### Windows
```json
{
  "mcpServers": {
    "benchmate": {
      "command": "C:/caminho/absoluto/para/Benchmate/backend/.venv/Scripts/python.exe",
      "args": [
        "C:/caminho/absoluto/para/Benchmate/backend/mcp_server.py"
      ],
      "env": {
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

### Linux / macOS
```json
{
  "mcpServers": {
    "benchmate": {
      "command": "/caminho/absoluto/para/Benchmate/backend/.venv/bin/python",
      "args": [
        "/caminho/absoluto/para/Benchmate/backend/mcp_server.py"
      ],
      "env": {
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

### Ferramentas MCP Expostas
- `list_inventory(category)`
- `validate_project_power_and_voltage(board_id, item_ids, wifi_enabled=True)`
- `validate_pinout(board_id, assignments, wifi_enabled=True)`
- `export_pins_header(board_id, assignments, wifi_enabled=True)`
- `list_serial_ports()`
- `get_serial_tail(lines=60)`
- `get_detected_crashes()`
- `compile_sketch(fqbn, code)`
- `upload_sketch(fqbn, port, code)`
- `run_micro_test(test_name, fqbn, port, adc_pin=34)`

---

## 4. Testes Automatizados (100% via `.venv` e `node_modules` locais)

```powershell
# Backend (pytest dentro do backend/.venv)
backend\.venv\Scripts\pytest.exe backend\tests -v

# Frontend (TypeScript + Vite build local)
npm run build --prefix frontend
```

Sem nenhuma placa conectada, abra a aba **Serial & Debugger**, selecione **`MOCK_ESP32`** e teste os botões de **Micro-Testes** e **Injeção de Falhas** (Brownout, Guru Meditation, Watchdog, I2C Scan, Onda ADC).
