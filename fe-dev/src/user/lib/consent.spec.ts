import { beforeEach, describe, expect, it } from 'vitest'
import {
  CONSENT_STORAGE_KEY,
  CONSENT_TEXT_VERSION,
  clearConsent,
  deriveC3,
  loadConsent,
  saveConsent,
} from './consent'

describe('deriveC3 — C3 turunan dari C1 & C2 (01 §6.2)', () => {
  it.each([
    [false, false, false],
    [true, false, false],
    [false, true, false],
    [true, true, true],
  ])('C1=%s C2=%s -> C3=%s', (c1, c2, expected) => {
    expect(deriveC3(c1, c2)).toBe(expected)
  })
})

describe('persistensi consent + versi teks', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('tidak ada persetujuan tersimpan -> null', () => {
    expect(loadConsent()).toBeNull()
  })

  it('save -> load round-trip dengan versi & timestamp', () => {
    const fixed = new Date('2026-12-31T13:00:00.000Z')
    const saved = saveConsent(true, true, fixed)
    expect(saved.textVersion).toBe(CONSENT_TEXT_VERSION)
    expect(saved.agreedAt).toBe('2026-12-31T13:00:00.000Z')

    const loaded = loadConsent()
    expect(loaded).not.toBeNull()
    expect(loaded?.c1).toBe(true)
    expect(loaded?.c2).toBe(true)
    expect(loaded?.textVersion).toBe(CONSENT_TEXT_VERSION)
  })

  it('menolak JSON rusak', () => {
    window.localStorage.setItem(CONSENT_STORAGE_KEY, '{not-json')
    expect(loadConsent()).toBeNull()
  })

  it('persetujuan versi lama dianggap tidak berlaku (minta ulang)', () => {
    window.localStorage.setItem(
      CONSENT_STORAGE_KEY,
      JSON.stringify({ textVersion: 'old-v0', c1: true, c2: true, agreedAt: 'x' }),
    )
    expect(loadConsent()).toBeNull()
  })

  it('menolak record dengan tipe boolean tidak valid', () => {
    window.localStorage.setItem(
      CONSENT_STORAGE_KEY,
      JSON.stringify({ textVersion: CONSENT_TEXT_VERSION, c1: 'yes', c2: true, agreedAt: 'x' }),
    )
    expect(loadConsent()).toBeNull()
  })

  it('clearConsent menghapus record', () => {
    saveConsent(true, true)
    expect(loadConsent()).not.toBeNull()
    clearConsent()
    expect(loadConsent()).toBeNull()
  })
})
