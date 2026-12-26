/**
 * Ortak API sözleşmeleri — Next.js frontend ve Python FastAPI backend
 * arasındaki sağlık, hata, kimlik doğrulama ve finans veri tipleri.
 * Şartname referansı: Bölüm 6.2, 7.1 ve 7.4.
 */

export * from "./money";

export type HealthStatus = "ok" | "degraded" | "error";

export interface HealthResponse {
  status: HealthStatus;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ApiErrorDetail {
  field?: string;
  issue: string;
}

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id: string;
  details: ApiErrorDetail[];
}

export interface ApiErrorResponse {
  error: ApiErrorBody;
}

export interface Profile {
  id: string;
  full_name: string | null;
  currency: string;
  timezone: string;
  ai_processing_consent: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProfileUpdatePayload {
  full_name: string | null;
  currency: string;
  timezone: string;
  ai_processing_consent: boolean;
}

export interface AuthenticatedUser {
  user_id: string;
  email: string | null;
  role: string;
}

export type TransactionType = "income" | "expense" | "debt_payment" | "saving";
export type TransactionSource = "manual" | "ai_extraction" | "csv_import";
export type CategoryKind = "income" | "expense" | "debt_payment" | "saving" | "both";
export type GoalStatus = "active" | "completed" | "paused" | "cancelled";

export interface Category {
  id: string;
  user_id: string | null;
  slug: string;
  name_tr: string;
  kind: CategoryKind;
  is_essential: boolean;
  is_system: boolean;
  sort_order: number;
}

export interface Transaction {
  id: string;
  user_id: string;
  account_id: string | null;
  category_id: string | null;
  type: TransactionType;
  description: string;
  amount_minor: number;
  currency: string;
  occurred_at: string;
  is_approximate: boolean;
  source: TransactionSource;
  created_at: string;
  updated_at: string;
}

export interface Budget {
  id: string;
  user_id: string;
  category_id: string | null;
  period_start: string;
  period_end: string;
  limit_minor: number;
  currency: string;
  created_at: string;
  updated_at: string;
}

export interface SavingsGoal {
  id: string;
  user_id: string;
  title: string;
  target_minor: number;
  current_minor: number;
  currency: string;
  target_date: string | null;
  status: GoalStatus;
  created_at: string;
  updated_at: string;
}

export type BudgetVarianceStatus = "within_budget" | "near_limit" | "over_budget";
export type DebtRiskBand =
  "none" | "healthy" | "moderate" | "elevated" | "high" | "no_income_baseline";

export interface CategoryBreakdown {
  category_slug: string;
  category_name: string;
  is_essential: boolean;
  total_minor: number;
  transaction_count: number;
  share_of_outflow_pct: string;
  share_of_expense_pct: string;
}

export interface BudgetVariance {
  budget_id: string | null;
  category_slug: string | null;
  category_name: string;
  limit_minor: number;
  actual_minor: number;
  remaining_minor: number;
  variance_minor: number;
  utilization_pct: string;
  status: BudgetVarianceStatus;
}

export interface GoalProgress {
  goal_id: string | null;
  title: string;
  target_minor: number;
  current_minor: number;
  remaining_minor: number;
  completion_pct: string;
  months_remaining: number | null;
  required_monthly_saving_minor: number | null;
  is_achievable_with_net_cashflow: boolean | null;
  status_note: string;
}

export interface DebtBurdenMetrics {
  total_debt_payment_minor: number;
  debt_to_income_pct: string | null;
  risk_band: DebtRiskBand;
}

export interface CategoryPeriodDelta {
  category_slug: string;
  category_name: string;
  current_minor: number;
  previous_minor: number;
  delta_minor: number;
  delta_pct: string | null;
}

export interface PeriodComparison {
  has_previous_period: boolean;
  previous_period_start: string | null;
  previous_period_end: string | null;
  income_delta_minor: number | null;
  income_delta_pct: string | null;
  expense_delta_minor: number | null;
  expense_delta_pct: string | null;
  net_cashflow_delta_minor: number | null;
  category_deltas: CategoryPeriodDelta[];
}

export interface FinanceMetrics {
  currency: string;
  period_start: string | null;
  period_end: string | null;
  transaction_count: number;
  approximate_count: number;
  excluded_other_currency_count: number;
  total_income_minor: number;
  total_expense_minor: number;
  total_debt_payment_minor: number;
  total_saving_minor: number;
  total_outflow_minor: number;
  net_cashflow_minor: number;
  discretionary_net_minor: number;
  essential_expense_minor: number;
  non_essential_expense_minor: number;
  savings_rate_pct: string | null;
  explicit_saving_rate_pct: string | null;
  categories: CategoryBreakdown[];
  budgets: BudgetVariance[];
  goals: GoalProgress[];
  debt_burden: DebtBurdenMetrics;
  comparison: PeriodComparison;
}
