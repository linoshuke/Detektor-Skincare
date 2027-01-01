import { beforeEach, describe, expect, it, vi } from 'vitest'

const envState = vi.hoisted(() => ({ enabled: false }))

vi.mock('@/shared/lib/env', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/lib/env')>()
  return {
    ...actual,
    isMockEnabled: (feature: string) =>
      envState.enabled && feature === 'admin_catalog',
    useMockData: envState.enabled,
  }
})

import {
  deleteProduct,
  importCsvRows,
  isAdminCatalogMockEnabled,
  parseCsvText,
  resetAdminCatalogMock,
  updateProductRequest,
  updateSystemReport,
  upsertProduct,
  useAdminCatalogMock,
  validateFlagAssignments,
} from './adminCatalogMock'

beforeEach(() => {
  localStorage.clear()
  envState.enabled = false
  resetAdminCatalogMock()
})

describe('adminCatalogMock — gerbang CR-024/CR-027', () => {
  it('mock nonaktif → state kosong dan mutasi ditolak', () => {
    expect(isAdminCatalogMockEnabled()).toBe(false)
    expect(useAdminCatalogMock().value).toEqual({
      products: [],
      reports: [],
      requests: [],
      imports: [],
    })
    expect(() =>
      upsertProduct({
        name: 'X',
        brand: 'Y',
        bpomNumber: '',
        halalNumber: '',
        halalStatus: 'unknown',
        bpomStatus: 'unknown',
        composition: [],
        flags: [],
      }),
    ).toThrow(/Mock "admin_catalog" nonaktif/)
  })

  it('mock aktif → seed lokal, CRUD produk, dan persistensi localStorage', () => {
    envState.enabled = true
    resetAdminCatalogMock()
    expect(isAdminCatalogMockEnabled()).toBe(true)
    expect(useAdminCatalogMock().value.products.length).toBeGreaterThan(0)

    const created = upsertProduct({
      name: 'Barrier Serum',
      brand: 'AReal Lab',
      bpomNumber: 'NA18231200077',
      halalNumber: '',
      halalStatus: 'needs_review',
      bpomStatus: 'unknown',
      composition: ['Aqua', 'Niacinamide'],
      flags: [],
    })
    expect(useAdminCatalogMock().value.products[0]?.id).toBe(created.id)
    expect(localStorage.getItem('areal:mock:admin-catalog:v1')).toContain('Barrier Serum')

    upsertProduct(
      {
        ...created,
        name: 'Barrier Serum v2',
      },
      created.id,
    )
    expect(useAdminCatalogMock().value.products.filter((p) => p.id === created.id)).toHaveLength(1)
    expect(useAdminCatalogMock().value.products.find((p) => p.id === created.id)?.name).toBe(
      'Barrier Serum v2',
    )

    deleteProduct(created.id)
    expect(useAdminCatalogMock().value.products.some((p) => p.id === created.id)).toBe(false)
  })

  it('flag high/caution mewajibkan alasan dan sumber (02 §4.5)', () => {
    expect(
      validateFlagAssignments([
        {
          ingredient: 'Parfum',
          flag: 'fragrance/perfuming',
          reason: '',
          source: '',
        },
      ]),
    ).toMatch(/Alasan dan sumber wajib/)

    expect(
      validateFlagAssignments([
        {
          ingredient: 'Parfum',
          flag: 'fragrance/perfuming',
          reason: 'Pewangi tambahan',
          source: 'ingredient_families.json',
        },
      ]),
    ).toBeNull()
  })

  it('parseCsvText memisahkan baris valid dan invalid', () => {
    const result = parseCsvText([
      'Cleanser,AReal Lab,NA18231200001',
      'No Brand,,NA18231200002',
      'Bad BPOM,AReal Lab,NA 123',
      'Moisturizer,AReal Lab',
    ].join('\n'))
    expect(result.valid).toHaveLength(2)
    expect(result.invalid).toHaveLength(2)
    expect(result.invalid[0]?.reason).toMatch(/Brand wajib/)
    expect(result.invalid[1]?.reason).toMatch(/Format nomor BPOM/)
  })

  it('importCsvRows menambahkan produk valid dan mencatat riwayat', () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const { valid, invalid } = parseCsvText('Gel Cleanser,AReal Lab,NA18231200088\n,AReal Lab,')
    const before = useAdminCatalogMock().value.products.length
    const record = importCsvRows('katalog.csv', valid, invalid.length)
    expect(record).toMatchObject({ totalRows: 2, validRows: 1, invalidRows: 1 })
    expect(useAdminCatalogMock().value.products.length).toBe(before + 1)
    expect(useAdminCatalogMock().value.imports[0]?.id).toBe(record.id)
  })

  it('status laporan maju Terbuka → Diproses → Selesai dengan catatan', () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const report = useAdminCatalogMock().value.reports.find((r) => r.status === 'Terbuka')
    expect(report).toBeDefined()
    const updated = updateSystemReport(report!.id, 'Diproses', 'Sedang diverifikasi')
    expect(updated.status).toBe('Diproses')
    expect(updated.note).toBe('Sedang diverifikasi')
  })

  it('permintaan produk menolak tanpa alasan dan mencatat keputusan', () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const request = useAdminCatalogMock().value.requests.find((r) => r.status === 'Baru')
    expect(request).toBeDefined()
    expect(() => updateProductRequest(request!.id, 'Ditolak')).toThrow(/Alasan penolakan/)
    const rejected = updateProductRequest(request!.id, 'Ditolak', 'BPOM tidak ditemukan')
    expect(rejected.status).toBe('Ditolak')
    expect(rejected.decisionReason).toBe('BPOM tidak ditemukan')
  })
})
