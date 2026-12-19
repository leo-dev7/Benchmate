export interface InventoryItem {
  id: number;
  name: string;
  category:
    | "board"
    | "sensor"
    | "actuator"
    | "driver"
    | "passive"
    | "power"
    | "display"
    | "module";
  quantity: number;
  logic_voltage: "3.3V" | "5V" | "3.3V-5V" | "other";
  supply_voltage_min: number;
  supply_voltage_max: number;
  typical_current_ma: number;
  peak_current_ma: number;
  protocol: "GPIO" | "I2C" | "SPI" | "UART" | "ADC" | "PWM" | "ONEWIRE" | "NONE";
  i2c_default_address: string | null;
  requires_support_hardware: string[];
  notes: string;
}

export interface ProjectValidationReport {
  board_id: string;
  board_name: string;
  board_logic_voltage: string;
  board_in_stock: boolean;
  wifi_enabled: boolean;
  safe_to_build: boolean;
  power_budget: {
    board_typical_ma: number;
    board_peak_ma: number;
    peripherals_typical_ma: number;
    peripherals_peak_ma: number;
    total_typical_ma: number;
    total_peak_ma: number;
    safety_margin_percent: number;
    recommended_supply_ma: number;
  };
  error_count: number;
  warning_count: number;
  issues: Array<{
    severity: "error" | "warning" | "info";
    code: string;
    item: string | null;
    message: string;
  }>;
  bom: {
    in_stock: Array<{ id: number; name: string; quantity: number; category: string }>;
    out_of_stock: Array<{ id: number; name: string; quantity: number; category: string }>;
    support_in_stock: string[];
    support_to_buy: string[];
  };
}

export interface BoardPin {
  position: number;
  gpio: number | null;
  label: string;
  side: "left" | "right";
  capabilities: string[];
  is_input_only: boolean;
  is_strapping: boolean;
  is_flash_reserved: boolean;
  notes: string;
}

export interface BoardDefinition {
  id: string;
  name: string;
  mcu: string;
  fqbn: string;
  logic_voltage: string;
  logic_voltage_num: number;
  base_typical_current_ma: number;
  base_peak_current_ma: number;
  wifi_peak_current_ma: number;
  has_wifi: boolean;
  onboard_led_gpio: number;
  default_i2c: { sda: number; scl: number };
  flash_reserved_gpios: number[];
  input_only_gpios: number[];
  strapping_gpios: number[];
  adc1_gpios: number[];
  adc2_gpios: number[];
  notes: string;
  pins: BoardPin[];
}

export interface PinAssignment {
  gpio: number;
  component_name: string;
  signal_name: string;
  mode: string;
  i2c_address?: string;
  voltage?: string;
  notes?: string;
}

export interface PinoutIssue {
  severity: "error" | "warning" | "info";
  code: string;
  gpio: number;
  component: string;
  message: string;
}

export interface PinoutValidation {
  board_id: string;
  board_name: string;
  wifi_enabled: boolean;
  valid: boolean;
  error_count: number;
  warning_count: number;
  info_count: number;
  issues: PinoutIssue[];
}

export interface SerialPortInfo {
  device: string;
  description: string;
  chip: string;
  vid: string | null;
  pid: string | null;
  manufacturer: string | null;
  is_mock: boolean;
}

export interface CrashEvent {
  type: string;
  severity: string;
  title: string;
  raw_line: string;
  diagnosis: string;
  actions: string[];
  timestamp: string;
  backtrace?: string | null;
  decoded_backtrace?: {
    decoded: boolean;
    reason?: string;
    raw_addresses: string[];
    frames: string[];
    tool?: string;
    elf_path?: string;
  } | null;
}

export interface I2CDevice {
  address: string;
  likely_device: string;
  raw_line: string;
}

export interface AdcSample {
  raw: number;
  mv: number | null;
  timestamp: string;
}

export interface SerialLine {
  id: number;
  timestamp: string;
  text: string;
  source: "device" | "system" | "tx";
  event?: CrashEvent | null;
  i2c_device?: I2CDevice | null;
  adc_sample?: AdcSample | null;
}

export interface SerialStatus {
  connected: boolean;
  port: string | null;
  baudrate: number;
  is_mock: boolean;
  suspended_for_upload: boolean;
  buffered_lines: number;
  crash_count: number;
  i2c_devices: I2CDevice[];
  last_error: string | null;
}

export interface BuilderEnvStatus {
  arduino_cli_available: boolean;
  arduino_cli_path: string | null;
  arduino_cli_source: string;
  arduino_cli_version: string | null;
  config_file: string;
  isolated_directories: Record<string, string>;
  installed_cores: Array<{ id: string; version: string; name: string }>;
  esp32_core_version: string | null;
  esp32_core_major: string | null;
  addr2line_available: boolean;
  addr2line_path: string | null;
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errData = await res.json();
      detail = errData.detail || JSON.stringify(errData);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Inventory
  listInventory: (category?: string, search?: string) => {
    const params = new URLSearchParams();
    if (category && category !== "all") params.set("category", category);
    if (search) params.set("search", search);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<{ items: InventoryItem[] }>(`/api/inventory${qs}`);
  },
  createInventoryItem: (payload: Omit<InventoryItem, "id">) =>
    request<InventoryItem>("/api/inventory", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateInventoryItem: (id: number, payload: Partial<Omit<InventoryItem, "id">>) =>
    request<InventoryItem>(`/api/inventory/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteInventoryItem: (id: number) =>
    request<{ deleted: boolean }>(`/api/inventory/${id}`, { method: "DELETE" }),
  validateProject: (board_id: string, item_ids: number[], wifi_enabled: boolean) =>
    request<ProjectValidationReport>("/api/inventory/validate-project", {
      method: "POST",
      body: JSON.stringify({ board_id, item_ids, wifi_enabled }),
    }),

  // Boards & Pinout
  listBoards: () => request<{ boards: BoardDefinition[] }>("/api/boards"),
  validatePinout: (boardId: string, assignments: PinAssignment[], wifi_enabled: boolean) =>
    request<PinoutValidation>(`/api/boards/${boardId}/validate-pinout`, {
      method: "POST",
      body: JSON.stringify({ assignments, wifi_enabled }),
    }),
  exportPins: (boardId: string, assignments: PinAssignment[], wifi_enabled: boolean) =>
    request<{
      board_id: string;
      valid: boolean;
      header_code: string;
      wiring_markdown: string;
      validation: PinoutValidation;
    }>(`/api/boards/${boardId}/export-pins`, {
      method: "POST",
      body: JSON.stringify({ assignments, wifi_enabled }),
    }),

  // Serial
  listSerialPorts: () => request<{ ports: SerialPortInfo[] }>("/api/serial/ports"),
  getSerialStatus: () => request<SerialStatus>("/api/serial/status"),
  connectSerial: (port: string, baudrate: number) =>
    request<SerialStatus>("/api/serial/connect", {
      method: "POST",
      body: JSON.stringify({ port, baudrate }),
    }),
  disconnectSerial: () =>
    request<SerialStatus>("/api/serial/disconnect", { method: "POST" }),
  sendSerial: (data: string) =>
    request<{ sent: boolean }>("/api/serial/send", {
      method: "POST",
      body: JSON.stringify({ data, add_newline: true }),
    }),
  clearSerial: () => request<{ cleared: boolean }>("/api/serial/clear", { method: "POST" }),
  injectMockScenario: (scenario: string) =>
    request<Record<string, unknown>>("/api/serial/mock/inject", {
      method: "POST",
      body: JSON.stringify({ scenario, delay_ms: 40 }),
    }),
  getCrashes: () =>
    request<{ crashes: CrashEvent[]; i2c_devices: I2CDevice[] }>("/api/serial/crashes"),

  // Builder & Micro-Tests
  getBuilderEnv: () => request<BuilderEnvStatus>("/api/builder/env"),
  compileSketch: (fqbn: string, code: string, sketch_name = "benchmate_sketch") =>
    request<{
      success: boolean;
      stdout: string;
      stderr: string;
      elf_path: string | null;
      config_file: string;
    }>("/api/builder/compile", {
      method: "POST",
      body: JSON.stringify({ fqbn, code, sketch_name }),
    }),
  uploadSketch: (fqbn: string, port: string, code: string, sketch_name = "benchmate_sketch") =>
    request<{
      success: boolean;
      mock?: boolean;
      stdout: string;
      stderr: string;
    }>("/api/builder/upload", {
      method: "POST",
      body: JSON.stringify({ fqbn, port, code, sketch_name }),
    }),
  runMicroTest: (testName: string, fqbn: string, port: string, adc_pin = 34) =>
    request<{
      success: boolean;
      mock?: boolean;
      display_name: string;
      i2c_devices?: I2CDevice[];
      adc_samples?: AdcSample[];
      crashes?: CrashEvent[];
      upload_result?: { stderr?: string; stdout?: string };
    }>(`/api/builder/micro-test/${testName}`, {
      method: "POST",
      body: JSON.stringify({ fqbn, port, adc_pin }),
    }),

  // Copilot
  getCopilotStatus: () =>
    request<{ configured: boolean; model: string; provider: string }>("/api/copilot/status"),
  askCopilot: (payload: {
    mode: "new_project" | "debug_error" | "replace_part";
    board_id: string;
    prompt: string;
    selected_item_ids?: number[];
    candidate_part?: string;
  }) =>
    request<{
      configured: boolean;
      model: string;
      mode: string;
      response: string;
      error?: string;
      injected_context: Record<string, unknown>;
      assembled_prompt?: string;
    }>("/api/copilot/ask", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export function getSerialWsUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/serial`;
}
