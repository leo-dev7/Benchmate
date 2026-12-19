import React, { useEffect, useState } from "react";
import {
  ShieldCheck,
  AlertOctagon,
  AlertTriangle,
  Info,
  Plus,
  Trash2,
  Copy,
  Download,
  FileCode2,
  Table2,
} from "lucide-react";
import { BoardPinoutSvg } from "../components/BoardPinoutSvg";
import {
  api,
  BoardDefinition,
  BoardPin,
  PinAssignment,
  PinoutValidation,
} from "../services/api";

const PIN_MODES = [
  "digital_out",
  "digital_in",
  "input_pullup",
  "adc",
  "pwm",
  "i2c_sda",
  "i2c_scl",
  "spi",
  "uart",
  "touch",
];

const DEFAULT_ESP32_PRESET: PinAssignment[] = [
  { gpio: 21, component_name: "OLED_SSD1306", signal_name: "SDA", mode: "i2c_sda", i2c_address: "0x3C", voltage: "3.3V" },
  { gpio: 22, component_name: "OLED_SSD1306", signal_name: "SCL", mode: "i2c_scl", i2c_address: "0x3C", voltage: "3.3V" },
  { gpio: 21, component_name: "BME280", signal_name: "SDA", mode: "i2c_sda", i2c_address: "0x76", voltage: "3.3V" },
  { gpio: 22, component_name: "BME280", signal_name: "SCL", mode: "i2c_scl", i2c_address: "0x76", voltage: "3.3V" },
  { gpio: 34, component_name: "Potenciometro", signal_name: "SIG", mode: "adc", voltage: "3.3V" },
];

const STORAGE_PREFIX = "benchmate_pinout_v1_";

function loadSavedAssignments(boardId: string): PinAssignment[] {
  try {
    const raw = localStorage.getItem(`${STORAGE_PREFIX}${boardId}`);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return boardId === "esp32_devkit_v1_30p" ? DEFAULT_ESP32_PRESET : [];
}

export const PinoutGuardPage: React.FC = () => {
  const [boards, setBoards] = useState<BoardDefinition[]>([]);
  const [boardId, setBoardId] = useState<string>("esp32_devkit_v1_30p");
  const [wifiEnabled, setWifiEnabled] = useState<boolean>(true);
  const [assignments, setAssignments] = useState<PinAssignment[]>(() =>
    loadSavedAssignments("esp32_devkit_v1_30p")
  );
  const [validation, setValidation] = useState<PinoutValidation | null>(null);
  const [selectedPin, setSelectedPin] = useState<BoardPin | null>(null);
  const [exportTab, setExportTab] = useState<"pins_h" | "markdown">("pins_h");
  const [exportData, setExportData] = useState<{
    header_code: string;
    wiring_markdown: string;
  } | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  const [form, setForm] = useState<PinAssignment>({
    gpio: 32,
    component_name: "Sensor",
    signal_name: "SIG",
    mode: "digital_out",
    i2c_address: "",
    voltage: "3.3V",
    notes: "",
  });

  useEffect(() => {
    api.listBoards().then((res) => setBoards(res.boards));
  }, []);

  const currentBoard = boards.find((b) => b.id === boardId) || null;

  useEffect(() => {
    if (!currentBoard) return;
    api
      .exportPins(boardId, assignments, wifiEnabled)
      .then((res) => {
        setValidation(res.validation);
        setExportData({
          header_code: res.header_code,
          wiring_markdown: res.wiring_markdown,
        });
      })
      .catch(() => {});
  }, [boardId, assignments, wifiEnabled, currentBoard]);

  useEffect(() => {
    try {
      localStorage.setItem(`${STORAGE_PREFIX}${boardId}`, JSON.stringify(assignments));
    } catch {
      // ignore storage errors
    }
  }, [boardId, assignments]);

  const handleBoardChange = (nextId: string) => {
    setBoardId(nextId);
    setSelectedPin(null);
    const nextBoard = boards.find((b) => b.id === nextId);
    setAssignments(loadSavedAssignments(nextId));
    if (nextBoard) {
      setForm((f) => ({ ...f, voltage: nextBoard.logic_voltage }));
    }
  };

  const handleSelectPin = (pin: BoardPin) => {
    setSelectedPin(pin);
    if (pin.gpio !== null) {
      setForm((f) => ({
        ...f,
        gpio: pin.gpio as number,
        voltage: currentBoard?.logic_voltage || "3.3V",
      }));
    }
  };

  const handleAddAssignment = (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.component_name.trim() || !form.signal_name.trim()) return;
    setAssignments((prev) => [
      ...prev,
      {
        gpio: Number(form.gpio),
        component_name: form.component_name.trim(),
        signal_name: form.signal_name.trim(),
        mode: form.mode,
        i2c_address: form.i2c_address?.trim() || undefined,
        voltage: form.voltage,
        notes: form.notes?.trim() || undefined,
      },
    ]);
  };

  const handleRemove = (idx: number) => {
    setAssignments((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleCopy = async () => {
    if (!exportData) return;
    const text = exportTab === "pins_h" ? exportData.header_code : exportData.wiring_markdown;
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleDownloadPinsH = () => {
    if (!exportData) return;
    const blob = new Blob([exportData.header_code], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "pins.h";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
            Pinout Guard — Planejador Visual Determinístico
          </h1>
          <p className="text-xs text-slate-400">
            Clique em qualquer pino do diagrama SVG para atribuir sinais e validar conflitos de
            Flash, Input-Only, Strapping e ADC2+Wi-Fi em tempo real.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            value={boardId}
            onChange={(e) => handleBoardChange(e.target.value)}
            className="bg-bench-card border border-bench-border rounded-lg px-3 py-2 text-slate-100"
          >
            {boards.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>

          {currentBoard?.has_wifi && (
            <label className="flex items-center gap-1.5 bg-bench-card border border-bench-border rounded-lg px-3 py-2 text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={wifiEnabled}
                onChange={(e) => setWifiEnabled(e.target.checked)}
              />
              Wi-Fi Ativo
            </label>
          )}
        </div>
      </div>

      {/* Main Split: SVG Board + Controls/Validation */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-6 space-y-3">
          {currentBoard && (
            <BoardPinoutSvg
              board={currentBoard}
              assignments={assignments}
              issues={validation?.issues || []}
              selectedGpio={selectedPin?.gpio ?? form.gpio}
              wifiEnabled={wifiEnabled}
              onSelectPin={handleSelectPin}
            />
          )}

          {selectedPin && (
            <div className="bg-bench-card border border-cyan-500/35 rounded-xl p-3.5 text-xs space-y-1">
              <div className="font-mono font-bold text-cyan-300">
                {selectedPin.label}{" "}
                {selectedPin.gpio !== null ? `(GPIO ${selectedPin.gpio})` : "(Alimentação/Controle)"}
              </div>
              <div className="text-slate-300">{selectedPin.notes}</div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {selectedPin.capabilities.map((cap) => (
                  <span
                    key={cap}
                    className="px-2 py-0.5 rounded bg-[#0c1322] border border-bench-border font-mono text-[10px] text-slate-300"
                  >
                    {cap}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="xl:col-span-6 space-y-4">
          {/* Assignment Editor */}
          <form
            onSubmit={handleAddAssignment}
            className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-3 text-xs"
          >
            <div className="font-semibold text-slate-200">Atribuir Sinal a um GPIO</div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              <div>
                <label className="block text-slate-400 mb-1">GPIO</label>
                <input
                  type="number"
                  value={form.gpio}
                  onChange={(e) => setForm({ ...form, gpio: Number(e.target.value) })}
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-1.5 font-mono text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Componente</label>
                <input
                  required
                  value={form.component_name}
                  onChange={(e) => setForm({ ...form, component_name: e.target.value })}
                  placeholder="OLED, Rele, LDR..."
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-1.5 text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Sinal</label>
                <input
                  required
                  value={form.signal_name}
                  onChange={(e) => setForm({ ...form, signal_name: e.target.value })}
                  placeholder="SDA, OUT, ADC..."
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-1.5 font-mono text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Modo</label>
                <select
                  value={form.mode}
                  onChange={(e) => setForm({ ...form, mode: e.target.value })}
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2 py-1.5 font-mono text-slate-100"
                >
                  {PIN_MODES.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Tensão do Sinal</label>
                <select
                  value={form.voltage}
                  onChange={(e) => setForm({ ...form, voltage: e.target.value })}
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2 py-1.5 font-mono text-slate-100"
                >
                  <option value="3.3V">3.3V</option>
                  <option value="5V">5V</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">End. I2C (opcional)</label>
                <input
                  value={form.i2c_address || ""}
                  onChange={(e) => setForm({ ...form, i2c_address: e.target.value })}
                  placeholder="0x3C"
                  className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-1.5 font-mono text-slate-100"
                />
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-medium"
              >
                <Plus className="w-3.5 h-3.5" /> Adicionar Pino
              </button>
            </div>
          </form>

          {/* Active Assignments */}
          <div className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-200">
                Conexões Planejadas ({assignments.length})
              </span>
              {assignments.length > 0 && (
                <button
                  type="button"
                  onClick={() => setAssignments([])}
                  className="text-slate-400 hover:text-red-300"
                >
                  Limpar tudo
                </button>
              )}
            </div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
              {assignments.map((a, idx) => (
                <div
                  key={`${a.gpio}-${a.component_name}-${idx}`}
                  className="flex items-center justify-between bg-[#0c1322] border border-bench-border rounded-lg px-3 py-1.5 text-xs font-mono"
                >
                  <div className="flex items-center gap-2">
                    <span className="px-1.5 py-0.5 rounded bg-cyan-500/20 text-cyan-300 font-bold">
                      GPIO {a.gpio}
                    </span>
                    <span className="text-slate-100">
                      {a.component_name}.{a.signal_name}
                    </span>
                    <span className="text-slate-400">({a.mode})</span>
                    {a.i2c_address && (
                      <span className="text-emerald-300">[{a.i2c_address}]</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRemove(idx)}
                    className="text-slate-500 hover:text-red-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Deterministic Rules Output */}
          <div className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-200">Validação Determinística</span>
              {validation && (
                <span
                  className={`px-2 py-0.5 rounded-full font-mono ${
                    validation.valid
                      ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                      : "bg-red-500/20 text-red-300 border border-red-500/40"
                  }`}
                >
                  {validation.valid
                    ? `VÁLIDO (${validation.warning_count} aviso(s))`
                    : `${validation.error_count} ERRO(S) BLOQUEANTE(S)`}
                </span>
              )}
            </div>
            {validation && validation.issues.length === 0 ? (
              <div className="text-xs text-emerald-300 bg-emerald-950/25 border border-emerald-500/30 rounded-lg p-3">
                Nenhum conflito ou risco detectado para esta pinagem.
              </div>
            ) : (
              <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
                {validation?.issues.map((iss, idx) => (
                  <div
                    key={idx}
                    className={`flex items-start gap-2 p-2.5 rounded-lg border text-xs ${
                      iss.severity === "error"
                        ? "bg-red-950/30 border-red-500/50 text-red-200"
                        : iss.severity === "warning"
                        ? "bg-amber-950/30 border-amber-500/40 text-amber-200"
                        : "bg-cyan-950/20 border-cyan-500/30 text-cyan-200"
                    }`}
                  >
                    {iss.severity === "error" ? (
                      <AlertOctagon className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    ) : iss.severity === "warning" ? (
                      <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    ) : (
                      <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <span className="font-mono font-bold mr-1.5">[{iss.code}]</span>
                      {iss.message}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 1-Click Export Panel */}
      {exportData && (
        <div className="bg-bench-card border border-bench-border rounded-xl overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-[#0e1524] border-b border-bench-border">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setExportTab("pins_h")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono ${
                  exportTab === "pins_h"
                    ? "bg-cyan-600 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <FileCode2 className="w-3.5 h-3.5" /> pins.h (C++)
              </button>
              <button
                type="button"
                onClick={() => setExportTab("markdown")}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono ${
                  exportTab === "markdown"
                    ? "bg-cyan-600 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Table2 className="w-3.5 h-3.5" /> Tabela de Ligações (Markdown)
              </button>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#162033] border border-bench-border hover:border-cyan-500/50 text-xs text-slate-200"
              >
                <Copy className="w-3.5 h-3.5" /> {copied ? "Copiado!" : "Copiar"}
              </button>
              <button
                type="button"
                onClick={handleDownloadPinsH}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs text-white"
              >
                <Download className="w-3.5 h-3.5" /> Baixar pins.h
              </button>
            </div>
          </div>
          <pre className="p-4 font-mono text-xs text-slate-200 overflow-x-auto bg-[#080d16] max-h-72">
            {exportTab === "pins_h" ? exportData.header_code : exportData.wiring_markdown}
          </pre>
        </div>
      )}
    </div>
  );
};
