/**
 * MOCK · CR-024 — Katalog admin (produk, impor CSV, laporan sistem, permintaan produk, flag bahan).
 *
 * Aturan keras (04 §0, CR-027):
 * - Backend aktif TIDAK memiliki endpoint untuk seluruh fitur 5c–5g; TIDAK ada
 *   POST/upsert ke `/api/v1`.
 * - Mock HANYA aktif bila `isMockEnabled('admin_catalog') === true`
 *   (VITE_USE_MOCK_DATA=true + VITE_MOCK_FEATURES), dan diblokir di produksi.
 * - Setiap permukaan UI wajib menampilkan badge `MOCK · CR-024` + banner DEMO.
 * - String flag mengacu ke katalog backend aktif (`shared/types/flags.ts`, CR-022);
 *   alasan & sumber wajib diisi untuk severity UI high/caution (02 §4.5).
 */
import { ref } from 'vue'
import { isMockEnabled, MOCK_BADGE_TEXT } from '@/shared/lib/env'
import { assertMockEnabled } from '@/shared/services/mock'
import {
  deriveFlagSeverity,
  KNOWN_FLAG_IDS,
  type FlagSeverity,
} from '@/shared/types/flags'

export const ADMIN_CATALOG_MOCK_BADGE = MOCK_BADGE_TEXT
const STORAGE_KEY = 'areal:mock:admin-catalog:v1'

export type AdminHalalStatus =
  | 'verified'
  | 'label_only'
  | 'not_found'
  | 'unknown'
  | 'needs_review'
  | 'cert_expired'

export type AdminBpomStatus = 'verified' | 'not_found' | 'unknown' | 'needs_review'

export interface IngredientFlagAssignment {
  /** Nama bahan (baris komposisi) yang diberi flag. */
  ingredient: string
  /** String flag/family persis dari katalog backend (CR-022). */
  flag: string
  reason: string
  source: string
}

export interface AdminProductInput {
  name: string
  brand: string
  bpomNumber: string
  halalNumber: string
  halalStatus: AdminHalalStatus
  bpomStatus: AdminBpomStatus
  /** Satu bahan per baris. */
  composition: string[]
  flags: IngredientFlagAssignment[]
}

export interface AdminProduct extends AdminProductInput {
  id: string
  createdAt: string
  updatedAt: string
}

export type SystemReportStatus = 'Terbuka' | 'Diproses' | 'Selesai'

export interface SystemReport {
  id: string
  title: string
  category: string
  productName: string
  requesterEmail: string
  description: string
  /** Catatan bukti foto (mock tidak menyimpan berkas nyata). */
  evidenceNote: string
  status: SystemReportStatus
  note: string
  createdAt: string
  updatedAt: string
}

export type ProductRequestStatus = 'Baru' | 'Diproses' | 'Ditambahkan' | 'Ditolak'

export interface ProductRequest {
  id: string
  productName: string
  brand: string
  bpomNumber: string
  note: string
  requesterCount: number
  requestedAt: string
  status: ProductRequestStatus
  decisionReason: string
}

export interface CsvImportRecord {
  id: string
  fileName: string
  totalRows: number
  validRows: number
  invalidRows: number
  importedAt: string
}

export interface AdminCatalogState {
  products: AdminProduct[]
  reports: SystemReport[]
  requests: ProductRequest[]
  imports: CsvImportRecord[]
}

/** Flag statis dari kontrak backend + contoh parametrik comedogenic. */
export const FLAG_PICKER_OPTIONS: readonly string[] = [
  ...KNOWN_FLAG_IDS,
  'comedogenic_2/5',
  'comedogenic_3/5',
  'comedogenic_4/5',
  'comedogenic_5/5',
]

export function isAdminCatalogMockEnabled(): boolean {
  return isMockEnabled('admin_catalog')
}

/** Alasan & sumber wajib untuk flag dengan severity UI high atau caution. */
export function requiresFlagEvidence(flag: string): boolean {
  const severity: FlagSeverity = deriveFlagSeverity(flag)
  return severity === 'high' || severity === 'caution'
}

export function validateFlagAssignments(
  assignments: readonly IngredientFlagAssignment[],
): string | null {
  for (const item of assignments) {
    if (!item.ingredient.trim() || !item.flag.trim()) {
      return 'Bahan dan flag wajib dipilih.'
    }
    if (requiresFlagEvidence(item.flag) && (!item.reason.trim() || !item.source.trim())) {
      return `Alasan dan sumber wajib diisi untuk flag "${item.flag}".`
    }
  }
  return null
}

function emptyState(): AdminCatalogState {
  return { products: [], reports: [], requests: [], imports: [] }
}

function seedState(): AdminCatalogState {
  const now = '2027-01-01T12:00:00.000Z'
  return {
    products: [
      {
        id: 'prod-1',
        name: 'Hydrating Gentle Cleanser',
        brand: 'AReal Lab',
        bpomNumber: 'NA18231200001',
        halalNumber: 'ID001000001',
        halalStatus: 'verified',
        bpomStatus: 'verified',
        composition: ['Aqua', 'Glycerin', 'Cocamidopropyl Betaine', 'Parfum'],
        flags: [
          {
            ingredient: 'Parfum',
            flag: 'fragrance/perfuming',
            reason: 'Mengandung pewangi tambahan.',
            source: 'ingredient_families.json',
          },
        ],
        createdAt: now,
        updatedAt: now,
      },
      {
        id: 'prod-2',
        name: 'Daily Mineral Sunscreen SPF 30',
        brand: 'AReal Lab',
        bpomNumber: 'NA18231200002',
        halalNumber: '',
        halalStatus: 'needs_review',
        bpomStatus: 'verified',
        composition: ['Zinc Oxide', 'Caprylic/Capric Triglyceride', 'Phenoxyethanol'],
        flags: [],
        createdAt: now,
        updatedAt: now,
      },
    ],
    reports: [
      {
        id: 'rpt-1',
        title: 'Hasil OCR salah membaca nomor BPOM',
        category: 'OCR',
        productName: 'Hydrating Gentle Cleanser',
        requesterEmail: 'user@example.test',
        description: 'Nomor BPOM terbaca sebagai NA182312O0001 (huruf O), bukan angka 0.',
        evidenceNote: 'Bukti foto: tangkapan layar hasil pindai (mock).',
        status: 'Terbuka',
        note: '',
        createdAt: now,
        updatedAt: now,
      },
      {
        id: 'rpt-2',
        title: 'Status halal belum diperbarui',
        category: 'Registrasi',
        productName: 'Daily Mineral Sunscreen SPF 30',
        requesterEmail: 'user2@example.test',
        description: 'Sertifikat BPJPH baru sudah terbit tetapi aplikasi masih menampilkan needs_review.',
        evidenceNote: 'Bukti foto: foto sertifikat (mock).',
        status: 'Diproses',
        note: 'Menunggu verifikasi nomor sertifikat.',
        createdAt: now,
        updatedAt: now,
      },
    ],
    requests: [
      {
        id: 'req-1',
        productName: 'Calming Barrier Cream',
        brand: 'Derma Mock',
        bpomNumber: 'NA18231200099',
        note: 'Produk tidak ditemukan saat dipindai.',
        requesterCount: 4,
        requestedAt: now,
        status: 'Baru',
        decisionReason: '',
      },
      {
        id: 'req-2',
        productName: 'Light Gel Moisturizer',
        brand: 'Derma Mock',
        bpomNumber: '',
        note: 'Label produk sulit dibaca.',
        requesterCount: 2,
        requestedAt: now,
        status: 'Diproses',
        decisionReason: '',
      },
    ],
    imports: [
      {
        id: 'imp-1',
        fileName: 'katalog-contoh.csv',
        totalRows: 3,
        validRows: 2,
        invalidRows: 1,
        importedAt: now,
      },
    ],
  }
}

function load(): AdminCatalogState {
  if (!isAdminCatalogMockEnabled()) return emptyState()
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<AdminCatalogState>
      return {
        products: Array.isArray(parsed.products) ? parsed.products : [],
        reports: Array.isArray(parsed.reports) ? parsed.reports : [],
        requests: Array.isArray(parsed.requests) ? parsed.requests : [],
        imports: Array.isArray(parsed.imports) ? parsed.imports : [],
      }
    }
  } catch {
    // Storage tidak tersedia/rusak: pakai seed in-memory.
  }
  return seedState()
}

const state = ref<AdminCatalogState>(load())

function persist(): void {
  if (!isAdminCatalogMockEnabled()) return
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.value))
  } catch {
    // Abaikan kegagalan storage; state in-memory tetap berlaku.
  }
}

function uid(prefix: string): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`
}

/** State reaktif untuk dibaca UI; selalu kosong bila mock nonaktif. */
export function useAdminCatalogMock() {
  return state
}

export function resetAdminCatalogMock(): void {
  state.value = isAdminCatalogMockEnabled() ? seedState() : emptyState()
  if (isAdminCatalogMockEnabled()) persist()
}

export function upsertProduct(
  input: AdminProductInput,
  id?: string,
): AdminProduct {
  assertMockEnabled('admin_catalog')
  const flagError = validateFlagAssignments(input.flags)
  if (flagError) throw new Error(flagError)
  if (!input.name.trim()) throw new Error('Nama produk wajib diisi.')

  const now = new Date().toISOString()
  const existing = id ? state.value.products.find((p) => p.id === id) : undefined
  if (id && !existing) throw new Error('Produk tidak ditemukan.')

  const product: AdminProduct = {
    ...input,
    name: input.name.trim(),
    brand: input.brand.trim(),
    bpomNumber: input.bpomNumber.trim(),
    halalNumber: input.halalNumber.trim(),
    composition: input.composition.map((item) => item.trim()).filter(Boolean),
    flags: input.flags.map((item) => ({
      ingredient: item.ingredient.trim(),
      flag: item.flag.trim(),
      reason: item.reason.trim(),
      source: item.source.trim(),
    })),
    id: existing?.id ?? uid('prod'),
    createdAt: existing?.createdAt ?? now,
    updatedAt: now,
  }

  state.value.products = existing
    ? state.value.products.map((p) => (p.id === existing.id ? product : p))
    : [product, ...state.value.products]
  persist()
  return product
}

export function deleteProduct(id: string): void {
  assertMockEnabled('admin_catalog')
  if (!state.value.products.some((p) => p.id === id)) {
    throw new Error('Produk tidak ditemukan.')
  }
  state.value.products = state.value.products.filter((p) => p.id !== id)
  persist()
}

export function updateSystemReport(
  id: string,
  status: SystemReportStatus,
  note: string,
): SystemReport {
  assertMockEnabled('admin_catalog')
  const existing = state.value.reports.find((r) => r.id === id)
  if (!existing) throw new Error('Laporan tidak ditemukan.')
  const updated: SystemReport = {
    ...existing,
    status,
    note: note.trim(),
    updatedAt: new Date().toISOString(),
  }
  state.value.reports = state.value.reports.map((r) => (r.id === id ? updated : r))
  persist()
  return updated
}

export function updateProductRequest(
  id: string,
  status: ProductRequestStatus,
  decisionReason = '',
): ProductRequest {
  assertMockEnabled('admin_catalog')
  const existing = state.value.requests.find((r) => r.id === id)
  if (!existing) throw new Error('Permintaan produk tidak ditemukan.')
  if (status === 'Ditolak' && !decisionReason.trim()) {
    throw new Error('Alasan penolakan wajib diisi.')
  }
  const updated: ProductRequest = {
    ...existing,
    status,
    decisionReason: decisionReason.trim(),
  }
  state.value.requests = state.value.requests.map((r) => (r.id === id ? updated : r))
  persist()
  return updated
}

/** Parsing CSV sederhana: `nama,brand,nomor_bpom` per baris. */
export function parseCsvText(text: string): {
  valid: AdminProductInput[]
  invalid: Array<{ rowNumber: number; raw: string; reason: string }>
} {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
  const valid: AdminProductInput[] = []
  const invalid: Array<{ rowNumber: number; raw: string; reason: string }> = []

  lines.forEach((raw, index) => {
    const parts = raw.split(',').map((part) => part.trim())
    const [name, brand, bpomNumber] = parts
    if (!name) {
      invalid.push({ rowNumber: index + 1, raw, reason: 'Nama produk kosong.' })
      return
    }
    if (parts.length < 2 || !brand) {
      invalid.push({ rowNumber: index + 1, raw, reason: 'Brand wajib diisi.' })
      return
    }
    if (bpomNumber && !/^[A-Za-z0-9-]+$/.test(bpomNumber)) {
      invalid.push({ rowNumber: index + 1, raw, reason: 'Format nomor BPOM tidak valid.' })
      return
    }
    valid.push({
      name,
      brand,
      bpomNumber: bpomNumber ?? '',
      halalNumber: '',
      halalStatus: 'unknown',
      bpomStatus: 'unknown',
      composition: [],
      flags: [],
    })
  })

  return { valid, invalid }
}

export function importCsvRows(
  fileName: string,
  valid: readonly AdminProductInput[],
  invalidCount: number,
): CsvImportRecord {
  assertMockEnabled('admin_catalog')
  for (const row of valid) {
    upsertProduct(row)
  }
  return recordCsvImport(fileName, valid.length + invalidCount, valid.length, invalidCount)
}

export function recordCsvImport(
  fileName: string,
  totalRows: number,
  validRows: number,
  invalidRows: number,
): CsvImportRecord {
  assertMockEnabled('admin_catalog')
  const record: CsvImportRecord = {
    id: uid('imp'),
    fileName: fileName.trim() || 'tanpa-nama.csv',
    totalRows,
    validRows,
    invalidRows,
    importedAt: new Date().toISOString(),
  }
  state.value.imports = [record, ...state.value.imports]
  persist()
  return record
}
