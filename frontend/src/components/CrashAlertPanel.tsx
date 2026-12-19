import React from "react";
import { AlertTriangle, Cpu, Activity, CheckCircle2, Flame } from "lucide-react";
import { AdcSample, CrashEvent, I2CDevice } from "../services/api";

interface CrashAlertPanelProps {
  crashes: CrashEvent[];
  i2cDevices: I2CDevice[];
  adcSamples: AdcSample[];
}

export const CrashAlertPanel: React.FC<CrashAlertPanelProps> = ({
  crashes,
  i2cDevices,
  adcSamples,
}) => {
  // Build SVG polyline points for ADC samples
  const adcChartWidth = 340;
  const adcChartHeight = 96;
  const visibleAdc = adcSamples.slice(-40);
  const maxRaw = Math.max(4095, ...visibleAdc.map((s) => s.raw));
  const polylinePoints = visibleAdc
    .map((s, idx) => {
      const x =
        visibleAdc.length <= 1
          ? adcChartWidth / 2
          : (idx / (visibleAdc.length - 1)) * (adcChartWidth - 16) + 8;
      const y = adcChartHeight - 10 - (s.raw / maxRaw) * (adcChartHeight - 20);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const lastAdc = visibleAdc[visibleAdc.length - 1];

  return (
    <div className="space-y-4">
      {/* Crash Alerts */}
      <div className="bg-bench-card border border-bench-border rounded-xl p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-100">
            <Flame className="w-4 h-4 text-red-400" />
            Auto-Debugger em Tempo Real
          </h3>
          <span
            className={`text-xs font-mono px-2 py-0.5 rounded-full ${
              crashes.length > 0
                ? "bg-red-500/20 text-red-300 border border-red-500/40"
                : "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
            }`}
          >
            {crashes.length} alerta(s)
          </span>
        </div>

        {crashes.length === 0 ? (
          <div className="flex items-center gap-2 text-xs text-slate-400 bg-[#0d1422] border border-bench-border rounded-lg p-3">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            Nenhuma falha detectada (Brownout, Guru Meditation, Watchdog ou erro de upload).
          </div>
        ) : (
          <div className="space-y-3 max-h-[260px] overflow-y-auto pr-1">
            {[...crashes].reverse().map((ev, idx) => (
              <div
                key={`${ev.timestamp}-${idx}`}
                className="bg-red-950/25 border border-red-500/40 rounded-lg p-3 space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-red-300 font-semibold text-xs">
                    <AlertTriangle className="w-4 h-4 shrink-0" />
                    {ev.title}
                  </div>
                  <span className="text-[10px] font-mono text-slate-400 shrink-0">
                    {ev.timestamp.slice(11, 19)}
                  </span>
                </div>
                <p className="text-xs text-slate-200">{ev.diagnosis}</p>
                {ev.backtrace && (
                  <div className="bg-[#080d16] border border-bench-border rounded p-2 font-mono text-[11px]">
                    <div className="text-amber-300 break-all">Backtrace: {ev.backtrace}</div>
                    {ev.decoded_backtrace?.decoded ? (
                      <div className="mt-1 text-emerald-300 space-y-0.5">
                        {ev.decoded_backtrace.frames.map((fr, i) => (
                          <div key={i}>{fr}</div>
                        ))}
                      </div>
                    ) : (
                      <div className="mt-1 text-slate-400">
                        {ev.decoded_backtrace?.reason}
                      </div>
                    )}
                  </div>
                )}
                <ul className="list-disc list-inside text-[11px] text-slate-300 space-y-0.5">
                  {ev.actions.map((act, i) => (
                    <li key={i}>{act}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* I2C Scanner Parsed Results */}
      <div className="bg-bench-card border border-bench-border rounded-xl p-4">
        <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-100 mb-2">
          <Cpu className="w-4 h-4 text-emerald-400" />
          Dispositivos I2C Detectados ({i2cDevices.length})
        </h3>
        {i2cDevices.length === 0 ? (
          <p className="text-xs text-slate-400">
            Execute o Micro-Teste <strong>I2C Scanner</strong> para detectar endereços automaticamente.
          </p>
        ) : (
          <div className="space-y-1.5">
            {i2cDevices.map((dev) => (
              <div
                key={dev.address}
                className="flex items-center justify-between bg-[#0d1422] border border-emerald-500/30 rounded-lg px-3 py-1.5 text-xs"
              >
                <span className="font-mono font-bold text-emerald-300">{dev.address}</span>
                <span className="text-slate-200">{dev.likely_device}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ADC Live Sparkline */}
      <div className="bg-bench-card border border-bench-border rounded-xl p-4">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-semibold flex items-center gap-2 text-slate-100">
            <Activity className="w-4 h-4 text-cyan-400" />
            ADC Live Reader
          </h3>
          {lastAdc && (
            <span className="font-mono text-xs text-cyan-300">
              raw={lastAdc.raw} {lastAdc.mv !== null ? `(${lastAdc.mv} mV)` : ""}
            </span>
          )}
        </div>
        {visibleAdc.length === 0 ? (
          <p className="text-xs text-slate-400">
            Execute <strong>ADC Live Reader</strong> para visualizar o sinal analógico em tempo real.
          </p>
        ) : (
          <svg
            viewBox={`0 0 ${adcChartWidth} ${adcChartHeight}`}
            className="w-full h-24 bg-[#080d16] rounded-lg border border-bench-border"
          >
            <line
              x1="0"
              y1={adcChartHeight / 2}
              x2={adcChartWidth}
              y2={adcChartHeight / 2}
              stroke="#1e293b"
              strokeDasharray="4 4"
            />
            <polyline
              fill="none"
              stroke="#22d3ee"
              strokeWidth="2"
              points={polylinePoints}
            />
          </svg>
        )}
      </div>
    </div>
  );
};
