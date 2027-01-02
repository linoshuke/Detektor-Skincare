import { describe, expect, it } from 'vitest'
import {
  CLASSIFIER_FLAGS,
  FLAG_FAMILIES,
  comedogenicRating,
  deriveFlagSeverity,
  flagLabel,
  isComedogenicFlag,
  isKnownFlag,
} from './flags'
import {
  BPOM_STATUS_META,
  HALAL_STATUS_META,
  isBpomStatus,
  isHalalStatus,
  resolveStatusMeta,
} from './status'

describe('katalog flag backend (CR-022)', () => {
  it('memuat 6 flag classifier statis + 14 family', () => {
    expect(CLASSIFIER_FLAGS).toHaveLength(6)
    expect(FLAG_FAMILIES).toHaveLength(14)
  })

  it('mengenali seluruh id family dari backend', () => {
    for (const id of FLAG_FAMILIES) expect(isKnownFlag(id)).toBe(true)
  })

  it('mengenali flag classifier', () => {
    for (const id of CLASSIFIER_FLAGS) expect(isKnownFlag(id)).toBe(true)
  })

  it('menangani flag parametrik comedogenic_N/5', () => {
    expect(isComedogenicFlag('comedogenic_4/5')).toBe(true)
    expect(comedogenicRating('comedogenic_4/5')).toBe(4)
    expect(comedogenicRating('comedogenic_9/5')).toBeNull()
    expect(flagLabel('comedogenic_3/5')).toBe('Comedogenic 3/5')
  })

  it('severity: formaldehyde/paraben/mi-mci = high', () => {
    expect(deriveFlagSeverity('formaldehyde_releaser_check')).toBe('high')
    expect(deriveFlagSeverity('formaldehyde-releasers')).toBe('high')
    expect(deriveFlagSeverity('paraben')).toBe('high')
    expect(deriveFlagSeverity('parabens')).toBe('high')
    expect(deriveFlagSeverity('mi-mci')).toBe('high')
  })

  it('severity: flag/family dikenal lainnya = caution (termasuk kondisional)', () => {
    for (const id of [
      'fragrance/perfuming',
      'alcohol_check',
      'peg',
      'sulfate',
      'fungal-acne',
      'pregnancy-caution',
      'eu-allergens',
      'silicones',
      'comedogenic_2/5',
    ]) {
      expect(deriveFlagSeverity(id)).toBe('caution')
    }
  })

  it('severity: string tak dikenal = neutral (defensif)', () => {
    expect(deriveFlagSeverity('some_future_backend_flag')).toBe('neutral')
    expect(isKnownFlag('some_future_backend_flag')).toBe(false)
  })

  it('label family memakai nama manusiawi, bukan id mentah', () => {
    expect(flagLabel('fungal-acne')).toBe('Fungal acne trigger')
    expect(flagLabel('fragrance/perfuming')).toBe('Fragrance')
  })
})

describe('status Halal/BPOM (CR-021)', () => {
  it('Halal memiliki tepat 6 enum backend', () => {
    expect(Object.keys(HALAL_STATUS_META).sort()).toEqual(
      ['cert_expired', 'label_only', 'needs_review', 'not_found', 'unknown', 'verified'].sort(),
    )
  })

  it('BPOM memiliki tepat 4 enum backend', () => {
    expect(Object.keys(BPOM_STATUS_META).sort()).toEqual(
      ['needs_review', 'not_found', 'unknown', 'verified'].sort(),
    )
  })

  it('verified = success; kelompok unverified = warning; cert_expired = danger', () => {
    expect(HALAL_STATUS_META.verified.tone).toBe('success')
    expect(BPOM_STATUS_META.verified.tone).toBe('success')
    for (const s of ['not_found', 'unknown', 'needs_review'] as const) {
      expect(HALAL_STATUS_META[s].tone).toBe('warning')
      expect(BPOM_STATUS_META[s].tone).toBe('warning')
    }
    expect(HALAL_STATUS_META.label_only.tone).toBe('warning')
    expect(HALAL_STATUS_META.cert_expired.tone).toBe('danger')
  })

  it('enum type guards & resolver menolak nilai lama (haram/revoked/registered)', () => {
    expect(isHalalStatus('haram')).toBe(false)
    expect(isBpomStatus('revoked')).toBe(false)
    expect(resolveStatusMeta('halal', 'verified')?.tone).toBe('success')
    expect(resolveStatusMeta('bpom', 'unknown')?.badge.en).toBe('Unverified')
    expect(resolveStatusMeta('halal', 'nope')).toBeNull()
  })

  it('label Indonesia kelompok unverified = Belum terverifikasi', () => {
    expect(HALAL_STATUS_META.unknown.badge.id).toBe('Belum terverifikasi')
    expect(BPOM_STATUS_META.not_found.badge.id).toBe('Belum terverifikasi')
  })
})
