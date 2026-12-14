import type {
  AssistantAnswer,
  Consumption,
  Contract,
  ContractRadar,
  Customer,
  Dashboard,
  FuelRecord,
  ImportReport,
  IntelligenceOverview,
  Lead,
  MaintenanceAlert,
  MaintenanceRecord,
  MaintenanceRule,
  MarketingAnalytics,
  MarketingCatalog,
  MarketingMessage,
  OutreachSuggestion,
  Payment,
  Quotation,
  ReportInfo,
  RetentionReport,
  RouteQuote,
  ServiceOrder,
  Vehicle,
} from "./types";

function formatDetail(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const entry = item as { loc?: (string | number)[]; msg?: string };
        const field = (entry.loc ?? []).filter((part) => part !== "body").join(".");
        return field ? `${field}: ${entry.msg ?? "valor inválido"}` : (entry.msg ?? "valor inválido");
      })
      .join("; ");
  }
  return `HTTP ${status}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(formatDetail((body as { detail?: unknown }).detail, response.status));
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
  updateVehicle: (id: string, data: Record<string, unknown>) =>
    request<Vehicle>(`/vehicles/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteVehicle: (id: string) => request<void>(`/vehicles/${id}`, { method: "DELETE" }),

  customers: () => request<Customer[]>("/customers"),
  createCustomer: (data: Record<string, unknown>) =>
    request<Customer>("/customers", { method: "POST", body: JSON.stringify(data) }),
  updateCustomer: (id: string, data: Record<string, unknown>) =>
    request<Customer>(`/customers/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteCustomer: (id: string) => request<void>(`/customers/${id}`, { method: "DELETE" }),

  routeQuote: (data: Record<string, unknown>) =>
    request<RouteQuote>("/routes/quote", { method: "POST", body: JSON.stringify(data) }),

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

  contracts: () => request<Contract[]>("/contracts"),
  createContract: (data: Record<string, unknown>) =>
    request<Contract>("/contracts", { method: "POST", body: JSON.stringify(data) }),
  contractRadar: () => request<ContractRadar>("/contracts/radar"),
  generateContractOrder: (id: string) =>
    request<ServiceOrder>(`/contracts/${id}/generate-order`, { method: "POST" }),

  intelligence: () => request<IntelligenceOverview>("/intelligence/overview"),
  retention: () => request<RetentionReport>("/intelligence/retention"),
  reports: () => request<ReportInfo[]>("/reports"),

  marketingCatalog: () => request<MarketingCatalog>("/marketing/catalog"),
  marketingMessage: (segment: string, companyName: string) =>
    request<MarketingMessage>("/marketing/message", {
      method: "POST",
      body: JSON.stringify({ segment, company_name: companyName || null }),
    }),
  marketingAnalytics: () => request<MarketingAnalytics>("/marketing/analytics"),

  importCsv: (entity: string, csvText: string) =>
    request<ImportReport>("/import", {
      method: "POST",
      body: JSON.stringify({ entity, csv_text: csvText }),
    }),
  payments: (orderId: string) => request<Payment[]>(`/service-orders/${orderId}/payments`),
};

export function brl(value: string | number): string {
  return Number(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
