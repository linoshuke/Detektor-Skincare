/**
 * Katalog string flag bahan dari backend (CR-022).
 *
 * Backend TIDAK mengirim `level` red/yellow/green, `reason`, atau `source`
 * per flag. Daftar string di bawah adalah satu-satunya katalog yang valid,
 * diverifikasi dari:
 *   - docs/fe-dev/01_PRODUCT_REQUIREMENT.md §6.4
 *   - backend/agent/tools/ingredients.py:364-381 (flag classifier)
 *   - backend/data/ingredient_families.json (14 id family)
 *   - backend/data/ingredient_flags_cureskin.json (overlay)
 *
 * `FlagSeverity` di bawah adalah TURUNAN UI murni untuk warna chip
 * (03_DESIGN_SPEC.md §8.2 + §2.2), BUKAN penilaian keamanan/medis backend.
 */

/** Flag yang dihasilkan classifier `_flags_for` (ingredients.py). */
export const CLASSIFIER_FLAGS = [
  'fragrance/perfuming',
  'alcohol_check',
  'peg',
  'paraben',
  'sulfate',
  'formaldehyde_releaser_check',
  // comedogenic_<N>/5 bersifat parameterik; lihat COMEDOGENIC_PREFIX.
] as const

export const COMEDOGENIC_PREFIX = 'comedogenic_'
export const COMEDOGENIC_SUFFIX = '/5'

/** 14 id family dari ingredient_families.json. */
export const FLAG_FAMILIES = [
  'fragrance',
  'essential-oils',
  'eu-allergens',
  'drying-alcohol',
  'sulfates',
  'silicones',
  'parabens',
  'mi-mci',
  'formaldehyde-releasers',
  'mineral-oil',
  'lanolin',
  'chemical-uv-filters',
  'fungal-acne',
  'pregnancy-caution',
] as const

export type ClassifierFlagId = (typeof CLASSIFIER_FLAGS)[number]
export type FlagFamilyId = (typeof FLAG_FAMILIES)[number]
export type KnownFlagId = ClassifierFlagId | FlagFamilyId

/** Semua id flag/family statis yang dikenal (nilai parameterik ditangani terpisah). */
export const KNOWN_FLAG_IDS: readonly string[] = [...CLASSIFIER_FLAGS, ...FLAG_FAMILIES]

/**
 * Tingkat visual turunan UI.
 * - `high`    → nada danger (kelas konservatif: pengawet/pelepas formaldehida/MI-MCI/paraben)
 * - `caution` → nada warning (sebagian besar flag & family, termasuk kondisional)
 * - `neutral` → flag TIDAK dikenal backend (defensif; jangan mewarnai sebagai risiko)
 *
 * Catatan: `fungal-acne` & `pregnancy-caution` bersifat kondisional → caution,
 * bukan danger. `families=[]` + `family_source="unknown"` adalah ABSTAIN:
 * jangan dirender sebagai chip hijau "aman" (CR-022).
 */
export type FlagSeverity = 'high' | 'caution' | 'neutral'

const HIGH_SEVERITY_FLAGS: ReadonlySet<string> = new Set([
  'formaldehyde_releaser_check',
  'formaldehyde-releasers',
  'paraben',
  'parabens',
  'mi-mci',
])

/** Label manusiawi untuk id classifier; family memakai peta label JSON. */
const CLASSIFIER_LABELS: Record<string, string> = {
  'fragrance/perfuming': 'Fragrance',
  alcohol_check: 'Alcohol',
  peg: 'PEG',
  paraben: 'Parabens',
  sulfate: 'Sulfates',
  formaldehyde_releaser_check: 'Formaldehyde releaser',
}

/** Label family tersinkron dengan ingredient_families.json `families[].label`. */
const FAMILY_LABELS: Record<FlagFamilyId, string> = {
  fragrance: 'Fragrance',
  'essential-oils': 'Essential oils',
  'eu-allergens': 'EU allergens',
  'drying-alcohol': 'Drying alcohol',
  sulfates: 'Sulfates',
  silicones: 'Silicones',
  parabens: 'Parabens',
  'mi-mci': 'MI / MCI',
  'formaldehyde-releasers': 'Formaldehyde releasers',
  'mineral-oil': 'Mineral oil',
  lanolin: 'Lanolin',
  'chemical-uv-filters': 'Chemical UV filters',
  'fungal-acne': 'Fungal acne trigger',
  'pregnancy-caution': 'Pregnancy caution',
}

export function isComedogenicFlag(flag: string): boolean {
  return flag.startsWith(COMEDOGENIC_PREFIX) && flag.endsWith(COMEDOGENIC_SUFFIX)
}

/** Ambil angka N dari `comedogenic_<N>/5`; null bila format tak valid. */
export function comedogenicRating(flag: string): number | null {
  if (!isComedogenicFlag(flag)) return null
  const raw = flag.slice(COMEDOGENIC_PREFIX.length, flag.length - COMEDOGENIC_SUFFIX.length)
  const n = Number(raw)
  return Number.isInteger(n) && n >= 0 && n <= 5 ? n : null
}

export function isKnownFlag(flag: string): boolean {
  return KNOWN_FLAG_IDS.includes(flag) || isComedogenicFlag(flag)
}

/** Derivasi severity UI deterministik (CR-022). */
export function deriveFlagSeverity(flag: string): FlagSeverity {
  if (HIGH_SEVERITY_FLAGS.has(flag)) return 'high'
  if (isKnownFlag(flag)) return 'caution'
  // Flag baru dari backend yang belum ada di katalog: netral, bukan alarm palsu.
  return 'neutral'
}

/** Label tampilan untuk chip; fallback merapikan id mentah. */
export function flagLabel(flag: string): string {
  if (CLASSIFIER_LABELS[flag]) return CLASSIFIER_LABELS[flag]
  if (flag in FAMILY_LABELS) return FAMILY_LABELS[flag as FlagFamilyId]
  const rating = comedogenicRating(flag)
  if (rating !== null) return `Comedogenic ${rating}/5`
  // Fallback: ganti `-`/`_` dengan spasi dan kapitalisasi ringan.
  return flag.replace(/[-_]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}
