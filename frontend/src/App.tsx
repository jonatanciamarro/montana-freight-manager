import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, brl } from "./api";
import type {
  AssistantAnswer,
  Consumption,
  Contract,
  ContractRadar,
  Customer,
  Dashboard,
  ImportReport,
  IntelligenceOverview,
  Lead,
  MaintenanceAlert,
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

const TABS = [
  "dashboard",
  "vehicles",
  "customers",
  "quotation",
  "orders",
  "finance",
  "leads",
  "frota",
  "assistente",
  "contratos",
  "inteligencia",
  "marketing",
  "dados",
  "qualp",
] as const;
type Tab = (typeof TABS)[number];

const LABELS: Record<Tab, string> = {
  dashboard: "Painel",
  vehicles: "Veículos",
  customers: "Clientes",
  quotation: "Cotação",
  orders: "Ordens",
  finance: "Financeiro",
  leads: "Leads",
  frota: "Frota",
  assistente: "Assistente",
  contratos: "Contratos",
  inteligencia: "Inteligência",
  marketing: "Marketing",
  dados: "Dados",
  qualp: "Qualp",
};

const NEXT_ACTIONS: Record<string, string[]> = {
  ACCEPTED: ["schedule", "cancel"],
  SCHEDULED: ["start", "cancel"],
  IN_PROGRESS: ["pickup", "fail", "cancel"],
  PICKED_UP: ["deliver", "fail"],
  DELIVERED: ["awaiting-payment"],
  PAID: ["close"],
};

const ACTION_LABELS: Record<string, string> = {
  schedule: "Agendar",
  start: "Iniciar",
  pickup: "Coletado",
  deliver: "Entregar",
  "awaiting-payment": "Aguardando pagamento",
  close: "Fechar",
  cancel: "Cancelar",
  fail: "Falhou",
};

function useResource<T>(loader: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  useEffect(() => {
    let alive = true;
    loader()
      .then((value) => {
        if (alive) {
          setData(value);
          setError("");
        }
      })
      .catch((err: Error) => {
        if (alive) setError(err.message);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);
  return { data, error, reload };
}

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="card">
      <h2>{label}</h2>
      <div className="metric">{value}</div>
      {hint ? <div className="muted">{hint}</div> : null}
    </div>
  );
}

function Login({ onLogin }: { onLogin: (username: string) => void }) {
  const [username, setUsername] = useState("operator");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const user = await api.login(username, password);
      onLogin(user.username);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>Montana Freight Manager</h1>
      <div className="field">
        <label htmlFor="user">Usuário</label>
        <input id="user" value={username} onChange={(e) => setUsername(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="pass">Senha</label>
        <input
          id="pass"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </div>
      {error ? <p className="error">{error}</p> : null}
      <button type="submit">Entrar</button>
    </form>
  );
}

function DashboardScreen() {
  const { data, error } = useResource<Dashboard>(() => api.dashboard());
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Carregando…</p>;
  return (
    <>
      <div className="grid">
        <Metric label="Receita (mês)" value={brl(data.revenue_month)} />
        <Metric label="Despesas (mês)" value={brl(data.expenses_month)} />
        <Metric label="Contribuição (mês)" value={brl(data.contribution_month)} />
        <Metric label="A receber" value={brl(data.outstanding_receivables)} />
      </div>
      <div className="grid" style={{ marginTop: "1rem" }}>
        <div className="card">
          <h2>Ordens por status</h2>
          {Object.entries(data.services_by_status).map(([status, count]) => (
            <div key={status}>
              <span className="badge">{status}</span> {count}
            </div>
          ))}
        </div>
        <div className="card">
          <h2>Melhores clientes</h2>
          {data.top_customers.length === 0 ? <p className="muted">Sem receita ainda.</p> : null}
          {data.top_customers.map((item) => (
            <div key={item.customer_id}>
              {item.name} — <strong>{brl(item.revenue)}</strong>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function VehiclesScreen() {
  const { data, error, reload } = useResource<Vehicle[]>(() => api.vehicles());
  const [form, setForm] = useState({
    kind: "CAR",
    make: "Chevrolet",
    model: "Montana",
    year: "2013",
    fuel_type: "FLEX",
    consumption_km_per_l_min: "6",
    consumption_km_per_l_max: "9",
    fuel_price_per_l: "4.10",
  });
  const [formError, setFormError] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function edit(vehicle: Vehicle) {
    setEditingId(vehicle.id);
    setForm({
      kind: vehicle.kind,
      make: vehicle.make,
      model: vehicle.model,
      year: String(vehicle.year),
      fuel_type: vehicle.fuel_type,
      consumption_km_per_l_min: vehicle.consumption_km_per_l_min,
      consumption_km_per_l_max: vehicle.consumption_km_per_l_max,
      fuel_price_per_l: vehicle.fuel_price_per_l,
    });
  }

  async function remove(id: string) {
    if (!window.confirm("Desativar este veículo?")) return;
    try {
      await api.deleteVehicle(id);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const payload = { ...form, year: Number(form.year) };
      if (editingId) {
        await api.updateVehicle(editingId, payload);
      } else {
        await api.createVehicle(payload);
      }
      setFormError("");
      setEditingId(null);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <div className="card">
        <h2>Frota</h2>
        {error ? <p className="error">{error}</p> : null}
        <table>
          <thead>
            <tr>
              <th>Veículo</th>
              <th>Consumo</th>
              <th>Combustível</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((vehicle) => (
              <tr key={vehicle.id}>
                <td>
                  {vehicle.make} {vehicle.model} ({vehicle.year})
                </td>
                <td>
                  {vehicle.consumption_km_per_l_min}–{vehicle.consumption_km_per_l_max} km/L
                </td>
                <td>{brl(vehicle.fuel_price_per_l)}/L</td>
                <td className="actions">
                  <button className="secondary" onClick={() => edit(vehicle)}>
                    Editar
                  </button>
                  <button className="secondary" onClick={() => void remove(vehicle.id)}>
                    Excluir
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form className="card" onSubmit={submit}>
        <h2>{editingId ? "Editar veículo" : "Novo veículo"}</h2>
        <div className="field">
          <label>Tipo</label>
          <select value={form.kind} onChange={(e) => set("kind", e.target.value)}>
            <option value="CAR">Carro</option>
            <option value="MOTORCYCLE">Moto</option>
          </select>
        </div>
        <div className="row">
          <div className="field">
            <label>Marca</label>
            <input value={form.make} onChange={(e) => set("make", e.target.value)} />
          </div>
          <div className="field">
            <label>Modelo</label>
            <input value={form.model} onChange={(e) => set("model", e.target.value)} />
          </div>
        </div>
        <div className="row">
          <div className="field">
            <label>Ano</label>
            <input type="number" value={form.year} onChange={(e) => set("year", e.target.value)} />
          </div>
          <div className="field">
            <label>Combustível</label>
            <select value={form.fuel_type} onChange={(e) => set("fuel_type", e.target.value)}>
              <option value="FLEX">Flex</option>
              <option value="ETHANOL">Etanol</option>
              <option value="GASOLINE">Gasolina</option>
            </select>
          </div>
        </div>
        <div className="row">
          <div className="field">
            <label>km/L mín.</label>
            <input
              value={form.consumption_km_per_l_min}
              onChange={(e) => set("consumption_km_per_l_min", e.target.value)}
            />
          </div>
          <div className="field">
            <label>km/L máx.</label>
            <input
              value={form.consumption_km_per_l_max}
              onChange={(e) => set("consumption_km_per_l_max", e.target.value)}
            />
          </div>
          <div className="field">
            <label>R$/L</label>
            <input
              value={form.fuel_price_per_l}
              onChange={(e) => set("fuel_price_per_l", e.target.value)}
            />
          </div>
        </div>
        {formError ? <p className="error">{formError}</p> : null}
        <div className="actions">
          <button type="submit">{editingId ? "Atualizar veículo" : "Salvar veículo"}</button>
          {editingId ? (
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setEditingId(null);
                setForm({
                  kind: "CAR",
                  make: "Chevrolet",
                  model: "Montana",
                  year: "2013",
                  fuel_type: "FLEX",
                  consumption_km_per_l_min: "6",
                  consumption_km_per_l_max: "9",
                  fuel_price_per_l: "4.10",
                });
              }}
            >
              Cancelar
            </button>
          ) : null}
        </div>
      </form>
    </div>
  );
}

function CustomersScreen() {
  const { data, error, reload } = useResource<Customer[]>(() => api.customers());
  const [form, setForm] = useState({ name: "", city: "Rio Claro", phone: "", segment: "" });
  const [formError, setFormError] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function edit(customer: Customer) {
    setEditingId(customer.id);
    setForm({
      name: customer.name,
      city: customer.city,
      phone: customer.phone ?? "",
      segment: customer.segment ?? "",
    });
  }

  async function remove(id: string) {
    if (!window.confirm("Desativar este cliente?")) return;
    try {
      await api.deleteCustomer(id);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const payload = {
        name: form.name,
        city: form.city,
        phone: form.phone || null,
        segment: form.segment || null,
      };
      if (editingId) {
        await api.updateCustomer(editingId, payload);
      } else {
        await api.createCustomer(payload);
      }
      setForm({ name: "", city: "Rio Claro", phone: "", segment: "" });
      setFormError("");
      setEditingId(null);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <div className="card">
        <h2>Clientes</h2>
        {error ? <p className="error">{error}</p> : null}
        <table>
          <thead>
            <tr>
              <th>Nome</th>
              <th>Cidade</th>
              <th>Contato</th>
              <th>Segmento</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((customer) => (
              <tr key={customer.id}>
                <td>{customer.name}</td>
                <td>{customer.city}</td>
                <td>{customer.phone ?? "—"}</td>
                <td>{customer.segment ?? "—"}</td>
                <td className="actions">
                  <button className="secondary" onClick={() => edit(customer)}>
                    Editar
                  </button>
                  <button className="secondary" onClick={() => void remove(customer.id)}>
                    Excluir
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form className="card" onSubmit={submit}>
        <h2>{editingId ? "Editar cliente" : "Novo cliente"}</h2>
        <div className="field">
          <label>Nome</label>
          <input required value={form.name} onChange={(e) => set("name", e.target.value)} />
        </div>
        <div className="row">
          <div className="field">
            <label>Cidade</label>
            <input value={form.city} onChange={(e) => set("city", e.target.value)} />
          </div>
          <div className="field">
            <label>Telefone</label>
            <input value={form.phone} onChange={(e) => set("phone", e.target.value)} />
          </div>
        </div>
        <div className="field">
          <label>Segmento</label>
          <input value={form.segment} onChange={(e) => set("segment", e.target.value)} />
        </div>
        {formError ? <p className="error">{formError}</p> : null}
        <div className="actions">
          <button type="submit">{editingId ? "Atualizar cliente" : "Salvar cliente"}</button>
          {editingId ? (
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setEditingId(null);
                setForm({ name: "", city: "Rio Claro", phone: "", segment: "" });
              }}
            >
              Cancelar
            </button>
          ) : null}
        </div>
      </form>
    </div>
  );
}

function QuotationScreen() {
  const vehicles = useResource<Vehicle[]>(() => api.vehicles());
  const customers = useResource<Customer[]>(() => api.customers());
  const [form, setForm] = useState({
    customer_id: "",
    vehicle_id: "",
    origin: "Rio Claro",
    destination: "Piracicaba",
    distance_km: "45",
    return_distance_km: "45",
    tolls: "0",
  });
  const [result, setResult] = useState<Quotation | null>(null);
  const [route, setRoute] = useState<RouteQuote | null>(null);
  const [routeText, setRouteText] = useState("");
  const [formError, setFormError] = useState("");

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function routeSummary(): string {
    const vehicle = (vehicles.data ?? []).find((item) => item.id === form.vehicle_id);
    const lines = [
      `Origem: ${form.origin}`,
      `Destino: ${form.destination}`,
      "Ida e volta: sim",
    ];
    if (vehicle) {
      const average =
        (Number(vehicle.consumption_km_per_l_min) +
          Number(vehicle.consumption_km_per_l_max)) /
        2;
      lines.push(
        `Veiculo: ${vehicle.make} ${vehicle.model} (${vehicle.kind === "CAR" ? "carro" : "moto"})`,
        `Consumo medio: ${average.toFixed(2)} km/L`,
        `Combustivel: ${brl(vehicle.fuel_price_per_l)}/L`,
      );
    }
    return lines.join("\n");
  }

  function generateRoute() {
    const summary = routeSummary();
    setRouteText(summary);
    void navigator.clipboard?.writeText(summary).catch(() => undefined);
    window.open("https://qualp.com.br", "_blank", "noopener");
  }

  const mapsUrl =
    "https://www.google.com/maps/dir/?api=1" +
    `&origin=${encodeURIComponent(form.origin)}` +
    `&destination=${encodeURIComponent(form.destination)}` +
    "&travelmode=driving";

  async function calculateRoute() {
    try {
      const quote = await api.routeQuote({
        origin: form.origin,
        destination: form.destination,
        vehicle_id: form.vehicle_id,
        round_trip: true,
      });
      setRoute(quote);
      if (quote.source === "qualp") {
        setForm((current) => ({
          ...current,
          distance_km: quote.distance_km ?? current.distance_km,
          return_distance_km: quote.return_distance_km ?? current.return_distance_km,
          tolls: quote.tolls ?? current.tolls,
        }));
      }
    } catch (err) {
      setRoute(null);
      setFormError((err as Error).message);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const quotation = await api.createQuotation(form);
      setResult(quotation);
      setFormError("");
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <form className="card" onSubmit={submit}>
        <h2>Nova cotação</h2>
        <div className="field">
          <label>Cliente</label>
          <select required value={form.customer_id} onChange={(e) => set("customer_id", e.target.value)}>
            <option value="">Selecione…</option>
            {(customers.data ?? []).map((customer) => (
              <option key={customer.id} value={customer.id}>
                {customer.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Veículo</label>
          <select required value={form.vehicle_id} onChange={(e) => set("vehicle_id", e.target.value)}>
            <option value="">Selecione…</option>
            {(vehicles.data ?? []).map((vehicle) => (
              <option key={vehicle.id} value={vehicle.id}>
                {vehicle.make} {vehicle.model}
              </option>
            ))}
          </select>
        </div>
        <div className="row">
          <div className="field">
            <label>Origem</label>
            <input value={form.origin} onChange={(e) => set("origin", e.target.value)} />
          </div>
          <div className="field">
            <label>Destino</label>
            <input value={form.destination} onChange={(e) => set("destination", e.target.value)} />
          </div>
        </div>
        <div className="row">
          <div className="field">
            <label>Distância (km)</label>
            <input value={form.distance_km} onChange={(e) => set("distance_km", e.target.value)} />
          </div>
          <div className="field">
            <label>Retorno (km)</label>
            <input
              value={form.return_distance_km}
              onChange={(e) => set("return_distance_km", e.target.value)}
            />
          </div>
          <div className="field">
            <label>Pedágio (R$)</label>
            <input value={form.tolls} onChange={(e) => set("tolls", e.target.value)} />
          </div>
        </div>
        <div className="actions" style={{ marginBottom: "0.6rem" }}>
          <button
            type="button"
            disabled={!form.vehicle_id || !form.origin || !form.destination}
            onClick={generateRoute}
          >
            Gerar Rota
          </button>
          <a href={mapsUrl} target="_blank" rel="noreferrer">
            <button type="button" className="secondary">
              Abrir no Google Maps
            </button>
          </a>
          <button
            type="button"
            className="secondary"
            disabled={!form.vehicle_id || !form.origin || !form.destination}
            onClick={() => void calculateRoute()}
          >
            Consultar API Qualp
          </button>
        </div>
        {routeText ? (
          <>
            <p className="muted">
              Dados copiados para a área de transferência. Cole na Qualp aberta e clique em
              calcular:
            </p>
            <textarea readOnly rows={6} value={routeText} />
          </>
        ) : null}
        {route ? (
          <p className={route.source === "qualp" ? "muted" : "error"}>
            {route.source === "qualp"
              ? `Rota: ${route.distance_km} km ida + ${route.return_distance_km} km volta · pedágios ${brl(route.tolls ?? 0)} · ${route.duration_min ?? "?"} min`
              : route.message}
          </p>
        ) : null}
        {formError ? <p className="error">{formError}</p> : null}
        <button type="submit">Calcular cotação</button>
      </form>
      <div className="card">
        <h2>Resultado</h2>
        {result ? (
          <>
            <div className="metric">{brl(result.price)}</div>
            <p className="muted">Custo operacional estimado: {brl(result.cost_estimate)}</p>
            <p className="muted">Status: {result.status}</p>
            {result.breakdown ? (
              <table style={{ marginTop: "0.6rem" }}>
                <tbody>
                  <tr>
                    <td>Combustível</td>
                    <td>{brl(result.breakdown.fuel_cost)}</td>
                  </tr>
                  <tr>
                    <td>Pedágio</td>
                    <td>{brl(result.breakdown.toll_cost)}</td>
                  </tr>
                  <tr>
                    <td>Reserva manutenção</td>
                    <td>{brl(result.breakdown.maintenance_reserve)}</td>
                  </tr>
                  <tr>
                    <td>Reserva pneus</td>
                    <td>{brl(result.breakdown.tire_reserve)}</td>
                  </tr>
                  <tr>
                    <td>Reserva depreciação</td>
                    <td>{brl(result.breakdown.depreciation_reserve)}</td>
                  </tr>
                  <tr>
                    <td>
                      <strong>Custo operacional</strong>
                    </td>
                    <td>
                      <strong>{brl(result.breakdown.total_operational_cost)}</strong>
                    </td>
                  </tr>
                  <tr>
                    <td>Preço mínimo</td>
                    <td>{brl(result.breakdown.minimum_price)}</td>
                  </tr>
                  <tr>
                    <td>Preço premium</td>
                    <td>{brl(result.breakdown.premium_price)}</td>
                  </tr>
                  <tr>
                    <td>Margem esperada</td>
                    <td>
                      {(Number(result.breakdown.expected_margin) * 100).toFixed(2)}%
                    </td>
                  </tr>
                </tbody>
              </table>
            ) : null}
          </>
        ) : (
          <p className="muted">Preencha o formulário para calcular preço mínimo e recomendado.</p>
        )}
      </div>
    </div>
  );
}

function OrdersScreen() {
  const { data, error, reload } = useResource<ServiceOrder[]>(() => api.orders());
  const [selected, setSelected] = useState<ServiceOrder | null>(null);
  const [proof, setProof] = useState("Canhoto assinado");
  const [expense, setExpense] = useState({ category: "FUEL", amount: "", note: "" });
  const [payment, setPayment] = useState({ amount: "", method: "PIX" });
  const [actionError, setActionError] = useState("");

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      setActionError("");
      reload();
    } catch (err) {
      setActionError((err as Error).message);
    }
  }

  function nowIso(): string {
    return new Date().toISOString();
  }

  return (
    <div className="grid">
      <div className="card">
        <h2>Ordens de serviço</h2>
        {error ? <p className="error">{error}</p> : null}
        <table>
          <thead>
            <tr>
              <th>Status</th>
              <th>Preço</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((order) => (
              <tr key={order.id}>
                <td>
                  <span className="badge">{order.status}</span>
                </td>
                <td>{brl(order.price)}</td>
                <td>
                  <button className="secondary" onClick={() => setSelected(order)}>
                    Abrir
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selected ? (
        <div className="card">
          <h2>OS {selected.id.slice(0, 8)}</h2>
          <p className="muted">
            Status: <span className="badge">{selected.status}</span> · Preço {brl(selected.price)}
          </p>
          <div className="actions" style={{ marginBottom: "0.8rem" }}>
            {(NEXT_ACTIONS[selected.status] ?? []).map((action) =>
              action === "deliver" ? null : (
                <button
                  key={action}
                  className="secondary"
                  onClick={() => run(() => api.transition(selected.id, action))}
                >
                  {ACTION_LABELS[action]}
                </button>
              ),
            )}
          </div>
          {selected.status === "PICKED_UP" ? (
            <div className="row">
              <div className="field">
                <label>Comprovante de entrega</label>
                <input value={proof} onChange={(e) => setProof(e.target.value)} />
              </div>
              <button onClick={() => run(() => api.deliver(selected.id, proof))}>Entregar</button>
            </div>
          ) : null}
          <div className="row" style={{ marginTop: "0.6rem" }}>
            <div className="field">
              <label>Despesa</label>
              <select
                value={expense.category}
                onChange={(e) => setExpense({ ...expense, category: e.target.value })}
              >
                {["FUEL", "TOLL", "MAINTENANCE", "TIRES", "PARKING", "FOOD", "OTHER"].map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Valor</label>
              <input
                value={expense.amount}
                onChange={(e) => setExpense({ ...expense, amount: e.target.value })}
              />
            </div>
            <button
              className="secondary"
              onClick={() =>
                run(() =>
                  api.addExpense(selected.id, {
                    category: expense.category,
                    amount: expense.amount,
                    paid_at: nowIso(),
                    note: expense.note || null,
                  }),
                )
              }
            >
              Lançar despesa
            </button>
          </div>
          <div className="row" style={{ marginTop: "0.6rem" }}>
            <div className="field">
              <label>Pagamento</label>
              <select
                value={payment.method}
                onChange={(e) => setPayment({ ...payment, method: e.target.value })}
              >
                {["PIX", "CASH", "CARD", "TRANSFER"].map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Valor</label>
              <input
                value={payment.amount}
                onChange={(e) => setPayment({ ...payment, amount: e.target.value })}
              />
            </div>
            <button
              className="secondary"
              onClick={() =>
                run(() =>
                  api.addPayment(selected.id, {
                    amount: payment.amount,
                    method: payment.method,
                    received_at: nowIso(),
                  }),
                )
              }
            >
              Registrar pagamento
            </button>
          </div>
          {actionError ? <p className="error">{actionError}</p> : null}
          <PaymentsList orderId={selected.id} />
        </div>
      ) : null}
    </div>
  );
}

function FinanceScreen() {
  const { data, error } = useResource<Dashboard>(() => api.dashboard());
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Carregando…</p>;
  return (
    <>
      <div className="grid">
        <Metric label="Receita total" value={brl(data.revenue_total)} />
        <Metric label="Despesas totais" value={brl(data.expenses_total)} />
        <Metric label="Contribuição total" value={brl(data.contribution_total)} />
        <Metric label="A receber" value={brl(data.outstanding_receivables)} />
      </div>
      <div className="card" style={{ marginTop: "1rem" }}>
        <h2>Contribuição por mês</h2>
        <p>
          Receita: <strong>{brl(data.revenue_month)}</strong> · Despesas:{" "}
          <strong>{brl(data.expenses_month)}</strong> · Contribuição:{" "}
          <strong>{brl(data.contribution_month)}</strong>
        </p>
      </div>
    </>
  );
}

function LeadsScreen() {
  const { data, error, reload } = useResource<Lead[]>(() => api.leads());
  const [form, setForm] = useState({
    company_name: "",
    segment: "Concessionaria",
    city: "Rio Claro",
    phone: "",
    estimated_monthly_revenue: "0",
    service_frequency: "WEEKLY",
  });
  const [formError, setFormError] = useState("");
  const [outreach, setOutreach] = useState<OutreachSuggestion | null>(null);

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      setFormError("");
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    await run(() =>
      api.createLead({
        company_name: form.company_name,
        segment: form.segment,
        city: form.city,
        phone: form.phone || null,
        estimated_monthly_revenue: form.estimated_monthly_revenue,
        service_frequency: form.service_frequency,
      }),
    );
  }

  return (
    <div className="grid">
      <div className="card">
        <h2>Pipeline de leads</h2>
        {error ? <p className="error">{error}</p> : null}
        <table>
          <thead>
            <tr>
              <th>Empresa</th>
              <th>Estágio</th>
              <th>Score</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((lead) => (
              <tr key={lead.id}>
                <td>{lead.company_name}</td>
                <td>
                  <span className="badge">{lead.stage}</span>
                </td>
                <td>{lead.score}</td>
                <td className="actions">
                  <button
                    className="secondary"
                    onClick={() => run(() => api.setLeadStage(lead.id, "QUALIFIED"))}
                  >
                    Qualificar
                  </button>
                  <button className="secondary" onClick={() => run(() => api.convertLead(lead.id))}>
                    Converter
                  </button>
                  <button
                    className="secondary"
                    onClick={() => void api.leadOutreach(lead.id).then(setOutreach)}
                  >
                    Abordagem
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {outreach ? (
          <div style={{ marginTop: "0.8rem" }}>
            <h2>Mensagem sugerida ({outreach.source})</h2>
            <p>{outreach.message}</p>
          </div>
        ) : null}
      </div>
      <form className="card" onSubmit={submit}>
        <h2>Novo lead</h2>
        <div className="field">
          <label>Empresa</label>
          <input
            required
            value={form.company_name}
            onChange={(e) => set("company_name", e.target.value)}
          />
        </div>
        <div className="row">
          <div className="field">
            <label>Segmento</label>
            <input value={form.segment} onChange={(e) => set("segment", e.target.value)} />
          </div>
          <div className="field">
            <label>Cidade</label>
            <input value={form.city} onChange={(e) => set("city", e.target.value)} />
          </div>
        </div>
        <div className="row">
          <div className="field">
            <label>Receita mensal estimada</label>
            <input
              value={form.estimated_monthly_revenue}
              onChange={(e) => set("estimated_monthly_revenue", e.target.value)}
            />
          </div>
          <div className="field">
            <label>Frequência</label>
            <select
              value={form.service_frequency}
              onChange={(e) => set("service_frequency", e.target.value)}
            >
              {["DAILY", "WEEKLY", "MONTHLY", "OCCASIONAL"].map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </div>
        </div>
        {formError ? <p className="error">{formError}</p> : null}
        <button type="submit">Salvar lead</button>
      </form>
    </div>
  );
}

function VehicleOps({ vehicleId }: { vehicleId: string }) {
  const alerts = useResource<MaintenanceAlert[]>(() => api.alerts(vehicleId));
  const consumption = useResource<Consumption>(() => api.consumption(vehicleId));
  const [fuel, setFuel] = useState({
    odometer_km: "",
    liters: "",
    price_per_liter: "",
    full_tank: true,
  });
  const [maint, setMaint] = useState({
    kind: "OIL",
    odometer_km: "",
    cost: "",
    workshop: "",
  });
  const [opsError, setOpsError] = useState("");

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      setOpsError("");
      alerts.reload();
      consumption.reload();
    } catch (err) {
      setOpsError((err as Error).message);
    }
  }

  function nowIso(): string {
    return new Date().toISOString();
  }

  return (
    <>
      <div className="grid" style={{ marginTop: "0.8rem" }}>
        <div className="card">
          <h2>Consumo calibrado</h2>
          <div className="metric">
            {consumption.data?.calibrated_km_per_l
              ? `${consumption.data.calibrated_km_per_l} km/L`
              : "Sem amostras"}
          </div>
          <p className="muted">
            Baseline: {consumption.data?.baseline_min ?? "?"}–{consumption.data?.baseline_max ?? "?"}{" "}
            km/L · amostras: {consumption.data?.samples ?? 0}
          </p>
          <div className="row">
            <div className="field">
              <label>Odômetro (km)</label>
              <input
                value={fuel.odometer_km}
                onChange={(e) => setFuel({ ...fuel, odometer_km: e.target.value })}
              />
            </div>
            <div className="field">
              <label>Litros</label>
              <input value={fuel.liters} onChange={(e) => setFuel({ ...fuel, liters: e.target.value })} />
            </div>
            <div className="field">
              <label>R$/L</label>
              <input
                value={fuel.price_per_liter}
                onChange={(e) => setFuel({ ...fuel, price_per_liter: e.target.value })}
              />
            </div>
          </div>
          <label style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
            <input
              type="checkbox"
              checked={fuel.full_tank}
              onChange={(e) => setFuel({ ...fuel, full_tank: e.target.checked })}
              style={{ width: "auto" }}
            />
            Tanque cheio
          </label>
          <button
            style={{ marginTop: "0.5rem" }}
            onClick={() =>
              run(() =>
                api.addFuel(vehicleId, {
                  odometer_km: fuel.odometer_km,
                  liters: fuel.liters,
                  price_per_liter: fuel.price_per_liter,
                  fueled_at: nowIso(),
                  full_tank: fuel.full_tank,
                }),
              )
            }
          >
            Registrar abastecimento
          </button>
        </div>
        <div className="card">
          <h2>Manutenção</h2>
          <div className="row">
            <div className="field">
              <label>Item</label>
              <select value={maint.kind} onChange={(e) => setMaint({ ...maint, kind: e.target.value })}>
                {["OIL", "FILTER", "TIRES", "BRAKES", "BATTERY", "INSPECTION", "OTHER"].map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Odômetro</label>
              <input
                value={maint.odometer_km}
                onChange={(e) => setMaint({ ...maint, odometer_km: e.target.value })}
              />
            </div>
            <div className="field">
              <label>Custo</label>
              <input value={maint.cost} onChange={(e) => setMaint({ ...maint, cost: e.target.value })} />
            </div>
          </div>
          <button
            className="secondary"
            style={{ marginTop: "0.5rem" }}
            onClick={() =>
              run(() =>
                api.addMaintenance(vehicleId, {
                  kind: maint.kind,
                  odometer_km: maint.odometer_km,
                  cost: maint.cost,
                  performed_at: nowIso(),
                  workshop: maint.workshop || null,
                }),
              )
            }
          >
            Registrar manutenção
          </button>
          <h2 style={{ marginTop: "0.8rem" }}>Alertas</h2>
          <table>
            <tbody>
              {(alerts.data ?? []).map((alert) => (
                <tr key={alert.kind}>
                  <td>{alert.kind}</td>
                  <td>
                    <span className="badge">{alert.status}</span>
                  </td>
                  <td className="muted">
                    {alert.remaining_km !== null ? `${alert.remaining_km} km` : "sem registro"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {opsError ? <p className="error">{opsError}</p> : null}
    </>
  );
}

function FleetOpsScreen() {
  const vehicles = useResource<Vehicle[]>(() => api.vehicles());
  const [vehicleId, setVehicleId] = useState("");
  const selected = vehicleId || vehicles.data?.[0]?.id || "";

  return (
    <div className="card">
      <h2>Operações de frota</h2>
      <div className="field">
        <label>Veículo</label>
        <select value={selected} onChange={(e) => setVehicleId(e.target.value)}>
          {(vehicles.data ?? []).map((vehicle) => (
            <option key={vehicle.id} value={vehicle.id}>
              {vehicle.make} {vehicle.model}
            </option>
          ))}
        </select>
      </div>
      {selected ? <VehicleOps key={selected} vehicleId={selected} /> : <p className="muted">Cadastre um veículo.</p>}
    </div>
  );
}

function AssistantScreen() {
  const [question, setQuestion] = useState("Quanto ganhei este mês?");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      setAnswer(await api.ask(question));
      setError("");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <form className="card" onSubmit={submit}>
        <h2>Assistente do negócio</h2>
        <div className="field">
          <label>Pergunta</label>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        {error ? <p className="error">{error}</p> : null}
        <button type="submit">Perguntar</button>
      </form>
      <div className="card">
        <h2>Resposta</h2>
        {answer ? (
          <>
            <p>{answer.answer}</p>
            <p className="muted">
              fonte: {answer.source}
              {answer.model ? ` · modelo: ${answer.model}` : ""}
            </p>
          </>
        ) : (
          <p className="muted">Pergunte sobre receita, veículos, ordens ou leads.</p>
        )}
      </div>
    </div>
  );
}

function QualpScreen() {
  return (
    <div className="card" style={{ padding: 0, overflow: "hidden" }}>
      <iframe
        title="Qualp"
        src="https://qualp.com.br"
        style={{ width: "100%", height: "78vh", border: 0, display: "block" }}
      />
      <p className="muted" style={{ padding: "0.5rem 1rem" }}>
        Se o site não carregar dentro do app,{" "}
        <a href="https://qualp.com.br" target="_blank" rel="noreferrer">
          abra a Qualp em nova aba
        </a>
        .
      </p>
    </div>
  );
}

function ProfitTable({
  title,
  rows,
}: {
  title: string;
  rows: { label: string; revenue: string; expenses: string; contribution: string }[];
}) {
  return (
    <div className="card">
      <h2>{title}</h2>
      {rows.length === 0 ? <p className="muted">Sem dados ainda.</p> : null}
      <table>
        <thead>
          <tr>
            <th>Item</th>
            <th>Receita</th>
            <th>Despesas</th>
            <th>Contribuição</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <td>{row.label}</td>
              <td>{brl(row.revenue)}</td>
              <td>{brl(row.expenses)}</td>
              <td>{brl(row.contribution)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function IntelligenceScreen() {
  const overview = useResource<IntelligenceOverview>(() => api.intelligence());
  const retention = useResource<RetentionReport>(() => api.retention());
  const reports = useResource<ReportInfo[]>(() => api.reports());
  const error = overview.error || retention.error || reports.error;
  if (error) return <p className="error">{error}</p>;
  return (
    <>
      <div className="grid">
        <Metric label="Ticket médio" value={brl(overview.data?.average_ticket ?? "0")} />
        <Metric
          label="Conversão de leads"
          value={`${(Number(overview.data?.lead_conversion_rate ?? 0) * 100).toFixed(0)}%`}
        />
        <Metric
          label="Clientes inativos"
          value={String(retention.data?.inactive_customers.length ?? 0)}
          hint="Sem serviço há 45+ dias"
        />
        <Metric
          label="OS a receber"
          value={String(retention.data?.overdue_receivables.length ?? 0)}
        />
      </div>
      <div className="grid" style={{ marginTop: "1rem" }}>
        <div className="card">
          <h2>Insights</h2>
          {(overview.data?.insights ?? []).map((insight) => (
            <div key={insight.code} style={{ marginBottom: "0.5rem" }}>
              <span className="badge">{insight.severity}</span>{" "}
              <strong>{insight.title}</strong>
              <div className="muted">
                {insight.detail} (amostras: {insight.samples})
              </div>
            </div>
          ))}
        </div>
        <div className="card">
          <h2>Retenção</h2>
          {(retention.data?.inactive_customers ?? []).map((item) => (
            <div key={item.customer_id}>
              {item.name} — {item.days_inactive} dias sem serviço
            </div>
          ))}
          {(retention.data?.pending_feedback ?? []).length > 0 ? (
            <p className="muted">
              {retention.data?.pending_feedback.length} OS sem feedback
            </p>
          ) : null}
          {(retention.data?.inactive_customers ?? []).length === 0 ? (
            <p className="muted">Nenhum cliente inativo.</p>
          ) : null}
        </div>
        <div className="card">
          <h2>Relatórios</h2>
          {(reports.data ?? []).map((report) => (
            <div key={report.name} style={{ marginBottom: "0.4rem" }}>
              {report.title}:{" "}
              {report.formats.map((format) => (
                <a
                  key={format}
                  href={`/api/reports/${report.name}.${format}`}
                  style={{ marginRight: "0.5rem" }}
                >
                  {format.toUpperCase()}
                </a>
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="grid" style={{ marginTop: "1rem" }}>
        <ProfitTable title="Rentabilidade por cliente" rows={overview.data?.by_customer ?? []} />
        <ProfitTable title="Rentabilidade por veículo" rows={overview.data?.by_vehicle ?? []} />
        <ProfitTable title="Rentabilidade por rota" rows={overview.data?.by_route ?? []} />
      </div>
      <div className="card" style={{ marginTop: "1rem" }}>
        <h2>Evolução mensal</h2>
        <table>
          <thead>
            <tr>
              <th>Mês</th>
              <th>Receita</th>
              <th>Despesas</th>
              <th>Contribuição</th>
            </tr>
          </thead>
          <tbody>
            {(overview.data?.revenue_evolution ?? []).map((row) => (
              <tr key={row.month}>
                <td>{row.month}</td>
                <td>{brl(row.revenue)}</td>
                <td>{brl(row.expenses)}</td>
                <td>{brl(row.contribution)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function ContractsScreen() {
  const contracts = useResource<Contract[]>(() => api.contracts());
  const radar = useResource<ContractRadar>(() => api.contractRadar());
  const customers = useResource<Customer[]>(() => api.customers());
  const vehicles = useResource<Vehicle[]>(() => api.vehicles());
  const [form, setForm] = useState({
    customer_id: "",
    vehicle_id: "",
    title: "",
    monthly_value: "",
    frequency: "MONTHLY",
    origin: "Rio Claro",
    destination: "",
    distance_km: "",
    return_distance_km: "0",
  });
  const [formError, setFormError] = useState("");

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api.createContract({
        ...form,
        start_date: new Date().toISOString().slice(0, 10),
      });
      setFormError("");
      contracts.reload();
      radar.reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  async function generate(id: string) {
    try {
      await api.generateContractOrder(id);
      setFormError("");
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <div className="card">
        <h2>Contratos ativos</h2>
        {contracts.error ? <p className="error">{contracts.error}</p> : null}
        <table>
          <thead>
            <tr>
              <th>Contrato</th>
              <th>Valor mensal</th>
              <th>Frequência</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(contracts.data ?? []).map((contract) => (
              <tr key={contract.id}>
                <td>{contract.title}</td>
                <td>{brl(contract.monthly_value)}</td>
                <td>{contract.frequency}</td>
                <td>
                  <button className="secondary" onClick={() => void generate(contract.id)}>
                    Gerar OS
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {formError ? <p className="error">{formError}</p> : null}
      </div>
      <div className="card">
        <h2>Radar de oportunidades</h2>
        {(radar.data?.candidates ?? []).length === 0 ? (
          <p className="muted">Nenhum cliente recorrente sem contrato.</p>
        ) : null}
        {(radar.data?.candidates ?? []).map((candidate) => (
          <div key={candidate.customer_id}>
            {candidate.name} — {candidate.orders_count} serviços ·{" "}
            {brl(candidate.total_revenue)}
          </div>
        ))}
      </div>
      <form className="card" onSubmit={submit}>
        <h2>Novo contrato</h2>
        <div className="field">
          <label>Cliente</label>
          <select required value={form.customer_id} onChange={(e) => set("customer_id", e.target.value)}>
            <option value="">Selecione…</option>
            {(customers.data ?? []).map((customer) => (
              <option key={customer.id} value={customer.id}>
                {customer.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Veículo</label>
          <select required value={form.vehicle_id} onChange={(e) => set("vehicle_id", e.target.value)}>
            <option value="">Selecione…</option>
            {(vehicles.data ?? []).map((vehicle) => (
              <option key={vehicle.id} value={vehicle.id}>
                {vehicle.make} {vehicle.model}
              </option>
            ))}
          </select>
        </div>
        <div className="row">
          <div className="field">
            <label>Título</label>
            <input required value={form.title} onChange={(e) => set("title", e.target.value)} />
          </div>
          <div className="field">
            <label>Valor mensal</label>
            <input
              required
              value={form.monthly_value}
              onChange={(e) => set("monthly_value", e.target.value)}
            />
          </div>
        </div>
        <div className="row">
          <div className="field">
            <label>Destino</label>
            <input value={form.destination} onChange={(e) => set("destination", e.target.value)} />
          </div>
          <div className="field">
            <label>Distância (km)</label>
            <input value={form.distance_km} onChange={(e) => set("distance_km", e.target.value)} />
          </div>
          <div className="field">
            <label>Retorno (km)</label>
            <input
              value={form.return_distance_km}
              onChange={(e) => set("return_distance_km", e.target.value)}
            />
          </div>
        </div>
        <button type="submit">Salvar contrato</button>
      </form>
    </div>
  );
}

function MarketingScreen() {
  const catalog = useResource<MarketingCatalog>(() => api.marketingCatalog());
  const analytics = useResource<MarketingAnalytics>(() => api.marketingAnalytics());
  const [segment, setSegment] = useState("Concessionaria");
  const [company, setCompany] = useState("");
  const [message, setMessage] = useState<MarketingMessage | null>(null);
  const [error, setError] = useState("");

  async function generate() {
    try {
      setMessage(await api.marketingMessage(segment, company));
      setError("");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <>
      <div className="grid">
        <Metric
          label="Visitas da landing"
          value={String(analytics.data?.landing_views ?? 0)}
        />
        <Metric label="Leads captados" value={String(analytics.data?.leads_total ?? 0)} />
        <Metric label="Indicações" value={String(analytics.data?.referrals ?? 0)} />
        <Metric
          label="Serviços no catálogo"
          value={String(catalog.data?.services.length ?? 0)}
        />
      </div>
      <div className="grid" style={{ marginTop: "1rem" }}>
        <div className="card">
          <h2>Materiais comerciais</h2>
          <div className="row">
            <div className="field">
              <label>Segmento</label>
              <input value={segment} onChange={(e) => setSegment(e.target.value)} />
            </div>
            <div className="field">
              <label>Empresa (opcional)</label>
              <input value={company} onChange={(e) => setCompany(e.target.value)} />
            </div>
            <button onClick={() => void generate()}>Gerar mensagem</button>
          </div>
          {error ? <p className="error">{error}</p> : null}
          {message ? (
            <>
              <p style={{ whiteSpace: "pre-wrap" }}>{message.message}</p>
              <p className="muted">fonte: {message.source}</p>
            </>
          ) : null}
          <p>
            <a href="/api/marketing/flyer.pdf">Baixar one-pager PDF</a> ·{" "}
            <a href="/site" target="_blank" rel="noreferrer">
              Abrir landing page
            </a>
          </p>
        </div>
        <div className="card">
          <h2>Conversão por origem</h2>
          <table>
            <thead>
              <tr>
                <th>Origem</th>
                <th>Leads</th>
                <th>Ganhos</th>
                <th>Conversão</th>
              </tr>
            </thead>
            <tbody>
              {(analytics.data?.by_source ?? []).map((row) => (
                <tr key={row.source}>
                  <td>{row.source}</td>
                  <td>{row.leads}</td>
                  <td>{row.won}</td>
                  <td>{(Number(row.conversion_rate) * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="card">
          <h2>Catálogo</h2>
          <p className="muted">{(catalog.data?.cities ?? []).join(" · ")}</p>
          {(catalog.data?.services ?? []).map((service) => (
            <div key={service.code} style={{ marginBottom: "0.4rem" }}>
              <strong>{service.title}</strong>
              <div className="muted">{service.description}</div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function PaymentsList({ orderId }: { orderId: string }) {
  const { data, error } = useResource<Payment[]>(() => api.payments(orderId));
  if (error) return <p className="error">{error}</p>;
  if (!data || data.length === 0) return null;
  return (
    <table style={{ marginTop: "0.5rem" }}>
      <thead>
        <tr>
          <th>Pagamento</th>
          <th>Valor</th>
          <th>Método</th>
          <th>Recibo</th>
        </tr>
      </thead>
      <tbody>
        {data.map((payment) => (
          <tr key={payment.id}>
            <td>{new Date(payment.received_at).toLocaleDateString("pt-BR")}</td>
            <td>{brl(payment.amount)}</td>
            <td>{payment.method}</td>
            <td>
              <a href={`/api/payments/${payment.id}/receipt.pdf`}>PDF</a>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function DadosScreen() {
  const [entity, setEntity] = useState("customers");
  const [csvText, setCsvText] = useState("");
  const [fileName, setFileName] = useState("");
  const [report, setReport] = useState<ImportReport | null>(null);
  const [error, setError] = useState("");

  async function onFile(file: File | undefined) {
    if (!file) return;
    setFileName(file.name);
    setCsvText(await file.text());
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      setReport(await api.importCsv(entity, csvText));
      setError("");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="grid">
      <form className="card" onSubmit={submit}>
        <h2>Importar CSV</h2>
        <div className="field">
          <label>Entidade</label>
          <select value={entity} onChange={(e) => setEntity(e.target.value)}>
            <option value="customers">Clientes</option>
            <option value="leads">Leads</option>
          </select>
        </div>
        <div className="field">
          <label>Arquivo CSV</label>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => void onFile(e.target.files?.[0])}
            style={{ width: "auto" }}
          />
          {fileName ? <p className="muted">{fileName}</p> : null}
        </div>
        <div className="field">
          <label>Ou cole o conteúdo</label>
          <textarea rows={5} value={csvText} onChange={(e) => setCsvText(e.target.value)} />
        </div>
        {error ? <p className="error">{error}</p> : null}
        <div className="actions">
          <button type="submit" disabled={!csvText}>
            Importar
          </button>
          <a href={`/api/import/template.csv?entity=${entity}`}>Baixar modelo</a>
        </div>
      </form>
      <div className="card">
        <h2>Resultado</h2>
        {report ? (
          <>
            <div className="grid">
              <Metric label="Total" value={String(report.total)} />
              <Metric label="Criados" value={String(report.created)} />
              <Metric label="Ignorados" value={String(report.skipped)} />
              <Metric label="Falhas" value={String(report.failed)} />
            </div>
            {report.errors.length > 0 ? (
              <table style={{ marginTop: "0.6rem" }}>
                <thead>
                  <tr>
                    <th>Linha</th>
                    <th>Campo</th>
                    <th>Erro</th>
                  </tr>
                </thead>
                <tbody>
                  {report.errors.map((err, index) => (
                    <tr key={index}>
                      <td>{err.line}</td>
                      <td>{err.field ?? "—"}</td>
                      <td>{err.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
          </>
        ) : (
          <p className="muted">Importe um arquivo para ver o relatório.</p>
        )}
      </div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState<string | null | undefined>(undefined);
  const [tab, setTab] = useState<Tab>("dashboard");

  useEffect(() => {
    api
      .me()
      .then((me) => setUser(me.username))
      .catch(() => setUser(null));
  }, []);

  if (user === undefined) {
    return (
      <main>
        <p className="muted">Carregando…</p>
      </main>
    );
  }
  if (user === null) {
    return <Login onLogin={setUser} />;
  }

  return (
    <>
      <header className="app">
        <h1>Montana Freight Manager</h1>
        <div className="actions">
          <span>{user}</span>
          <button className="secondary" onClick={() => void api.logout().then(() => setUser(null))}>
            Sair
          </button>
        </div>
      </header>
      <nav className="tabs">
        {TABS.map((item) => (
          <button
            key={item}
            className={tab === item ? "active" : ""}
            onClick={() => setTab(item)}
          >
            {LABELS[item]}
          </button>
        ))}
      </nav>
      <main>
        {tab === "dashboard" && <DashboardScreen />}
        {tab === "vehicles" && <VehiclesScreen />}
        {tab === "customers" && <CustomersScreen />}
        {tab === "quotation" && <QuotationScreen />}
        {tab === "orders" && <OrdersScreen />}
        {tab === "finance" && <FinanceScreen />}
        {tab === "leads" && <LeadsScreen />}
        {tab === "frota" && <FleetOpsScreen />}
        {tab === "assistente" && <AssistantScreen />}
        {tab === "contratos" && <ContractsScreen />}
        {tab === "inteligencia" && <IntelligenceScreen />}
        {tab === "marketing" && <MarketingScreen />}
        {tab === "dados" && <DadosScreen />}
        {tab === "qualp" && <QualpScreen />}
      </main>
    </>
  );
}
