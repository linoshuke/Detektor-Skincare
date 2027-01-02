/**
 * Helper baca report JSON backend yang fleksibel menjadi data tampilan.
 * Tidak membuat status/flag baru; hanya normalisasi field yang sudah ada.
 */
import type {
  AgentReport,
  IngredientAnalysis,
  ProductCandidate,
  ProductInfo,
  RegistrationResult,
  Verdict,
} from '../types/analysis'
import type { CheckSummary } from '../services/checks'
import type { ChatTurn } from '../services/chats'

export function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null
}

export function textList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value
    .map((item) => {
      if (typeof item === 'string') return item.trim()
      const record = asRecord(item)
      if (!record) return ''
      return String(record.reason ?? record.text ?? record.message ?? record.name ?? '').trim()
    })
    .filter(Boolean)
}

export function statusFrom(...values: unknown[]): string | null {
  for (const value of values) {
    if (typeof value === 'string' && value.trim()) return value.trim()
    const record = asRecord(value)
    if (record && typeof record.status === 'string' && record.status.trim()) {
      return record.status.trim()
    }
  }
  return null
}

export function verdictOf(report: AgentReport | null | undefined): Verdict | null {
  return asRecord(report?.verdict) as Verdict | null
}

export function productOf(report: AgentReport | null | undefined): ProductInfo | null {
  return asRecord(report?.product) as ProductInfo | null
}

export function halalOf(report: AgentReport | null | undefined): RegistrationResult | null {
  const direct = asRecord(report?.halal) as RegistrationResult | null
  if (direct?.status) return direct
  const verdict = verdictOf(report)
  const fromVerdict = asRecord(verdict?.halal) as RegistrationResult | null
  if (fromVerdict?.status) return fromVerdict
  if (typeof verdict?.halal === 'string') return { status: verdict.halal }
  return direct
}

export function bpomOf(report: AgentReport | null | undefined): RegistrationResult | null {
  const direct = asRecord(report?.bpom) as RegistrationResult | null
  if (direct?.status) return direct
  const verdict = verdictOf(report)
  const fromVerdict = asRecord(verdict?.bpom) as RegistrationResult | null
  if (fromVerdict?.status) return fromVerdict
  if (typeof verdict?.bpom === 'string') return { status: verdict.bpom }
  return direct
}

export function expiryOf(report: AgentReport | null | undefined) {
  const direct = asRecord(report?.expiry)
  if (direct) return direct
  const verdict = verdictOf(report)
  return asRecord(verdict?.expiry)
}

export function ingredientsOf(report: AgentReport | null | undefined): IngredientAnalysis[] {
  return Array.isArray(report?.ingredients) ? (report!.ingredients as IngredientAnalysis[]) : []
}

export function watchIngredients(
  report: AgentReport | null | undefined,
): IngredientAnalysis[] {
  return ingredientsOf(report).filter((ingredient) => {
    const flags = Array.isArray(ingredient.flags) ? ingredient.flags : []
    const families = Array.isArray(ingredient.families) ? ingredient.families : []
    return flags.length > 0 || families.length > 0
  })
}

export function ingredientFlagList(ingredient: IngredientAnalysis): string[] {
  return [...(ingredient.flags ?? []), ...(ingredient.families ?? [])]
}

export function verdictFlagList(report: AgentReport | null | undefined): string[] {
  return textList(verdictOf(report)?.ingredient_flags)
}

export function reasonsOf(report: AgentReport | null | undefined): string[] {
  const verdict = verdictOf(report)
  return textList(verdict?.reasons)
}

export function noteOf(report: AgentReport | null | undefined): string {
  const verdict = verdictOf(report)
  return String(verdict?.note ?? report?.reply ?? '').trim()
}

export function followUpsOf(turn: ChatTurn | CheckSummary | null | undefined): string[] {
  if (!turn) return []
  const direct = Array.isArray(turn.follow_ups) ? turn.follow_ups : []
  if (direct.length) return direct.slice(0, 3)
  const report = 'report' in turn ? (turn.report as AgentReport | undefined) : undefined
  return Array.isArray(report?.follow_ups) ? report.follow_ups.slice(0, 3) : []
}

export function candidatesOf(
  turn: (ChatTurn | CheckSummary) & { report?: AgentReport } | null | undefined,
): ProductCandidate[] {
  if (!turn) return []
  const fromHitl = asRecord(turn.hitl)?.candidates
  if (Array.isArray(fromHitl)) return fromHitl as ProductCandidate[]
  const report = turn.report
  const reportHitl = asRecord(report?.hitl)?.candidates
  if (Array.isArray(reportHitl)) return reportHitl as ProductCandidate[]
  if (Array.isArray(report?.candidates)) return report.candidates
  return []
}

export function isPendingHitl(turn: ChatTurn | CheckSummary | null | undefined): boolean {
  return turn?.status === 'pending_hitl' || candidatesOf(turn as never).length > 0
}

export function needsClarification(
  turn: ChatTurn | CheckSummary | null | undefined,
): boolean {
  return turn?.status === 'needs_clarification' || (turn?.missing_data?.length ?? 0) > 0
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}
