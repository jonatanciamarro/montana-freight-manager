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
