export interface CollectionPoint {
  id: number;
  name: string;
  county: string;
  location: string;
  is_active: boolean;
}

export interface Farmer {
  id: number;
  farmer_code: string;
  full_name: string;
  national_id: string;
  mpesa_phone: string;
  collection_point: number;
  collection_point_name: string;
  village: string;
  ward: string;
  county: string;
  farm_size_acres: string | null;
  crops: string[];
  group_name: string;
  consent_data: boolean;
  consent_sms: boolean;
  language: "en" | "sw";
  consent_at: string | null;
  status: "active" | "suspended";
  balance?: string;
  created_at: string;
}

export interface Price {
  id: number;
  crop: string;
  variety: string;
  grade: string;
  price_per_kg: string;
  effective_from: string;
  note: string;
  set_by_name: string;
  created_at: string;
}

export interface Adjustment {
  id: number;
  kg_delta: string;
  amount_delta: string;
  reason: string;
  created_by_name: string;
  created_at: string;
}

export interface Delivery {
  id: number;
  receipt_no: string;
  client_uuid: string;
  farmer: string;
  farmer_id: number;
  farmer_name: string;
  collection_point: number;
  collection_point_name: string;
  clerk: number;
  clerk_name: string;
  crop: string;
  variety: string;
  grade: string;
  crate_count: number;
  gross_kg: string;
  tare_kg: string;
  net_kg: string;
  price_per_kg: string;
  amount: string;
  adjusted_net_kg: string;
  adjusted_amount: string;
  dry_matter_pct: string | null;
  maturity_pass: boolean | null;
  lot: number | null;
  lot_code: string | null;
  delivered_at: string;
  status: "recorded" | "approved" | "void";
  source: "web" | "android";
  void_reason: string;
  adjustments: Adjustment[];
}

export interface LedgerEntry {
  id: number;
  farmer: number;
  farmer_code: string;
  farmer_name: string;
  entry_type: "delivery_credit" | "deduction" | "advance" | "payment" | "adjustment";
  amount: string;
  entry_date: string;
  ref_type: string;
  ref_id: string;
  pay_run: number | null;
  note: string;
  created_by_name: string | null;
  created_at: string;
  running_balance?: string;
}

export type PayRunStatus = "draft" | "approved" | "processing" | "completed" | "partially_failed" | "cancelled";
export type PaymentStatus = "pending" | "queued" | "sent" | "success" | "failed" | "cancelled";

export interface Payment {
  id: number;
  farmer: number;
  farmer_code: string;
  farmer_name: string;
  amount: string;
  phone: string;
  status: PaymentStatus;
  mpesa_receipt: string;
  result_code: string;
  result_desc: string;
  attempts: number;
  breakdown: Record<string, string>;
  sent_at: string | null;
  status_checks: number;
  last_status_check_at: string | null;
  needs_review: boolean;
  completed_at: string | null;
}

export interface PayRun {
  id: number;
  period_start: string;
  period_end: string;
  status: PayRunStatus;
  total: string;
  min_payout: string;
  note: string;
  created_by: number;
  created_by_name: string;
  approved_by: number | null;
  approved_by_name: string | null;
  approved_at: string | null;
  executed_at: string | null;
  created_at: string;
  counts: Record<PaymentStatus, number>;
  payments?: Payment[];
}

export interface Buyer {
  id: number;
  name: string;
  type: "exporter" | "oil_processor" | "local";
  phone: string;
  email: string;
}

export interface Sale {
  id: number;
  buyer: number;
  buyer_name: string;
  kg_sold: string;
  price_per_kg: string;
  amount: string;
  sold_at: string;
  invoice_ref: string;
  buyer_paid_at: string | null;
  buyer_payment_ref: string;
}

export interface Lot {
  id: number;
  lot_code: string;
  crop: string;
  variety: string;
  grade: string;
  buyer: number | null;
  buyer_name: string | null;
  status: "open" | "closed" | "sold";
  notes: string;
  totals: { deliveries: number; farmers: number; net_kg: string; cost: string };
  sale: Sale | null;
  margin: { revenue: string; farmer_cost: string; margin: string; margin_pct: string | null } | null;
  created_at: string;
}

export interface StaffUser {
  id: number;
  name: string;
  email: string;
  phone: string;
  role: "owner" | "clerk" | "accountant";
  collection_point: number | null;
  collection_point_name: string | null;
  is_active: boolean;
  last_login: string | null;
}

export interface AuditRow {
  id: number;
  user_name: string | null;
  action: string;
  entity: string;
  entity_id: string;
  before: unknown;
  after: unknown;
  ip: string | null;
  created_at: string;
}

export interface SmsRow {
  id: number;
  farmer_code: string | null;
  phone: string;
  message: string;
  purpose: string;
  status: string;
  error: string;
  created_at: string;
}
