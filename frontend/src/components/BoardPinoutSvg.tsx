import React from "react";
import { BoardDefinition, BoardPin, PinAssignment, PinoutIssue } from "../services/api";

interface BoardPinoutSvgProps {
  board: BoardDefinition;
  assignments: PinAssignment[];
  issues: PinoutIssue[];
  selectedGpio: number | null;
  wifiEnabled: boolean;
  onSelectPin: (pin: BoardPin) => void;
}

export const BoardPinoutSvg: React.FC<BoardPinoutSvgProps> = ({
  board,
  assignments,
  issues,
  selectedGpio,
  wifiEnabled,
  onSelectPin,
}) => {
  const leftPins = board.pins
    .filter((p) => p.side === "left")
    .sort((a, b) => a.position - b.position);
  const rightPins = board.pins
    .filter((p) => p.side === "right")
    .sort((a, b) => a.position - b.position);

  const maxRows = Math.max(leftPins.length, rightPins.length);
  const rowStep = 28;
  const topOffset = 84;
  const svgHeight = topOffset + maxRows * rowStep + 56;
  const svgWidth = 640;
  const pcbX = 205;
  const pcbW = 230;
  const pcbY = 44;
  const pcbH = svgHeight - 74;

  const assignmentsByGpio = new Map<number, PinAssignment[]>();
  for (const a of assignments) {
    const list = assignmentsByGpio.get(a.gpio) || [];
    list.push(a);
    assignmentsByGpio.set(a.gpio, list);
  }

  const severityByGpio = new Map<number, "error" | "warning" | "info">();
  for (const iss of issues) {
    const curr = severityByGpio.get(iss.gpio);
    if (iss.severity === "error") {
      severityByGpio.set(iss.gpio, "error");
    } else if (iss.severity === "warning" && curr !== "error") {
      severityByGpio.set(iss.gpio, "warning");
    } else if (!curr) {
      severityByGpio.set(iss.gpio, "info");
    }
  }

  const getPinVisual = (pin: BoardPin) => {
    if (pin.gpio === null) {
      if (pin.capabilities.includes("ground")) return { fill: "#334155", stroke: "#64748b", badge: "GND" };
      if (pin.capabilities.includes("power_3v3")) return { fill: "#b91c1c", stroke: "#f87171", badge: "3V3" };
      if (pin.capabilities.includes("power_5v") || pin.capabilities.includes("power_vin"))
        return { fill: "#c2410c", stroke: "#fb923c", badge: "PWR" };
      return { fill: "#475569", stroke: "#94a3b8", badge: "CTL" };
    }

    const sev = severityByGpio.get(pin.gpio);
    const assigned = assignmentsByGpio.get(pin.gpio);

    if (sev === "error") return { fill: "#dc2626", stroke: "#fca5a5", badge: "ERR" };
    if (sev === "warning") return { fill: "#d97706", stroke: "#fcd34d", badge: "WARN" };
    if (assigned && assigned.length > 0) return { fill: "#0891b2", stroke: "#67e8f9", badge: "USE" };
    if (pin.is_strapping) return { fill: "#78350f", stroke: "#f59e0b", badge: "STRP" };
    if (pin.is_input_only) return { fill: "#312e81", stroke: "#818cf8", badge: "IN" };
    if (wifiEnabled && board.adc2_gpios.includes(pin.gpio))
      return { fill: "#1e293b", stroke: "#f59e0b", badge: "ADC2" };
    return { fill: "#1e293b", stroke: "#38bdf8", badge: "GPIO" };
  };

  const pcbFill =
    board.id === "arduino_uno"
      ? "#0d4f6b"
      : board.id === "rp2040_pico"
      ? "#0f5132"
      : "#111827";

  const renderPinRow = (pin: BoardPin, index: number, side: "left" | "right") => {
    const y = topOffset + index * rowStep;
    const isLeft = side === "left";
    const padX = isLeft ? pcbX + 14 : pcbX + pcbW - 14;
    const wireEndX = isLeft ? pcbX - 18 : pcbX + pcbW + 18;
    const tagX = isLeft ? 10 : pcbX + pcbW + 24;
    const tagW = 166;
    const visual = getPinVisual(pin);
    const isSelected = pin.gpio !== null && pin.gpio === selectedGpio;
    const assigned = pin.gpio !== null ? assignmentsByGpio.get(pin.gpio) : undefined;
    const assignedText =
      assigned && assigned.length > 0
        ? assigned.map((a) => `${a.component_name}.${a.signal_name}`).join(" + ")
        : null;

    return (
      <g
        key={`${side}-${pin.position}-${pin.label}`}
        onClick={() => onSelectPin(pin)}
        className={pin.gpio !== null ? "cursor-pointer group" : "cursor-default"}
      >
        <title>
          {pin.label} — {pin.notes}
        </title>

        {/* Trace wire */}
        <line
          x1={padX}
          y1={y}
          x2={wireEndX}
          y2={y}
          stroke={isSelected ? "#22d3ee" : visual.stroke}
          strokeWidth={isSelected ? 2.5 : 1.5}
          strokeOpacity={0.85}
        />

        {/* Label pill */}
        <rect
          x={tagX}
          y={y - 10}
          width={tagW}
          height={20}
          rx={4}
          fill={isSelected ? "#0e7490" : visual.fill}
          stroke={isSelected ? "#67e8f9" : visual.stroke}
          strokeWidth={isSelected ? 2 : 1}
          fillOpacity={0.92}
        />

        {/* Label text */}
        <text
          x={isLeft ? tagX + 8 : tagX + tagW - 8}
          y={y + 4}
          textAnchor={isLeft ? "start" : "end"}
          className="font-mono text-[10px] fill-slate-100 select-none"
        >
          {assignedText
            ? assignedText.length > 22
              ? assignedText.slice(0, 21) + "…"
              : assignedText
            : pin.label}
        </text>

        {/* Pin GPIO badge inside tag if assigned */}
        {assignedText && (
          <text
            x={isLeft ? tagX + tagW - 6 : tagX + 6}
            y={y + 4}
            textAnchor={isLeft ? "end" : "start"}
            className="font-mono text-[9px] fill-cyan-200 font-bold select-none"
          >
            G{pin.gpio}
          </text>
        )}

        {/* PCB copper pad */}
        <circle
          cx={padX}
          cy={y}
          r={isSelected ? 6.5 : 5}
          fill="#0b101b"
          stroke={isSelected ? "#22d3ee" : "#eab308"}
          strokeWidth={isSelected ? 2.5 : 1.8}
        />
      </g>
    );
  };

  return (
    <div className="w-full overflow-x-auto bg-[#090e18] border border-bench-border rounded-xl p-3">
      <svg
        viewBox={`0 0 ${svgWidth} ${svgHeight}`}
        className="w-full max-w-[680px] mx-auto h-auto"
        role="img"
        aria-label={`Diagrama de pinagem ${board.name}`}
      >
        {/* PCB outline */}
        <rect
          x={pcbX}
          y={pcbY}
          width={pcbW}
          height={pcbH}
          rx={12}
          fill={pcbFill}
          stroke="#334155"
          strokeWidth={2}
        />

        {/* USB Connector at top */}
        <rect
          x={pcbX + pcbW / 2 - 32}
          y={pcbY - 12}
          width={64}
          height={28}
          rx={4}
          fill="#94a3b8"
          stroke="#cbd5e1"
          strokeWidth={1.5}
        />
        <text
          x={pcbX + pcbW / 2}
          y={pcbY + 6}
          textAnchor="middle"
          className="font-mono text-[9px] fill-slate-900 font-bold select-none"
        >
          USB
        </text>

        {/* MCU Silkscreen Box */}
        <rect
          x={pcbX + 46}
          y={pcbY + 56}
          width={pcbW - 92}
          height={110}
          rx={6}
          fill="#1e293b"
          stroke="#475569"
          strokeWidth={1.5}
        />
        <text
          x={pcbX + pcbW / 2}
          y={pcbY + 102}
          textAnchor="middle"
          className="font-mono text-[11px] fill-slate-200 font-bold select-none"
        >
          {board.mcu}
        </text>
        <text
          x={pcbX + pcbW / 2}
          y={pcbY + 120}
          textAnchor="middle"
          className="font-mono text-[9px] fill-cyan-400 select-none"
        >
          Lógica {board.logic_voltage}
        </text>
        {board.has_wifi && (
          <text
            x={pcbX + pcbW / 2}
            y={pcbY + 138}
            textAnchor="middle"
            className={`font-mono text-[9px] font-semibold select-none ${
              wifiEnabled ? "fill-emerald-400" : "fill-slate-400"
            }`}
          >
            Wi-Fi: {wifiEnabled ? "ON (ADC2 bloc.)" : "OFF"}
          </text>
        )}

        {/* Board title at bottom of PCB */}
        <text
          x={pcbX + pcbW / 2}
          y={pcbY + pcbH - 22}
          textAnchor="middle"
          className="font-mono text-[9px] fill-slate-400 select-none"
        >
          {board.name}
        </text>

        {/* Left & Right Pins */}
        {leftPins.map((pin, idx) => renderPinRow(pin, idx, "left"))}
        {rightPins.map((pin, idx) => renderPinRow(pin, idx, "right"))}
      </svg>

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-center gap-3 mt-2 pt-2 border-t border-bench-border text-[11px] text-slate-400 font-mono">
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-cyan-600 border border-cyan-300" /> Atribuído
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-red-600 border border-red-300" /> Erro / Conflito
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-amber-900 border border-amber-400" /> Strapping / Alerta
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-indigo-900 border border-indigo-400" /> Input-Only
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-red-800 border border-red-400" /> 3V3 / Power
        </span>
      </div>
    </div>
  );
};
