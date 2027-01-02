import { describe, expect, it } from 'vitest'
import {
  IMAGE_UPLOAD_LIMITS,
  attachmentPrompt,
  isQuotaExhausted,
  quotaRemaining,
  validateImageFile,
} from './attachments'
import type { OcrQuota } from '../services/ocr'

function fileWith({
  name = 'label.jpg',
  type = 'image/jpeg',
  size = 1024,
}: {
  name?: string
  type?: string
  size?: number
} = {}): File {
  const file = new File([], name, { type })
  Object.defineProperty(file, 'size', { configurable: true, value: size })
  return file
}

describe('attachment image validation (CR-020)', () => {
  it('accepts JPEG/PNG/WEBP by MIME or extension fallback', () => {
    expect(validateImageFile(fileWith({ type: 'image/png', name: 'a.png' })).ok).toBe(true)
    expect(validateImageFile(fileWith({ type: 'image/webp', name: 'a.webp' })).ok).toBe(true)
    expect(validateImageFile(fileWith({ type: '', name: 'photo.jpeg' })).ok).toBe(true)
  })

  it('rejects unsupported formats including HEIC', () => {
    const result = validateImageFile(fileWith({ type: 'image/heic', name: 'photo.heic' }))
    expect(result.ok).toBe(false)
    if (!result.ok) expect(result.code).toBe('unsupported-type')
  })

  it('rejects files larger than 8 MB', () => {
    const result = validateImageFile(
      fileWith({ size: IMAGE_UPLOAD_LIMITS.maxBytes + 1 }),
    )
    expect(result.ok).toBe(false)
    if (!result.ok) expect(result.code).toBe('file-too-large')
  })

  it('enforces the 20 megapixel limit', () => {
    expect(validateImageFile(fileWith(), { width: 5000, height: 4000 }).ok).toBe(true)
    const tooLarge = validateImageFile(fileWith(), { width: 5001, height: 4000 })
    expect(tooLarge.ok).toBe(false)
    if (!tooLarge.ok) expect(tooLarge.code).toBe('too-many-megapixels')
  })
})

describe('OCR quota helpers', () => {
  it('reads remaining from explicit field or limit-used', () => {
    const explicit: OcrQuota = { limit: 10, used: 3, remaining: 7, reset_at: '' }
    expect(quotaRemaining(explicit)).toBe(7)
    const derived: OcrQuota = { limit: 10, used: 4, remaining: null, reset_at: '' }
    expect(quotaRemaining(derived)).toBe(6)
  })

  it('treats only remaining=0 as exhausted; unknown quota stays non-blocking', () => {
    const exhausted: OcrQuota = { limit: 10, used: 10, remaining: 0, reset_at: '' }
    expect(isQuotaExhausted(exhausted)).toBe(true)
    expect(isQuotaExhausted(null)).toBe(false)
  })
})

describe('attachment quick prompts', () => {
  it('maps PAO, registration, and ingredients actions to English prompts', () => {
    expect(attachmentPrompt('pao')).toMatch(/after opening/i)
    expect(attachmentPrompt('registration')).toMatch(/BPOM and BPJPH/i)
    expect(attachmentPrompt('ingredients')).toMatch(/ingredient list/i)
  })
})
