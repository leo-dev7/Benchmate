import React, { useEffect, useState } from "react";
import {
  Cpu,
  Package,
  Terminal,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
  HardDrive,
  RefreshCw,
} from "lucide-react";
import { api, BuilderEnvStatus, SerialStatus } from "../services/api";

type PageKey = "dashboard" | "inventory" | "pinout" | "serial" | "copilot";

interface WorkbenchDashboardProps {
  onNavigate: (page: PageKey) => void;
}

export const WorkbenchDashboard: React.FC<WorkbenchDashboardProps> = ({ onNavigate }) => {
  const [env, setEnv] = useState<BuilderEnvStatus | null>(null);
  const [serial, setSerial] = useState<SerialStatus | null>(null);
  const [inventoryCount, setInventoryCount] = useState<number>(0);
  const [boardCount, setBoardCount] = useState<number>(0);
  const [copilotConfigured, setCopilotConfigured] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [envRes, serRes, invRes, brdRes, copRes] = await Promise.all([
        api.getBuilderEnv(),
        api.getSerialStatus(),
        api.listInventory(),
        api.listBoards(),
        api.getCopilotStatus(),
      ]);
      setEnv(envRes);
      setSerial(serRes);
      setInventoryCount(invRes.items.length);
      setBoardCount(brdRes.boards.length);
      setCopilotConfigured(copRes.configured);
    } catch {
      // keep resilient UI
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Bancada Local — BenchMate
          </h1>
          <p className="text-sm text-slate-400">
            Ambiente 100% isolado no projeto para validação elétrica, pinagem determinística,
            monitor serial e build embarcado.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="flex items-center gap-2 px-3 py-2 rounded-lg bg-bench-card border border-bench-border hover:border-cyan-500/50 text-xs text-slate-200"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Atualizar Status
        </button>
      </div>

      {/* Graceful environment banner when arduino-cli is missing */}
      {env && !env.arduino_cli_available && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-amber-950/30 border border-amber-500/40 text-amber-200 text-xs">
          <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold text-amber-300">
              Modo Offline Ativo — binário `arduino-cli` não detectado localmente
            </div>
            <p className="text-amber-100/80">
              Inventário elétrico, Pinout Guard, Auto-Debugger e Simulador{" "}
              <code className="font-mono bg-black/30 px-1 rounded">MOCK_ESP32</code> funcionam
              normalmente. Para compilar e gravar em hardware real, baixe o binário em{" "}
              <code className="font-mono bg-black/30 px-1 rounded">./tools/arduino-cli/</code>{" "}
              conforme o README.md.
            </p>
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-bench-card border border-bench-border rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Estoque na Bancada</span>
            <Package className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-white">{inventoryCount}</div>
          <div className="text-[11px] text-slate-400 mt-1">
            Componentes cadastrados em SQLite local
          </div>
        </div>

        <div className="bg-bench-card border border-bench-border rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Placas Suportadas</span>
            <Cpu className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-white">{boardCount}</div>
          <div className="text-[11px] text-slate-400 mt-1">
            ESP32 DevKit V1, Arduino Uno R3, RP2040 Pico
          </div>
        </div>

        <div className="bg-bench-card border border-bench-border rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Monitor Serial</span>
            <Terminal className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-lg font-bold font-mono text-white">
            {serial?.connected ? serial.port : "Desconectado"}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">
            {serial?.crash_count || 0} falha(s) detectada(s) no buffer
          </div>
        </div>

        <div className="bg-bench-card border border-bench-border rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Copiloto Gemini (BYOK)</span>
            <Sparkles className="w-4 h-4 text-violet-400" />
          </div>
          <div className="text-lg font-bold font-mono text-white">
            {copilotConfigured ? "Conectado (.env)" : "Modo Prompt Local"}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">
            {copilotConfigured ? "Chave BYOK carregada" : "Configure GEMINI_API_KEY no .env"}
          </div>
        </div>
      </div>

      {/* Quick Launch Modules */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <button
          type="button"
          onClick={() => onNavigate("inventory")}
          className="text-left p-5 rounded-xl bg-bench-card border border-bench-border hover:border-cyan-500/50 transition group"
        >
          <div className="flex items-center gap-2 text-cyan-300 font-semibold mb-1.5">
            <Package className="w-5 h-5" />
            1. Inventário & Validador Elétrico
          </div>
          <p className="text-xs text-slate-400">
            Gerencie peças reais da bancada, calcule corrente típica/pico (+30% de margem) e
            bloqueie erros de 5V em placas 3.3V ou cargas indutivas sem flyback/driver.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("pinout")}
          className="text-left p-5 rounded-xl bg-bench-card border border-bench-border hover:border-emerald-500/50 transition group"
        >
          <div className="flex items-center gap-2 text-emerald-300 font-semibold mb-1.5">
            <ShieldCheck className="w-5 h-5" />
            2. Pinout Guard (SVG Interativo)
          </div>
          <p className="text-xs text-slate-400">
            Planeje pinos clicando na placa SVG com bloqueio determinístico de Flash 6–11,
            Input-Only 34–39, Strapping e ADC2+Wi-Fi, com exportação 1-clique de{" "}
            <code className="font-mono">pins.h</code>.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("serial")}
          className="text-left p-5 rounded-xl bg-bench-card border border-bench-border hover:border-amber-500/50 transition group"
        >
          <div className="flex items-center gap-2 text-amber-300 font-semibold mb-1.5">
            <Terminal className="w-5 h-5" />
            3. Serial Ao Vivo, Micro-Testes & Auto-Debugger
          </div>
          <p className="text-xs text-slate-400">
            Monitor WebSocket com lock exclusivo para upload, 4 Micro-Testes 1-clique, detector
            automático de Brownout/Guru Meditation/WDT e simulador{" "}
            <code className="font-mono">MOCK_ESP32</code>.
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("copilot")}
          className="text-left p-5 rounded-xl bg-bench-card border border-bench-border hover:border-violet-500/50 transition group"
        >
          <div className="flex items-center gap-2 text-violet-300 font-semibold mb-1.5">
            <Sparkles className="w-5 h-5" />
            4. Copiloto IA + Contexto Real da Bancada
          </div>
          <p className="text-xs text-slate-400">
            Crie planos com o seu estoque real, debugue o último erro de compilação/serial ou
            valide substitutos de peças com injeção automática de contexto.
          </p>
        </button>
      </div>

      {/* Isolated Environment Details */}
      {env && (
        <div className="bg-bench-card border border-bench-border rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2 mb-3">
            <HardDrive className="w-4 h-4 text-cyan-400" />
            Isolamento do Ambiente Local (Zero Instalações Globais)
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs font-mono">
            <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border">
              <div className="text-slate-400 mb-1">arduino-cli</div>
              <div className="flex items-center gap-2 text-slate-200 break-all">
                {env.arduino_cli_available ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                )}
                <span>
                  {env.arduino_cli_available
                    ? `${env.arduino_cli_path} (${env.arduino_cli_source})`
                    : "Não instalado (coloque em ./tools/arduino-cli/)"}
                </span>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border">
              <div className="text-slate-400 mb-1">Core ESP32 & addr2line</div>
              <div className="text-slate-200">
                ESP32 Core: {env.esp32_core_version || "Não instalado"} | addr2line:{" "}
                {env.addr2line_available ? "Disponível" : "Indisponível"}
              </div>
            </div>

            <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border md:col-span-2">
              <div className="text-slate-400 mb-1">Configuração Arduino Isolada (--config-file)</div>
              <div className="text-cyan-300 break-all">{env.config_file}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
