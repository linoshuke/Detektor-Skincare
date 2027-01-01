/**
 * Tipe tampilan untuk report/verdict/check backend (Fase 4d-3).
 *
 * Backend menyimpan JSON report yang fleksibel; tipe ini menggambarkan field
 * yang dipakai UI dan tetap mengizinkan field tambahan melalui index signature.
 * Sumber: backend/agent/schemas.py, backend/app/services/chats.py, dan
 * pemetaan field di docs/fe-dev/05_BACKLOGS.md §3.2-3.3.
 */

export interface ProductInfo {
  name?: string | null
  product_name?: string | null
  brand?: string | null
  barcode?: string | null
  [key: string]: unknown
}

export interface RegistrationResult {
  status?: string | null
  certificate_no?: string | null
  notification_no?: string | null
  issuer?: string | null
  registrant?: string | null
  valid_until?: string | null
  note?: string | null
  evidence?: unknown
  [key: string]: unknown
}

export interface ExpiryInfo {
  status?: string | null
  expiration_date?: string | null
  period_after_opening?: string | number | null
  pao_months?: number | null
  note?: string | null
  evidence?: unknown
  [key: string]: unknown
}

export interface IngredientAnalysis {
  name: string
  functions?: string[]
  confidence?: number | null
  flags?: string[]
  families?: string[]
  family_source?: string | null
  source?: string | null
  [key: string]: unknown
}

export interface Verdict {
  scope?: string | null
  overall_risk?: string | null
  halal?: string | RegistrationResult | null
  bpom?: string | RegistrationResult | null
  expiry?: string | ExpiryInfo | null
  ingredient_flags?: string[]
  reasons?: Array<string | Record<string, unknown>>
  confidence?: string | number | null
  claims?: unknown
  critical_unknown?: string[]
  requested?: string[]
  not_requested?: string[]
  note?: string | null
  comparison?: unknown
  [key: string]: unknown
}

export interface ProductCandidate {
  barcode?: string | null
  selected_barcode?: string | null
  name?: string | null
  product_name?: string | null
  brand?: string | null
  title?: string | null
  [key: string]: unknown
}

export interface HitlState {
  candidates?: ProductCandidate[]
  message?: string | null
  prompt?: string | null
  [key: string]: unknown
}

export interface AgentReport {
  query?: string
  intents?: string[]
  entities?: Record<string, unknown>
  candidates?: ProductCandidate[]
  product?: ProductInfo | null
  halal?: RegistrationResult | null
  bpom?: RegistrationResult | null
  expiry?: ExpiryInfo | null
  ingredients?: IngredientAnalysis[]
  verdict?: Verdict | null
  missing_data?: string[]
  steps?: unknown[]
  clarifications?: unknown
  evidence?: unknown
  hitl?: HitlState | null
  comparison?: unknown
  inherited_context?: Record<string, unknown> | null
  data_quality?: Record<string, unknown> | null
  reply?: string | null
  reply_source?: string | null
  follow_ups?: string[]
  created_at?: string | null
  [key: string]: unknown
}
