import type {
  AssistantAnswer,
  Consumption,
  Customer,
  Dashboard,
  FuelRecord,
  Lead,
  MaintenanceAlert,
  MaintenanceRecord,
  MaintenanceRule,
  OutreachSuggestion,
  Quotation,
  ServiceOrder,
  Vehicle,
} from "./types";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error((body as { detail?: string }).detail ?? `HTTP ${response.status}`);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ username: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  me: () => request<{ username: string }>("/auth/me"),

  vehicles: () => request<Vehicle[]>("/vehicles"),
  createVehicle: (data: Record<string, unknown>) =>
    request<Vehicle>("/vehicles", { method: "POST", body: JSON.stringify(data) }),

  customers: () => request<Customer[]>("/customers"),
  createCustomer: (data: Record<string, unknown>) =>
    request<Customer>("/customers", { method: "POST", body: JSON.stringify(data) }),

  quotations: () => request<Quotation[]>("/quotations"),
  createQuotation: (data: Record<string, unknown>) =>
    request<Quotation>("/quotations", { method: "POST", body: JSON.stringify(data) }),

  orders: () => request<ServiceOrder[]>("/service-orders"),
  transition: (id: string, action: string) =>
    request<ServiceOrder>(`/service-orders/${id}/${action}`, { method: "POST" }),
  deliver: (id: string, proof: string) =>
    request<ServiceOrder>(`/service-orders/${id}/deliver`, {
      method: "POST",
      body: JSON.stringify({ proof_of_delivery: proof }),
    }),
  addExpense: (id: string, data: Record<string, unknown>) =>
    request(`/service-orders/${id}/expenses`, { method: "POST", body: JSON.stringify(data) }),
  addPayment: (id: string, data: Record<string, unknown>) =>
    request(`/service-orders/${id}/payments`, { method: "POST", body: JSON.stringify(data) }),

  dashboard: () => request<Dashboard>("/dashboard"),

  leads: () => request<Lead[]>("/leads"),
  createLead: (data: Record<string, unknown>) =>
    request<Lead>("/leads", { method: "POST", body: JSON.stringify(data) }),
  setLeadStage: (id: string, stage: string) =>
    request<Lead>(`/leads/${id}/stage`, { method: "POST", body: JSON.stringify({ stage }) }),
  convertLead: (id: string) =>
    request<Customer>(`/leads/${id}/convert`, { method: "POST" }),
  leadOutreach: (id: string) =>
    request<OutreachSuggestion>(`/leads/${id}/outreach`, { method: "POST" }),

  addFuel: (vehicleId: string, data: Record<string, unknown>) =>
    request<FuelRecord>(`/vehicles/${vehicleId}/fuel`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  consumption: (vehicleId: string) =>
    request<Consumption>(`/vehicles/${vehicleId}/consumption`),
  addMaintenance: (vehicleId: string, data: Record<string, unknown>) =>
    request<MaintenanceRecord>(`/vehicles/${vehicleId}/maintenance`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  maintenanceRules: () => request<MaintenanceRule[]>("/maintenance-rules"),
  alerts: (vehicleId: string) => request<MaintenanceAlert[]>(`/vehicles/${vehicleId}/alerts`),

  ask: (question: string) =>
    request<AssistantAnswer>("/assistant/ask", {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
};

export function brl(value: string | number): string {
  return Number(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
