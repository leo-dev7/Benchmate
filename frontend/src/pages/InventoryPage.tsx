import React, { useEffect, useState } from "react";
import {
  Plus,
  Trash2,
  Zap,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Search,
  ShoppingCart,
  PackageCheck,
} from "lucide-react";
import {
  api,
  BoardDefinition,
  InventoryItem,
  ProjectValidationReport,
} from "../services/api";

const CATEGORIES = [
  "all",
  "board",
  "sensor",
  "actuator",
  "driver",
  "display",
  "module",
  "passive",
  "power",
] as const;

export const InventoryPage: React.FC = () => {
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [boards, setBoards] = useState<BoardDefinition[]>([]);
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [search, setSearch] = useState<string>("");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [boardId, setBoardId] = useState<string>("esp32_devkit_v1_30p");
  const [wifiEnabled, setWifiEnabled] = useState<boolean>(true);
  const [report, setReport] = useState<ProjectValidationReport | null>(null);
  const [showAddForm, setShowAddForm] = useState<boolean>(false);

  const [newItem, setNewItem] = useState({
    name: "",
    category: "sensor" as InventoryItem["category"],
    quantity: 1,
    logic_voltage: "3.3V" as InventoryItem["logic_voltage"],
    supply_voltage_min: 3.3,
    supply_voltage_max: 5.0,
    typical_current_ma: 10,
    peak_current_ma: 25,
    protocol: "I2C" as InventoryItem["protocol"],
    i2c_default_address: "",
    requires_support_hardware: "",
    notes: "",
  });

  const loadData = async () => {
    const [invRes, brdRes] = await Promise.all([
      api.listInventory(categoryFilter, search),
      api.listBoards(),
    ]);
    setItems(invRes.items);
    setBoards(brdRes.boards);
  };

  useEffect(() => {
    loadData();
  }, [categoryFilter, search]);

  useEffect(() => {
    if (selectedIds.length === 0) {
      setReport(null);
      return;
    }
    api
      .validateProject(boardId, selectedIds, wifiEnabled)
      .then(setReport)
      .catch(() => {});
  }, [boardId, selectedIds, wifiEnabled, items]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleAdjustQty = async (item: InventoryItem, delta: number) => {
    const nextQty = Math.max(0, item.quantity + delta);
    await api.updateInventoryItem(item.id, { quantity: nextQty });
    loadData();
  };

  const handleDelete = async (id: number) => {
    await api.deleteInventoryItem(id);
    setSelectedIds((prev) => prev.filter((x) => x !== id));
    loadData();
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newItem.name.trim()) return;
    await api.createInventoryItem({
      name: newItem.name.trim(),
      category: newItem.category,
      quantity: Number(newItem.quantity),
      logic_voltage: newItem.logic_voltage,
      supply_voltage_min: Number(newItem.supply_voltage_min),
      supply_voltage_max: Number(newItem.supply_voltage_max),
      typical_current_ma: Number(newItem.typical_current_ma),
      peak_current_ma: Number(newItem.peak_current_ma),
      protocol: newItem.protocol,
      i2c_default_address: newItem.i2c_default_address.trim() || null,
      requires_support_hardware: newItem.requires_support_hardware
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      notes: newItem.notes.trim(),
    });
    setNewItem({
      name: "",
      category: "sensor",
      quantity: 1,
      logic_voltage: "3.3V",
      supply_voltage_min: 3.3,
      supply_voltage_max: 5.0,
      typical_current_ma: 10,
      peak_current_ma: 25,
      protocol: "I2C",
      i2c_default_address: "",
      requires_support_hardware: "",
      notes: "",
    });
    setShowAddForm(false);
    loadData();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">
            Inventário da Bancada & Validador Elétrico
          </h1>
          <p className="text-xs text-slate-400">
            Marque componentes na tabela para simular um projeto e validar tensão 3.3V/5V,
            corrente (+30% margem) e cargas indutivas.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowAddForm((v) => !v)}
          className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-xs font-medium text-white"
        >
          <Plus className="w-4 h-4" />
          Novo Componente
        </button>
      </div>

      {/* Add Component Form */}
      {showAddForm && (
        <form
          onSubmit={handleCreate}
          className="bg-bench-card border border-cyan-500/40 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs"
        >
          <div className="lg:col-span-2">
            <label className="block text-slate-400 mb-1">Nome do Componente</label>
            <input
              required
              value={newItem.name}
              onChange={(e) => setNewItem({ ...newItem, name: e.target.value })}
              placeholder="Ex: Sensor BMP280, Servo MG996R..."
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Categoria</label>
            <select
              value={newItem.category}
              onChange={(e) =>
                setNewItem({ ...newItem, category: e.target.value as InventoryItem["category"] })
              }
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2 py-1.5 text-slate-100"
            >
              {CATEGORIES.filter((c) => c !== "all").map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Quantidade</label>
            <input
              type="number"
              min={0}
              value={newItem.quantity}
              onChange={(e) => setNewItem({ ...newItem, quantity: Number(e.target.value) })}
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 font-mono text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Tensão Lógica</label>
            <select
              value={newItem.logic_voltage}
              onChange={(e) =>
                setNewItem({
                  ...newItem,
                  logic_voltage: e.target.value as InventoryItem["logic_voltage"],
                })
              }
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2 py-1.5 text-slate-100"
            >
              <option value="3.3V">3.3V</option>
              <option value="5V">5V</option>
              <option value="3.3V-5V">3.3V-5V</option>
              <option value="other">other</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Protocolo</label>
            <select
              value={newItem.protocol}
              onChange={(e) =>
                setNewItem({ ...newItem, protocol: e.target.value as InventoryItem["protocol"] })
              }
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-2 py-1.5 text-slate-100"
            >
              {["GPIO", "I2C", "SPI", "UART", "ADC", "PWM", "ONEWIRE", "NONE"].map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Corrente Típica (mA)</label>
            <input
              type="number"
              step="0.5"
              min={0}
              value={newItem.typical_current_ma}
              onChange={(e) =>
                setNewItem({ ...newItem, typical_current_ma: Number(e.target.value) })
              }
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 font-mono text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Corrente de Pico (mA)</label>
            <input
              type="number"
              step="1"
              min={0}
              value={newItem.peak_current_ma}
              onChange={(e) => setNewItem({ ...newItem, peak_current_ma: Number(e.target.value) })}
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 font-mono text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">End. I2C (opcional)</label>
            <input
              value={newItem.i2c_default_address}
              onChange={(e) => setNewItem({ ...newItem, i2c_default_address: e.target.value })}
              placeholder="0x3C"
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 font-mono text-slate-100"
            />
          </div>
          <div className="lg:col-span-2">
            <label className="block text-slate-400 mb-1">Hardware de Apoio (separado por vírgula)</label>
            <input
              value={newItem.requires_support_hardware}
              onChange={(e) =>
                setNewItem({ ...newItem, requires_support_hardware: e.target.value })
              }
              placeholder="divisor resistivo 5V->3.3V, diodo flyback"
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Notas</label>
            <input
              value={newItem.notes}
              onChange={(e) => setNewItem({ ...newItem, notes: e.target.value })}
              className="w-full bg-[#090e18] border border-bench-border rounded-lg px-3 py-1.5 text-slate-100"
            />
          </div>
          <div className="lg:col-span-4 flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="px-3 py-1.5 rounded-lg border border-bench-border text-slate-300"
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium"
            >
              Salvar Componente
            </button>
          </div>
        </form>
      )}

      {/* Project Electrical Validator Panel */}
      <div className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Zap className="w-4 h-4 text-amber-400" />
            Validador Elétrico do Projeto ({selectedIds.length} peça(s) selecionada(s))
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <select
              value={boardId}
              onChange={(e) => setBoardId(e.target.value)}
              className="bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-1.5 text-slate-100"
            >
              {boards.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.logic_voltage})
                </option>
              ))}
            </select>
            <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={wifiEnabled}
                onChange={(e) => setWifiEnabled(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900"
              />
              Wi-Fi Ativo (ESP32 ~450 mA pico)
            </label>
            {selectedIds.length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedIds([])}
                className="text-slate-400 hover:text-slate-200 underline"
              >
                Limpar seleção
              </button>
            )}
          </div>
        </div>

        {!report ? (
          <div className="text-xs text-slate-400 bg-[#0b111e] border border-bench-border rounded-lg p-3">
            Marque as caixas na tabela abaixo (por exemplo, <strong>HC-SR04</strong> ou{" "}
            <strong>Motor DC 5V</strong>) para testar o cálculo de corrente e detecção automática
            de incompatibilidades elétricas.
          </div>
        ) : (
          <div className="space-y-4">
            {/* Power numbers */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs font-mono">
              <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border">
                <div className="text-slate-400">Status Elétrico</div>
                <div
                  className={`mt-1 font-bold flex items-center gap-1.5 ${
                    report.safe_to_build ? "text-emerald-400" : "text-red-400"
                  }`}
                >
                  {report.safe_to_build ? (
                    <>
                      <CheckCircle2 className="w-4 h-4" /> SEGURO
                    </>
                  ) : (
                    <>
                      <AlertOctagon className="w-4 h-4" /> BLOQUEADO ({report.error_count})
                    </>
                  )}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border">
                <div className="text-slate-400">Corrente Típica Total</div>
                <div className="mt-1 text-base font-bold text-slate-100">
                  {report.power_budget.total_typical_ma} mA
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[#0b111e] border border-bench-border">
                <div className="text-slate-400">Corrente de Pico Total</div>
                <div className="mt-1 text-base font-bold text-amber-300">
                  {report.power_budget.total_peak_ma} mA
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[#0b111e] border border-cyan-500/30">
                <div className="text-slate-400">Fonte Mínima (+30%)</div>
                <div className="mt-1 text-base font-bold text-cyan-300">
                  {report.power_budget.recommended_supply_ma} mA
                </div>
              </div>
            </div>

            {/* Issues list */}
            {report.issues.length > 0 && (
              <div className="space-y-2">
                {report.issues.map((iss, idx) => (
                  <div
                    key={idx}
                    className={`flex items-start gap-2.5 p-3 rounded-lg border text-xs ${
                      iss.severity === "error"
                        ? "bg-red-950/30 border-red-500/50 text-red-200"
                        : iss.severity === "warning"
                        ? "bg-amber-950/30 border-amber-500/40 text-amber-200"
                        : "bg-cyan-950/25 border-cyan-500/30 text-cyan-200"
                    }`}
                  >
                    {iss.severity === "error" ? (
                      <AlertOctagon className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    ) : iss.severity === "warning" ? (
                      <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    ) : (
                      <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                    )}
                    <span>{iss.message}</span>
                  </div>
                ))}
              </div>
            )}

            {/* BOM In Stock vs To Buy */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-[#0b111e] border border-emerald-500/30">
                <div className="font-semibold text-emerald-300 flex items-center gap-1.5 mb-2">
                  <PackageCheck className="w-4 h-4" /> Já Disponível no Estoque
                </div>
                <ul className="space-y-1 text-slate-300">
                  {report.bom.in_stock.map((b) => (
                    <li key={b.id}>
                      • {b.name} <span className="font-mono text-emerald-400">(qtd: {b.quantity})</span>
                    </li>
                  ))}
                  {report.bom.support_in_stock.map((s, i) => (
                    <li key={`sup-ok-${i}`} className="text-emerald-200/80">
                      • [Apoio] {s}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="p-3 rounded-lg bg-[#0b111e] border border-amber-500/30">
                <div className="font-semibold text-amber-300 flex items-center gap-1.5 mb-2">
                  <ShoppingCart className="w-4 h-4" /> Falta Comprar / Adicionar
                </div>
                {report.bom.out_of_stock.length === 0 && report.bom.support_to_buy.length === 0 ? (
                  <p className="text-slate-400">Tudo necessário já está no seu estoque.</p>
                ) : (
                  <ul className="space-y-1 text-amber-200">
                    {report.bom.out_of_stock.map((b) => (
                      <li key={b.id}>• {b.name} (qtd: 0)</li>
                    ))}
                    {report.bom.support_to_buy.map((s, i) => (
                      <li key={`sup-buy-${i}`}>• {s}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Filters & Inventory Table */}
      <div className="bg-bench-card border border-bench-border rounded-xl overflow-hidden">
        <div className="p-3 border-b border-bench-border flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`px-2.5 py-1 rounded-md text-xs font-mono capitalize ${
                  categoryFilter === cat
                    ? "bg-cyan-600 text-white"
                    : "bg-[#0c1322] text-slate-400 hover:text-slate-200"
                }`}
              >
                {cat === "all" ? "todos" : cat}
              </button>
            ))}
          </div>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar nome, I2C, notas..."
              className="bg-[#090e18] border border-bench-border rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-100 w-56"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#0e1524] text-slate-400 font-mono uppercase text-[11px]">
              <tr>
                <th className="p-3 w-10">Proj</th>
                <th className="p-3">Componente</th>
                <th className="p-3">Cat.</th>
                <th className="p-3">Lógica</th>
                <th className="p-3">Corrente (Típ/Pico)</th>
                <th className="p-3">Protocolo</th>
                <th className="p-3">Qtd</th>
                <th className="p-3 w-10"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bench-border">
              {items.map((it) => {
                const checked = selectedIds.includes(it.id);
                return (
                  <tr
                    key={it.id}
                    className={`hover:bg-[#172135] ${checked ? "bg-cyan-950/20" : ""}`}
                  >
                    <td className="p-3">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSelect(it.id)}
                        className="rounded border-slate-600 bg-slate-900 cursor-pointer"
                      />
                    </td>
                    <td className="p-3">
                      <div className="font-medium text-slate-100">{it.name}</div>
                      {it.notes && <div className="text-[11px] text-slate-400 mt-0.5">{it.notes}</div>}
                    </td>
                    <td className="p-3 font-mono text-slate-300">{it.category}</td>
                    <td className="p-3 font-mono">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] ${
                          it.logic_voltage === "5V"
                            ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                            : it.logic_voltage === "3.3V"
                            ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                            : "bg-slate-700/40 text-slate-300"
                        }`}
                      >
                        {it.logic_voltage}
                      </span>
                    </td>
                    <td className="p-3 font-mono text-slate-300">
                      {it.typical_current_ma} / {it.peak_current_ma} mA
                    </td>
                    <td className="p-3 font-mono text-slate-300">
                      {it.protocol}
                      {it.i2c_default_address ? ` (${it.i2c_default_address})` : ""}
                    </td>
                    <td className="p-3 font-mono">
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleAdjustQty(it, -1)}
                          className="w-5 h-5 rounded bg-[#0c1322] border border-bench-border hover:border-slate-500 text-slate-300"
                        >
                          -
                        </button>
                        <span
                          className={`w-6 text-center font-bold ${
                            it.quantity === 0 ? "text-red-400" : "text-emerald-300"
                          }`}
                        >
                          {it.quantity}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleAdjustQty(it, 1)}
                          className="w-5 h-5 rounded bg-[#0c1322] border border-bench-border hover:border-slate-500 text-slate-300"
                        >
                          +
                        </button>
                      </div>
                    </td>
                    <td className="p-3">
                      <button
                        type="button"
                        onClick={() => handleDelete(it.id)}
                        className="text-slate-500 hover:text-red-400"
                        title="Remover componente"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
