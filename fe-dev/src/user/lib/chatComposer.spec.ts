import { describe, expect, it } from 'vitest'
import {
  CHAT_QUERY_MAX_LENGTH,
  canSubmitChatQuery,
  isSubmitShortcut,
  normalizeChatQuery,
  validateChatQuery,
} from './chatComposer'

describe('chatComposer validation', () => {
  it('normalizes surrounding whitespace', () => {
    expect(normalizeChatQuery('  niacinamide  \n')).toBe('niacinamide')
  })

  it('rejects blank queries', () => {
    const result = validateChatQuery('   \n\t ')
    expect(result.ok).toBe(false)
    if (!result.ok) expect(result.error).toMatch(/enter a question/i)
  })

  it('accepts a normal query', () => {
    const result = validateChatQuery('Is niacinamide gentle?')
    expect(result).toEqual({ ok: true, value: 'Is niacinamide gentle?' })
  })

  it('rejects queries longer than backend max 1000', () => {
    const result = validateChatQuery('a'.repeat(CHAT_QUERY_MAX_LENGTH + 1))
    expect(result.ok).toBe(false)
    if (!result.ok) expect(result.error).toContain('1000')
  })

  it('canSubmit is false while sending or invalid', () => {
    expect(canSubmitChatQuery('hello', false)).toBe(true)
    expect(canSubmitChatQuery('hello', true)).toBe(false)
    expect(canSubmitChatQuery('  ', false)).toBe(false)
  })
})

describe('isSubmitShortcut', () => {
  it('Enter without Shift submits', () => {
    expect(isSubmitShortcut({ key: 'Enter' })).toBe(true)
  })

  it('Shift+Enter inserts a newline', () => {
    expect(isSubmitShortcut({ key: 'Enter', shiftKey: true })).toBe(false)
  })

  it('does not submit during IME composition or keyCode 229', () => {
    expect(isSubmitShortcut({ key: 'Enter', isComposing: true })).toBe(false)
    expect(isSubmitShortcut({ key: 'Enter', keyCode: 229 })).toBe(false)
  })
})
