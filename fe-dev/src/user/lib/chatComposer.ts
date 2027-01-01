/**
 * Aturan murni untuk ChatComposer Fase 4c (U-03).
 *
 * Kontrak backend: CheckCreateRequest.query memiliki min_length=1 dan
 * max_length=1000, serta validator menolak query blank.
 * Bukti: backend/app/routers/checks.py:33-43.
 */

export const CHAT_QUERY_MAX_LENGTH = 1000
export const COMPOSER_MAX_VISIBLE_ROWS = 5

export type ChatQueryValidation =
  | { ok: true; value: string }
  | { ok: false; error: string }

/** Normalisasi ringan tanpa mengubah isi multiline yang ditempel user. */
export function normalizeChatQuery(raw: string): string {
  return raw.trim()
}

export function validateChatQuery(raw: string): ChatQueryValidation {
  const value = normalizeChatQuery(raw)

  if (!value) {
    return {
      ok: false,
      error: 'Please enter a question or paste an ingredient list.',
    }
  }

  if (value.length > CHAT_QUERY_MAX_LENGTH) {
    return {
      ok: false,
      error: `Message must be at most ${CHAT_QUERY_MAX_LENGTH} characters (currently ${value.length}).`,
    }
  }

  return { ok: true, value }
}

export function canSubmitChatQuery(raw: string, sending: boolean): boolean {
  return !sending && validateChatQuery(raw).ok
}

/**
 * Enter mengirim; Shift+Enter membuat baris baru.
 * isComposing / keyCode 229 mencegah pengiriman saat IME masih menyusun kata.
 */
export function isSubmitShortcut(event: {
  key: string
  shiftKey?: boolean
  isComposing?: boolean
  keyCode?: number
  defaultPrevented?: boolean
}): boolean {
  return (
    event.key === 'Enter' &&
    !event.shiftKey &&
    !event.isComposing &&
    event.keyCode !== 229 &&
    !event.defaultPrevented
  )
}

/**
 * Sesuaikan tinggi textarea sampai jumlah baris maksimal, lalu biarkan
 * textarea melakukan scroll internal. Dipanggil setelah input dan saat
 * nilai dari parent berubah (mis. suggestion chip).
 */
export function autosizeTextarea(
  element: HTMLTextAreaElement | null | undefined,
  maxRows = COMPOSER_MAX_VISIBLE_ROWS,
): void {
  if (!element || typeof window === 'undefined') return

  element.style.height = 'auto'
  const computed = window.getComputedStyle(element)
  const lineHeight = Number.parseFloat(computed.lineHeight) || 24
  const verticalPadding =
    Number.parseFloat(computed.paddingTop) + Number.parseFloat(computed.paddingBottom)
  const maxHeight = lineHeight * maxRows + verticalPadding

  element.style.height = `${Math.min(element.scrollHeight, maxHeight)}px`
  element.style.overflowY = element.scrollHeight > maxHeight ? 'auto' : 'hidden'
}
