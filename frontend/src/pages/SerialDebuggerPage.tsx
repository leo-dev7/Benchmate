import React, { useEffect, useState } from "react";
import {
  Plug,
  Unplug,
  RefreshCw,
  Upload,
  Hammer,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import {
  AdcSample,
  api,
  BoardDefinition,
  CrashEvent,
  getSerialWsUrl,
  I2CDevice,
  SerialLine,
  SerialPortInfo,
  SerialStatus,
} from "../services/api";
import { SerialTerminal } from "../components/SerialTerminal";
import { CrashAlertPanel } from "../components/CrashAlertPanel";
import { MicroTestBar } from "../components/MicroTestBar";

const SAMPLE_SKETCH = `// Sketch rápido de teste BenchMate
void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("[BenchMate] Boot OK!");
}

void loop() {
  Serial.println("Heartbeat OK");
  delay(1000);
}
`;

export const SerialDebuggerPage: React.FC = () => {
  const [ports, setPorts] = useState<SerialPortInfo[]>([]);
  const [boards, setBoards] = useState<BoardDefinition[]>([]);
  const [selectedPort, setSelectedPort] = useState<string>("MOCK_ESP32");
  const [selectedFqbn, setSelectedFqbn] = useState<string>("esp32:esp32:esp32");
  const [baudrate, setBaudrate] = useState<number>(115200);
  const [status, setStatus] = useState<SerialStatus | null>(null);
  const [lines, setLines] = useState<SerialLine[]>([]);
  const [crashes, setCrashes] = useState<CrashEvent[]>([]);
  const [i2cDevices, setI2cDevices] = useState<I2CDevice[]>([]);
  const [adcSamples, setAdcSamples] = useState<AdcSample[]>([]);
  const [runningTest, setRunningTest] = useState<string | null>(null);
  const [adcPin, setAdcPin] = useState<number>(34);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  // Quick Builder drawer state
  const [showBuilder, setShowBuilder] = useState<boolean>(false);
  const [sketchCode, setSketchCode] = useState<string>(SAMPLE_SKETCH);
  const [buildOutput, setBuildOutput] = useState<string>("");
  const [building, setBuilding] = useState<boolean>(false);

  const refreshPorts = async () => {
    const res = await api.listSerialPorts();
    setPorts(res.ports);
    if (res.ports.length > 0 && !res.ports.some((p) => p.device === selectedPort)) {
      setSelectedPort(res.ports[0].device);
    }
  };

  useEffect(() => {
    refreshPorts();
    api.listBoards().then((res) => setBoards(res.boards));
  }, []);

  // WebSocket live connection
  useEffect(() => {
    let ws: WebSocket | null = null;
    let alive = true;

    const connectWs = () => {
      ws = new WebSocket(getSerialWsUrl());
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.kind === "init") {
            setStatus(msg.status);
            setLines(msg.lines || []);
            setCrashes(msg.crashes || []);
            setI2cDevices(msg.i2c_devices || []);
            setAdcSamples(msg.adc_samples || []);
          } else if (msg.kind === "line") {
            const entry: SerialLine = msg.data;
            setLines((prev) => [...prev.slice(-499), entry]);
            if (entry.event) {
              setCrashes((prev) => {
                const exists = prev.some(
                  (c) => c.timestamp === entry.event!.timestamp && c.title === entry.event!.title
                );
                if (exists) {
                  return prev.map((c) =>
                    c.timestamp === entry.event!.timestamp ? entry.event! : c
                  );
                }
                return [...prev, entry.event!];
              });
            }
            if (entry.i2c_device) {
              setI2cDevices((prev) => {
                const rest = prev.filter((d) => d.address !== entry.i2c_device!.address);
                return [...rest, entry.i2c_device!];
              });
            }
            if (entry.adc_sample) {
              setAdcSamples((prev) => [...prev.slice(-79), entry.adc_sample!]);
            }
          } else if (msg.kind === "status") {
            setStatus(msg.data);
          } else if (msg.kind === "cleared") {
            setLines([]);
            setCrashes([]);
            setI2cDevices([]);
            setAdcSamples([]);
          }
        } catch {
          // ignore malformed frames
        }
      };
      ws.onclose = () => {
        if (alive) {
          setTimeout(connectWs, 1500);
        }
      };
    };

    connectWs();
    return () => {
      alive = false;
      ws?.close();
    };
  }, []);

  const handleConnect = async () => {
    setBannerMsg(null);
    try {
      const st = await api.connectSerial(selectedPort, baudrate);
      setStatus(st);
    } catch (err) {
      setBannerMsg(err instanceof Error ? err.message : "Erro ao conectar");
    }
  };

  const handleDisconnect = async () => {
    const st = await api.disconnectSerial();
    setStatus(st);
  };

  const handleSend = async (text: string) => {
    try {
      await api.sendSerial(text);
    } catch (err) {
      setBannerMsg(err instanceof Error ? err.message : "Erro ao enviar");
    }
  };

  const handleClear = async () => {
    await api.clearSerial();
  };

  const handleRunMicroTest = async (testName: string) => {
    setRunningTest(testName);
    setBannerMsg(null);
    try {
      const res = await api.runMicroTest(testName, selectedFqbn, selectedPort, adcPin);
      if (!res.success) {
        setBannerMsg(
          res.upload_result?.stderr || `Falha ao executar micro-teste '${res.display_name}'.`
        );
      }
    } catch (err) {
      setBannerMsg(err instanceof Error ? err.message : "Erro no micro-teste");
    } finally {
      setRunningTest(null);
    }
  };

  const handleInjectMock = async (scenario: string) => {
    setBannerMsg(null);
    try {
      await api.injectMockScenario(scenario);
    } catch (err) {
      setBannerMsg(err instanceof Error ? err.message : "Erro ao injetar cenário");
    }
  };

  const handleCompile = async () => {
    setBuilding(true);
    setBuildOutput("Compilando com arduino-cli isolado (--config-file .arduino-local/arduino-cli.yaml)...");
    try {
      const res = await api.compileSketch(selectedFqbn, sketchCode);
      setBuildOutput(
        [
          `Status: ${res.success ? "SUCESSO" : "FALHA"}`,
          `Config: ${res.config_file}`,
          res.elf_path ? `ELF: ${res.elf_path}` : "",
          res.stdout,
          res.stderr,
        ]
          .filter(Boolean)
          .join("\n")
      );
    } catch (err) {
      setBuildOutput(err instanceof Error ? err.message : "Erro na compilação");
    } finally {
      setBuilding(false);
    }
  };

  const handleUpload = async () => {
    setBuilding(true);
    setBuildOutput(`Compilando e gravando em ${selectedPort} (com lock exclusivo de porta)...`);
    try {
      const res = await api.uploadSketch(selectedFqbn, selectedPort, sketchCode);
      setBuildOutput(
        [
          `Status: ${res.success ? "SUCESSO" : "FALHA"} ${res.mock ? "(MOCK)" : ""}`,
          res.stdout,
          res.stderr,
        ]
          .filter(Boolean)
          .join("\n")
      );
    } catch (err) {
      setBuildOutput(err instanceof Error ? err.message : "Erro no upload");
    } finally {
      setBuilding(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Top Serial Connection Bar */}
      <div className="bg-bench-card border border-bench-border rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <select
            value={selectedPort}
            onChange={(e) => setSelectedPort(e.target.value)}
            className="bg-[#090e18] border border-bench-border rounded-lg px-3 py-2 font-mono text-slate-100 min-w-[240px]"
          >
            {ports.map((p) => (
              <option key={p.device} value={p.device}>
                {p.device} — {p.chip}
              </option>
            ))}
          </select>

          <select
            value={baudrate}
            onChange={(e) => setBaudrate(Number(e.target.value))}
            className="bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-2 font-mono text-slate-100"
          >
            {[9600, 57600, 115200, 230400, 460800].map((b) => (
              <option key={b} value={b}>
                {b} baud
              </option>
            ))}
          </select>

          <select
            value={selectedFqbn}
            onChange={(e) => setSelectedFqbn(e.target.value)}
            className="bg-[#090e18] border border-bench-border rounded-lg px-2.5 py-2 font-mono text-slate-100"
          >
            {boards.map((b) => (
              <option key={b.id} value={b.fqbn}>
                {b.name} ({b.fqbn})
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={refreshPorts}
            className="p-2 rounded-lg bg-[#0d1424] border border-bench-border hover:border-cyan-500/50 text-slate-300"
            title="Reescanear portas USB"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>

        <div className="flex items-center gap-2">
          {status?.connected ? (
            <button
              type="button"
              onClick={handleDisconnect}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-red-600/80 hover:bg-red-600 text-xs font-medium text-white"
            >
              <Unplug className="w-4 h-4" /> Desconectar ({status.port})
            </button>
          ) : (
            <button
              type="button"
              onClick={handleConnect}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white"
            >
              <Plug className="w-4 h-4" /> Conectar Monitor
            </button>
          )}
        </div>
      </div>

      {bannerMsg && (
        <div className="p-3 rounded-lg bg-amber-950/35 border border-amber-500/45 text-xs text-amber-200 font-mono">
          {bannerMsg}
        </div>
      )}

      {/* 1-Click Micro-Tests & Mock Injector */}
      <MicroTestBar
        runningTest={runningTest}
        adcPin={adcPin}
        onAdcPinChange={setAdcPin}
        onRunMicroTest={handleRunMicroTest}
        onInjectMock={handleInjectMock}
      />

      {/* Split Terminal + Crash/I2C/ADC Panel */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7">
          <SerialTerminal
            lines={lines}
            connected={Boolean(status?.connected)}
            onSend={handleSend}
            onClear={handleClear}
          />
        </div>
        <div className="xl:col-span-5">
          <CrashAlertPanel
            crashes={crashes}
            i2cDevices={i2cDevices}
            adcSamples={adcSamples}
          />
        </div>
      </div>

      {/* Collapsible Isolated Arduino CLI Sketch Builder */}
      <div className="bg-bench-card border border-bench-border rounded-xl overflow-hidden">
        <button
          type="button"
          onClick={() => setShowBuilder((v) => !v)}
          className="w-full flex items-center justify-between px-4 py-3 text-xs font-semibold text-slate-200 hover:bg-[#182235]"
        >
          <span className="flex items-center gap-2">
            <Hammer className="w-4 h-4 text-cyan-400" />
            Compilador & Gravador Isolado (`arduino-cli` em `.arduino-local/`)
          </span>
          {showBuilder ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        {showBuilder && (
          <div className="p-4 border-t border-bench-border space-y-3">
            <textarea
              value={sketchCode}
              onChange={(e) => setSketchCode(e.target.value)}
              rows={8}
              className="w-full bg-[#070b13] border border-bench-border rounded-lg p-3 font-mono text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            />
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={building}
                onClick={handleCompile}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-medium text-white"
              >
                <Hammer className="w-3.5 h-3.5" /> Compilar (.elf)
              </button>
              <button
                type="button"
                disabled={building}
                onClick={handleUpload}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-medium text-white"
              >
                <Upload className="w-3.5 h-3.5" /> Compilar & Gravar em {selectedPort}
              </button>
            </div>
            {buildOutput && (
              <pre className="p-3 bg-[#070b13] border border-bench-border rounded-lg font-mono text-[11px] text-slate-300 overflow-x-auto max-h-56 whitespace-pre-wrap">
                {buildOutput}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
