import React, { useState } from "react";
import {
  LayoutDashboard,
  Package,
  ShieldCheck,
  Terminal,
  Sparkles,
  Cpu,
} from "lucide-react";
import { WorkbenchDashboard } from "./pages/WorkbenchDashboard";
import { InventoryPage } from "./pages/InventoryPage";
import { PinoutGuardPage } from "./pages/PinoutGuardPage";
import { SerialDebuggerPage } from "./pages/SerialDebuggerPage";
import { CopilotPage } from "./pages/CopilotPage";

type PageKey = "dashboard" | "inventory" | "pinout" | "serial" | "copilot";

export default function App() {
  const [page, setPage] = useState<PageKey>("dashboard");

  const navItems: Array<{
    key: PageKey;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    { key: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { key: "inventory", label: "Inventário", icon: Package },
    { key: "pinout", label: "Pinout Guard", icon: ShieldCheck },
    { key: "serial", label: "Serial & Debugger", icon: Terminal },
    { key: "copilot", label: "Copiloto IA", icon: Sparkles },
  ];

  return (
    <div className="min-h-screen flex bg-[#0b101b] text-slate-100">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 bg-[#0e1524] border-r border-bench-border flex flex-col">
        <div className="px-4 py-5 border-b border-bench-border">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center">
              <Cpu className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <div className="font-bold text-base tracking-tight text-white">BenchMate</div>
              <div className="text-[10px] font-mono text-cyan-400 uppercase tracking-wider">
                Local Hardware Lab
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = page === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setPage(item.key)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  active
                    ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/35"
                    : "text-slate-400 hover:text-slate-100 hover:bg-[#151f33] border border-transparent"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-bench-border text-[11px] font-mono text-slate-500 space-y-1">
          <div>Isolado: backend/.venv</div>
          <div>Arduino: .arduino-local/</div>
          <div>MCP: backend/mcp_server.py</div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 p-6 overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          {page === "dashboard" && <WorkbenchDashboard onNavigate={setPage} />}
          {page === "inventory" && <InventoryPage />}
          {page === "pinout" && <PinoutGuardPage />}
          {page === "serial" && <SerialDebuggerPage />}
          {page === "copilot" && <CopilotPage />}
        </div>
      </main>
    </div>
  );
}
