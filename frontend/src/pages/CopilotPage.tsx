import React, { useEffect, useState } from "react";
import {
  Sparkles,
  Wrench,
  Bug,
  Repeat,
  Send,
  Copy,
  Code2,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
import { api, BoardDefinition, InventoryItem } from "../services/api";

type CopilotMode = "new_project" | "debug_error" | "replace_part";

export const CopilotPage: React.FC = () => {
  const [mode, setMode] = useState<CopilotMode>("new_project");
  const [boards, setBoards] = useState<BoardDefinition[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [boardId, setBoardId] = useState<string>("esp32_devkit_v1_30p");
  const [prompt, setPrompt] = useState<string>("");
  const [candidatePart, setCandidatePart] = useState<string>("");
  const [selectedItemIds, setSelectedItemIds] = useState<number[]>([]);
  const [configured, setConfigured] = useState<boolean>(false);
  const [modelName, setModelName] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [responseText, setResponseText] = useState<string>("");
  const [injectedContext, setInjectedContext] = useState<Record<string, unknown> | null>(null);
  const [assembledPrompt, setAssembledPrompt] = useState<string | null>(null);
  const [showContext, setShowContext] = useState<boolean>(false);
  const [copiedPrompt, setCopiedPrompt] = useState<boolean>(false);

  useEffect(() => {
    Promise.all([api.listBoards(), api.listInventory(), api.getCopilotStatus()]).then(
      ([bRes, iRes, cRes]) => {
        setBoards(bRes.boards);
        setInventory(iRes.items);
        setConfigured(cRes.configured);
        setModelName(cRes.model);
      }
    );
  }, []);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.askCopilot({
        mode,
        board_id: boardId,
        prompt: prompt.trim(),
        selected_item_ids: selectedItemIds,
        candidate_part: candidatePart.trim() || undefined,
      });
      setResponseText(res.response);
      setInjectedContext(res.injected_context);
      setAssembledPrompt(res.assembled_prompt || null);
    } catch (err) {
      setResponseText(err instanceof Error ? err.message : "Erro ao consultar copiloto.");
    } finally {
      setLoading(false);
    }
  };

  const toggleItem = (id: number) => {
    setSelectedItemIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const modes: Array<{
    id: CopilotMode;
    title: string;
    desc: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    {
      id: "new_project",
      title: "Novo Projeto",
      desc: "Injeta estoque real + placa e gera BOM, pinagem segura, C++ e validação em 3 passos.",
      icon: Wrench,
    },
    {
      id: "debug_error",
      title: "Debugar Erro Atual",
      desc: "Injeta último erro de compilação + últimas 60 linhas do Serial + crashes detectados.",
      icon: Bug,
    },
    {
      id: "replace_part",
      title: "Escolher / Substituir Peça",
      desc: "Valida compatibilidade elétrica com a placa e lista peças de apoio obrigatórias.",
      icon: Repeat,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-violet-400" />
            Copiloto IA de Bancada (Gemini BYOK)
          </h1>
          <p className="text-xs text-slate-400">
            Prompts estruturados com injeção automática do estoque SQLite, logs seriais e
            crashes detectados.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          {configured ? (
            <span className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-300">
              <CheckCircle2 className="w-3.5 h-3.5" /> Gemini BYOK ({modelName})
            </span>
          ) : (
            <span className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-amber-500/15 border border-amber-500/35 text-amber-300">
              <AlertTriangle className="w-3.5 h-3.5" /> Modo Prompt Local (sem GEMINI_API_KEY no .env)
            </span>
          )}
        </div>
      </div>

      {/* Mode Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {modes.map((m) => {
          const Icon = m.icon;
          const active = mode === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`text-left p-4 rounded-xl border transition ${
                active
                  ? "bg-violet-950/35 border-violet-500 text-white"
                  : "bg-bench-card border-bench-border hover:border-slate-600 text-slate-300"
              }`}
            >
              <div className="flex items-center gap-2 font-semibold text-sm mb-1">
                <Icon className={`w-4 h-4 ${active ? "text-violet-300" : "text-slate-400"}`} />
                {m.title}
              </div>
              <p className="text-xs text-slate-400">{m.desc}</p>
            </button>
          );
        })}
      </div>

      {/* Input Form */}
      <form
        onSubmit={handleAsk}
        className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-4 text-xs"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-slate-400 mb-1">Placa-alvo da Bancada</label>
            <select
              value={boardId}
              onChange={(e) => setBoardId(e.target.value)}
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-2 text-slate-100"
            >
              {boards.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.logic_voltage})
                </option>
              ))}
            </select>
          </div>

          {mode === "replace_part" && (
            <div>
              <label className="block text-slate-400 mb-1">Componente Candidato / Substituto</label>
              <input
                value={candidatePart}
                onChange={(e) => setCandidatePart(e.target.value)}
                placeholder="Ex: Sensor HC-SR04 5V, Relé 5V, MOSFET IRLZ44N..."
                className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-2 text-slate-100"
              />
            </div>
          )}
        </div>

        {mode === "new_project" && inventory.length > 0 && (
          <div>
            <label className="block text-slate-400 mb-1.5">
              Destacar componentes específicos do estoque (opcional — todo o estoque já é enviado):
            </label>
            <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto">
              {inventory.map((it) => {
                const selected = selectedItemIds.includes(it.id);
                return (
                  <button
                    key={it.id}
                    type="button"
                    onClick={() => toggleItem(it.id)}
                    className={`px-2.5 py-1 rounded-md border font-mono text-[11px] ${
                      selected
                        ? "bg-violet-600/30 border-violet-400 text-violet-200"
                        : "bg-[#0c1322] border-bench-border text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {it.name}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <div>
          <label className="block text-slate-400 mb-1">
            {mode === "new_project"
              ? "Descreva o projeto que você quer montar"
              : mode === "debug_error"
              ? "Contexto extra do sintoma (opcional — logs e crashes entram automaticamente)"
              : "Como você pretende usar esta peça?"}
          </label>
          <textarea
            rows={4}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={
              mode === "new_project"
                ? "Ex: Monitor de estufa com BME280, display OLED e alerta via Wi-Fi..."
                : mode === "debug_error"
                ? "Ex: Meu ESP32 está reiniciando toda vez que o Wi-Fi conecta..."
                : "Ex: Posso ligar esse sensor HC-SR04 direto no ESP32 ou preciso de divisor?"
            }
            className="w-full bg-[#090e18] border border-bench-border rounded-lg p-3 text-slate-100 focus:outline-none focus:border-violet-500"
          />
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white font-medium"
          >
            <Send className="w-4 h-4" />
            {loading ? "Analisando bancada..." : "Executar Copiloto"}
          </button>
        </div>
      </form>

      {/* Response Panel */}
      {responseText && (
        <div className="bg-bench-card border border-bench-border rounded-xl overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-[#0e1524] border-b border-bench-border text-xs">
            <span className="font-semibold text-violet-300">Resposta do BenchMate</span>
            <div className="flex items-center gap-2">
              {assembledPrompt && (
                <button
                  type="button"
                  onClick={async () => {
                    await navigator.clipboard.writeText(assembledPrompt);
                    setCopiedPrompt(true);
                    setTimeout(() => setCopiedPrompt(false), 1800);
                  }}
                  className="flex items-center gap-1 px-2.5 py-1 rounded bg-[#162033] border border-bench-border text-slate-200"
                >
                  <Copy className="w-3.5 h-3.5" />{" "}
                  {copiedPrompt ? "Prompt Copiado!" : "Copiar Prompt Estruturado"}
                </button>
              )}
              {injectedContext && (
                <button
                  type="button"
                  onClick={() => setShowContext((v) => !v)}
                  className="flex items-center gap-1 px-2.5 py-1 rounded bg-[#162033] border border-bench-border text-slate-300"
                >
                  <Code2 className="w-3.5 h-3.5" />{" "}
                  {showContext ? "Ocultar Contexto" : "Ver Contexto Injetado"}
                </button>
              )}
            </div>
          </div>

          <div className="p-4 whitespace-pre-wrap text-sm text-slate-200 leading-relaxed font-sans">
            {responseText}
          </div>

          {showContext && injectedContext && (
            <pre className="p-4 border-t border-bench-border bg-[#070b13] font-mono text-[11px] text-cyan-200 overflow-x-auto max-h-72">
              {JSON.stringify(injectedContext, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
};
