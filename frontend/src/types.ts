export interface Vehicle {
  id: string;
  kind: string;
  make: string;
  model: string;
  year: number;
  fuel_type: string;
  consumption_km_per_l_min: string;
  consumption_km_per_l_max: string;
  fuel_price_per_l: string;
  plate: string | null;
  active: boolean;
  created_at: string;
}

export interface Customer {
  id: string;
  name: string;
  city: string;
  phone: string | null;
  email: string | null;
  segment: string | null;
  payment_terms_days: number;
  active: boolean;
  created_at: string;
}

export interface PricingBreakdown {
  fuel_cost: string;
  toll_cost: string;
  maintenance_reserve: string;
  tire_reserve: string;
  depreciation_reserve: string;
  extra_costs: string;
  total_operational_cost: string;
  minimum_price: string;
  recommended_price: string;
  premium_price: string;
  expected_contribution: string;
  expected_margin: string;
}

export interface Quotation {
  id: string;
  customer_id: string;
  vehicle_id: string;
  origin: string;
  destination: string;
  distance_km: string;
  return_distance_km: string;
  price: string;
  cost_estimate: string;
  status: string;
  created_at: string;
  breakdown: PricingBreakdown | null;
}

export interface RouteQuote {
  distance_km: string | null;
  return_distance_km: string | null;
  tolls: string | null;
  duration_min: number | null;
  source: string;
  message: string | null;
}

export interface ServiceOrder {
  id: string;
  quotation_id: string;
  customer_id: string;
  vehicle_id: string;
  price: string;
  status: string;
  odometer_start_km: string | null;
  odometer_end_km: string | null;
  actual_distance_km: string | null;
  delivered_at: string | null;
  proof_of_delivery: string | null;
  created_at: string;
  updated_at: string;
}

export interface Dashboard {
  revenue_total: string;
  expenses_total: string;
  contribution_total: string;
  revenue_month: string;
  expenses_month: string;
  contribution_month: string;
  outstanding_receivables: string;
  services_by_status: Record<string, number>;
  top_customers: { customer_id: string; name: string; revenue: string }[];
}

export interface Lead {
  id: string;
  company_name: string;
  contact_name: string | null;
  phone: string | null;
  email: string | null;
  city: string;
  segment: string | null;
  estimated_monthly_revenue: string;
  service_frequency: string | null;
  source: string | null;
  notes: string | null;
  stage: string;
  score: number;
  conversion_probability: string;
  next_action_at: string | null;
  created_at: string;
}

export interface OutreachSuggestion {
  message: string;
  source: string;
}

export interface FuelRecord {
  id: string;
  vehicle_id: string;
  odometer_km: string;
  liters: string;
  price_per_liter: string;
  total_amount: string;
  fueled_at: string;
  full_tank: boolean;
  created_at: string;
}

export interface Consumption {
  vehicle_id: string;
  calibrated_km_per_l: string | null;
  samples: number;
  baseline_min: string;
  baseline_max: string;
}

export interface MaintenanceAlert {
  kind: string;
  status: string;
  last_km: string | null;
  due_km: string | null;
  due_at: string | null;
  remaining_km: string | null;
  remaining_days: number | null;
}

export interface MaintenanceRule {
  kind: string;
  interval_km: number;
  interval_days: number;
}

export interface MaintenanceRecord {
  id: string;
  vehicle_id: string;
  kind: string;
  odometer_km: string;
  cost: string;
  performed_at: string;
  workshop: string | null;
  notes: string | null;
  next_due_km: string | null;
  next_due_at: string | null;
  created_at: string;
}

export interface AssistantAnswer {
  answer: string;
  source: string;
  model: string | null;
}

export interface Contract {
  id: string;
  customer_id: string;
  vehicle_id: string;
  title: string;
  monthly_value: string;
  frequency: string;
  start_date: string;
  end_date: string | null;
  origin: string;
  destination: string;
  distance_km: string;
  return_distance_km: string;
  notes: string | null;
  active: boolean;
  created_at: string;
}

export interface ContractCandidate {
  customer_id: string;
  name: string;
  orders_count: number;
  total_revenue: string;
}

export interface ContractRadar {
  candidates: ContractCandidate[];
  expiring: Contract[];
}

export interface ProfitabilityRow {
  key: string;
  label: string;
  revenue: string;
  expenses: string;
  contribution: string;
}

export interface MonthlyRevenue {
  month: string;
  revenue: string;
  expenses: string;
  contribution: string;
}

export interface Insight {
  code: string;
  severity: string;
  title: string;
  detail: string;
  samples: number;
}

export interface IntelligenceOverview {
  by_customer: ProfitabilityRow[];
  by_vehicle: ProfitabilityRow[];
  by_route: ProfitabilityRow[];
  revenue_evolution: MonthlyRevenue[];
  fuel_efficiency: Record<string, string | null>;
  lead_conversion_rate: string;
  average_ticket: string;
  insights: Insight[];
  narrative: string | null;
}

export interface InactiveCustomer {
  customer_id: string;
  name: string;
  last_service_at: string | null;
  days_inactive: number;
}

export interface OverdueReceivable {
  service_order_id: string;
  price: string;
  paid: string;
  outstanding: string;
  delivered_at: string | null;
}

export interface PendingFeedback {
  service_order_id: string;
  status: string;
  delivered_at: string | null;
}

export interface RetentionReport {
  inactive_customers: InactiveCustomer[];
  overdue_receivables: OverdueReceivable[];
  contract_candidates: ContractCandidate[];
  pending_feedback: PendingFeedback[];
}

export interface ReportInfo {
  name: string;
  title: string;
  formats: string[];
}

export interface MarketingCatalog {
  business_name: string;
  business_city: string;
  business_phone: string | null;
  cities: string[];
  services: { code: string; title: string; description: string }[];
}

export interface MarketingMessage {
  message: string;
  source: string;
}

export interface SourceStat {
  source: string;
  leads: number;
  won: number;
  conversion_rate: string;
}

export interface MarketingAnalytics {
  landing_views: number;
  leads_total: number;
  referrals: number;
  by_source: SourceStat[];
}

export interface Payment {
  id: string;
  service_order_id: string;
  amount: string;
  method: string;
  received_at: string;
  note: string | null;
  created_at: string;
}

export interface ImportRowError {
  line: number;
  field: string | null;
  message: string;
}

export interface ImportReport {
  entity: string;
  total: number;
  created: number;
  skipped: number;
  failed: number;
  errors: ImportRowError[];
}
