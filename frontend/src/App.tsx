import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, brl } from "./api";
import type { Customer, Dashboard, Quotation, ServiceOrder, Vehicle } from "./types";

const TABS = ["dashboard", "vehicles", "customers", "quotation", "orders", "finance"] as const;
type Tab = (typeof TABS)[number];

const LABELS: Record<Tab, string> = {
  dashboard: "Painel",
  vehicles: "Veículos",
  customers: "Clientes",
  quotation: "Cotação",
  orders: "Ordens",
  finance: "Financeiro",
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

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api.createVehicle({ ...form, year: Number(form.year) });
      setFormError("");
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form className="card" onSubmit={submit}>
        <h2>Novo veículo</h2>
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
            <input value={form.year} onChange={(e) => set("year", e.target.value)} />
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
        <button type="submit">Salvar veículo</button>
      </form>
    </div>
  );
}

function CustomersScreen() {
  const { data, error, reload } = useResource<Customer[]>(() => api.customers());
  const [form, setForm] = useState({ name: "", city: "Rio Claro", phone: "", segment: "" });
  const [formError, setFormError] = useState("");

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await api.createCustomer({
        name: form.name,
        city: form.city,
        phone: form.phone || null,
        segment: form.segment || null,
      });
      setForm({ name: "", city: "Rio Claro", phone: "", segment: "" });
      setFormError("");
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
            </tr>
          </thead>
          <tbody>
            {(data ?? []).map((customer) => (
              <tr key={customer.id}>
                <td>{customer.name}</td>
                <td>{customer.city}</td>
                <td>{customer.phone ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form className="card" onSubmit={submit}>
        <h2>Novo cliente</h2>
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
        <button type="submit">Salvar cliente</button>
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
  });
  const [result, setResult] = useState<Quotation | null>(null);
  const [formError, setFormError] = useState("");

  function set(field: string, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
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
        </div>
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
      </main>
    </>
  );
}
