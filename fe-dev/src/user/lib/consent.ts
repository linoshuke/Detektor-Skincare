/**
 * Domain consent bertingkat (01 §6.2, 03 §5.2.1, 02 §3.1).
 *
 * Aturan:
 * - C1 = disclaimer (bukan nasihat medis), C2 = sumber data + lisensi (ODbL/OBF).
 * - C3 adalah NILAI TURUNAN `C1 && C2`; tidak pernah disimpan/diubah terpisah.
 * - Persetujuan disimpan lokal BESERTA versi teks; bila teks/versi berubah,
 *   persetujuan lama dianggap tidak berlaku dan pengguna diminta menyetujui ulang.
 * - Hanya persetujuan lengkap (Agree and continue) yang disimpan; menutup modal
 *   sebelum Agree tidak menulis apa pun (draft ada di composable, bukan di sini).
 */

export const CONSENT_STORAGE_KEY = 'areal:consent:v1'

/** Naikkan versi bila teks C1/C2/perjanjian berubah (01 §6.2 "versi teks"). */
export const CONSENT_TEXT_VERSION = '2026-12-31.v1'

export interface ConsentRecord {
  textVersion: string
  c1: boolean
  c2: boolean
  agreedAt: string
}

export interface ConsentItemCopy {
  id: 'c1' | 'c2'
  title: string
  /** Kalimat persetujuan yang ditempel pada checkbox. */
  agreement: string
  /** Paragraf penjelas di dalam kartu modal. */
  body: string
}

export const CONSENT_ITEMS: readonly ConsentItemCopy[] = [
  {
    id: 'c1',
    title: 'Disclaimer',
    agreement: 'I understand this is not medical advice.',
    body: 'Information is for reference only, not medical advice. Consult a dermatologist or healthcare professional for skin conditions or allergies.',
  },
  {
    id: 'c2',
    title: 'Data sources & license',
    agreement: 'I accept the BPOM and BPJPH data sources and the data license (ODbL / OBF).',
    body: 'Product and ingredient data are checked against BPOM and BPJPH sources, plus Open Beauty Facts (OBF) under the Open Database License (ODbL). Attribution belongs to the respective sources.',
  },
] as const

/** C3 turunan murni dari C1 dan C2. */
export function deriveC3(c1: boolean, c2: boolean): boolean {
  return c1 === true && c2 === true
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

/** Baca + validasi persetujuan tersimpan. Mengembalikan null bila tak ada/rusak/kedaluwarsa. */
export function loadConsent(): ConsentRecord | null {
  if (typeof window === 'undefined' || !window.localStorage) return null
  try {
    const raw = window.localStorage.getItem(CONSENT_STORAGE_KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (
      !isRecord(parsed) ||
      parsed.textVersion !== CONSENT_TEXT_VERSION ||
      typeof parsed.c1 !== 'boolean' ||
      typeof parsed.c2 !== 'boolean' ||
      typeof parsed.agreedAt !== 'string'
    ) {
      return null
    }
    return {
      textVersion: parsed.textVersion,
      c1: parsed.c1,
      c2: parsed.c2,
      agreedAt: parsed.agreedAt,
    }
  } catch {
    return null
  }
}

/** Simpan persetujuan lengkap. Hanya boleh dipanggil saat C1 & C2 true. */
export function saveConsent(c1: boolean, c2: boolean, now: Date = new Date()): ConsentRecord {
  const record: ConsentRecord = {
    textVersion: CONSENT_TEXT_VERSION,
    c1,
    c2,
    agreedAt: now.toISOString(),
  }
  if (typeof window !== 'undefined' && window.localStorage) {
    window.localStorage.setItem(CONSENT_STORAGE_KEY, JSON.stringify(record))
  }
  return record
}

export function clearConsent(): void {
  if (typeof window !== 'undefined' && window.localStorage) {
    window.localStorage.removeItem(CONSENT_STORAGE_KEY)
  }
}
