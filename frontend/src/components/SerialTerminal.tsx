import React, { useEffect, useRef, useState } from "react";
import { Send, Trash2, ArrowDownToLine } from "lucide-react";
import { SerialLine } from "../services/api";

interface SerialTerminalProps {
  lines: SerialLine[];
  connected: boolean;
  onSend: (text: string) => void;
  onClear: () => void;
}

export const SerialTerminal: React.FC<SerialTerminalProps> = ({
  lines,
  connected,
  onSend,
  onClear,
}) => {
  const [input, setInput] = useState("");
  const [autoScroll, setAutoScroll] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (autoScroll) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [lines, autoScroll]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !connected) return;
    onSend(input.trim());
    setInput("");
  };

  const getLineClass = (line: SerialLine) => {
    if (line.event?.severity === "critical") return "text-red-400 bg-red-950/35";
    if (line.event) return "text-amber-300 bg-amber-950/25";
    if (line.i2c_device) return "text-emerald-300 bg-emerald-950/20";
    if (line.source === "tx") return "text-cyan-300";
    if (line.source === "system") return "text-slate-400 italic";
    return "text-slate-200";
  };

  return (
    <div className="flex flex-col bg-[#070b13] border border-bench-border rounded-xl overflow-hidden h-[460px]">
      <div className="flex items-center justify-between px-3 py-2 bg-[#0f1624] border-b border-bench-border text-xs">
        <span className="font-mono text-slate-300">
          Monitor Serial — {lines.length} linhas (ring buffer máx. 500)
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setAutoScroll((v) => !v)}
            className={`flex items-center gap-1 px-2 py-1 rounded border text-[11px] ${
              autoScroll
                ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-300"
                : "border-bench-border text-slate-400"
            }`}
          >
            <ArrowDownToLine className="w-3.5 h-3.5" /> Auto-scroll
          </button>
          <button
            type="button"
            onClick={onClear}
            className="flex items-center gap-1 px-2 py-1 rounded border border-bench-border text-slate-400 hover:text-red-300 hover:border-red-500/40 text-[11px]"
          >
            <Trash2 className="w-3.5 h-3.5" /> Limpar
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 font-mono text-xs leading-relaxed space-y-0.5">
        {lines.length === 0 ? (
          <div className="h-full flex items-center justify-center text-slate-500">
            Conecte uma porta serial ou use MOCK_ESP32 / Micro-Testes para ver os logs ao vivo.
          </div>
        ) : (
          lines.map((line) => {
            const ts = line.timestamp ? line.timestamp.slice(11, 23) : "";
            return (
              <div
                key={line.id}
                className={`px-2 py-0.5 rounded break-all flex gap-2 ${getLineClass(line)}`}
              >
                <span className="text-slate-500 shrink-0 select-none">{ts}</span>
                <span>{line.text}</span>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 p-2 bg-[#0f1624] border-t border-bench-border"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={!connected}
          placeholder={
            connected
              ? "Enviar comando serial (ex: ping, i2c)..."
              : "Conecte a uma porta para enviar dados..."
          }
          className="flex-1 bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 font-mono text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-500 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={!connected || !input.trim()}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-xs font-medium text-white"
        >
          <Send className="w-3.5 h-3.5" /> Enviar
        </button>
      </form>
    </div>
  );
};
