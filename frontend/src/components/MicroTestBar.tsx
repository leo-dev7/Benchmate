import React from "react";
import { HeartPulse, Search, Activity, Wifi, FlaskConical } from "lucide-react";

interface MicroTestBarProps {
  runningTest: string | null;
  adcPin: number;
  onAdcPinChange: (pin: number) => void;
  onRunMicroTest: (testName: string) => void;
  onInjectMock: (scenario: string) => void;
}

export const MicroTestBar: React.FC<MicroTestBarProps> = ({
  runningTest,
  adcPin,
  onAdcPinChange,
  onRunMicroTest,
  onInjectMock,
}) => {
  const tests = [
    {
      id: "serial_heartbeat",
      label: "Serial Heartbeat + Blink",
      icon: HeartPulse,
      color: "border-emerald-500/40 hover:bg-emerald-500/15 text-emerald-300",
    },
    {
      id: "i2c_scanner",
      label: "I2C Scanner",
      icon: Search,
      color: "border-cyan-500/40 hover:bg-cyan-500/15 text-cyan-300",
    },
    {
      id: "adc_reader",
      label: "ADC Live Reader",
      icon: Activity,
      color: "border-violet-500/40 hover:bg-violet-500/15 text-violet-300",
    },
    {
      id: "wifi_24ghz_scan",
      label: "Wi-Fi 2.4 GHz + Fonte",
      icon: Wifi,
      color: "border-amber-500/40 hover:bg-amber-500/15 text-amber-300",
    },
  ];

  const mockScenarios = [
    { id: "boot", label: "Simular Boot" },
    { id: "i2c_scan", label: "Simular I2C (0x3C/0x76)" },
    { id: "brownout", label: "Injetar Brownout" },
    { id: "guru_meditation", label: "Injetar Guru Meditation" },
    { id: "watchdog", label: "Injetar Watchdog" },
    { id: "adc_stream", label: "Simular Onda ADC" },
  ];

  return (
    <div className="bg-bench-card border border-bench-border rounded-xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Micro-Testes 1-Clique na Bancada (libera porta automaticamente antes do upload)
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-400">Pino ADC1:</span>
          <select
            value={adcPin}
            onChange={(e) => onAdcPinChange(Number(e.target.value))}
            className="bg-[#090e18] border border-bench-border rounded px-2 py-1 font-mono text-xs text-slate-200"
          >
            {[32, 33, 34, 35, 36, 39, 26, 14].map((pin) => (
              <option key={pin} value={pin}>
                GPIO {pin}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {tests.map((t) => {
          const Icon = t.icon;
          const busy = runningTest === t.id;
          return (
            <button
              key={t.id}
              type="button"
              disabled={runningTest !== null}
              onClick={() => onRunMicroTest(t.id)}
              className={`flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg border bg-[#0c1322] text-xs font-medium transition disabled:opacity-50 ${t.color}`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{busy ? "Executando..." : t.label}</span>
            </button>
          );
        })}
      </div>

      <div className="pt-2 border-t border-bench-border flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5 text-[11px] font-mono text-slate-400 mr-1">
          <FlaskConical className="w-3.5 h-3.5 text-fuchsia-400" />
          Simulador MOCK_ESP32:
        </span>
        {mockScenarios.map((sc) => (
          <button
            key={sc.id}
            type="button"
            onClick={() => onInjectMock(sc.id)}
            className="px-2.5 py-1 rounded-md text-[11px] font-mono bg-[#0b111f] border border-slate-700 hover:border-fuchsia-500/60 hover:text-fuchsia-200 text-slate-300 transition"
          >
            {sc.label}
          </button>
        ))}
      </div>
    </div>
  );
};
