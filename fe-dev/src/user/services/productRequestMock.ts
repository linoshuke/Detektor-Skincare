/**
 * MOCK · CR-024 — Product request note.
 *
 * Fitur ini TIDAK memiliki endpoint backend. Modul ini hanya dipakai ketika
 * `VITE_USE_MOCK_DATA=true` dan fitur `product_requests` aktif (CR-027).
 * Data disimpan di localStorage perangkat, bukan dikirim ke server.
 */
import { isMockEnabled, MOCK_BADGE_TEXT } from '@/shared/lib/env'

export const PRODUCT_REQUEST_MOCK_BADGE = MOCK_BADGE_TEXT
const STORAGE_KEY = 'areal:mock:product-requests:v1'

export interface ProductRequestDraft {
  productName: string
  brand?: string
  bpomNumber?: string
  note?: string
  photoName?: string
}

export interface ProductRequestRecord extends ProductRequestDraft {
  id: string
  status: 'Baru'
  createdAt: string
}

export function isProductRequestMockEnabled(): boolean {
  return isMockEnabled('product_requests')
}

export function listMockProductRequests(): ProductRequestRecord[] {
  if (!isProductRequestMockEnabled()) return []
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? (parsed as ProductRequestRecord[]) : []
  } catch {
    return []
  }
}

export function createMockProductRequest(
  draft: ProductRequestDraft,
): ProductRequestRecord {
  const record: ProductRequestRecord = {
    id: `mock-pr-${Date.now()}`,
    status: 'Baru',
    createdAt: new Date().toISOString(),
    productName: draft.productName,
    brand: draft.brand ?? '',
    bpomNumber: draft.bpomNumber ?? '',
    note: draft.note ?? '',
    photoName: draft.photoName ?? '',
  }
  const items = listMockProductRequests()
  items.unshift(record)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, 50)))
  return record
}
