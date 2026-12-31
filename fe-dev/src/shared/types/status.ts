/**
 * Status produk — kontrak enum backend (CR-021).
 *
 * Sumber: backend/agent/schemas.py:56-87, backend/app/routers/checks.py,
 * dan docs/fe-dev/01_PRODUCT_REQUIREMENT.md §6.4.
 *
 * PENTING: tidak ada `haram`, `revoked`, `registered`, atau `unverified`.
 * `unknown`/`not_found`/`needs_review` ditampilkan sebagai "Belum terverifikasi"
 * (nada warning), BUKAN klaim Haram/Revoked.
 */

export type HalalStatus =
  | 'verified'
  | 'label_only'
  | 'not_found'
  | 'unknown'
  | 'needs_review'
  | 'cert_expired'

export type BpomStatus = 'verified' | 'not_found' | 'unknown' | 'needs_review'

/** `per_side` dipakai verdict comparison, bukan status badge tunggal. */
export type ComparisonStatus = 'per_side'

export type ProductStatusKind = 'halal' | 'bpom'

/** Nada visual selaras 03_DESIGN_SPEC.md §2.2. */
export type StatusTone = 'success' | 'warning' | 'danger' | 'neutral'

export interface StatusCopy {
  /** Label badge ringkas (copy produk). */
  badge: { en: string; id: string }
  /** Label presisi berdasarkan enum (untuk tooltip/admin). */
  detailed: { en: string; id: string }
  tone: StatusTone
}

const copy = (
  badgeEn: string,
  badgeId: string,
  detailedEn: string,
  detailedId: string,
  tone: StatusTone,
): StatusCopy => ({
  badge: { en: badgeEn, id: badgeId },
  detailed: { en: detailedEn, id: detailedId },
  tone,
})

/**
 * Pemetaan Halal. Nada `cert_expired` mengikuti 03 §2.2 (danger, dengan
 * penjelasan). CATATAN DISKREPANSI: 01 §6.4 menyebut cert_expired bernada
 * kuning; implementasi Fase 3 mengikuti otoritas visual 03 §2.2 dan dicatat
 * di 05_BACKLOGS.md LOG-034 untuk konfirmasi Product Owner.
 */
export const HALAL_STATUS_META: Record<HalalStatus, StatusCopy> = {
  verified: copy('Verified', 'Terverifikasi', 'Halal verified', 'Halal terverifikasi', 'success'),
  label_only: copy(
    'Label only',
    'Hanya label',
    'Halal label only',
    'Hanya label Halal tertera',
    'warning',
  ),
  not_found: copy(
    'Unverified',
    'Belum terverifikasi',
    'Halal certificate not found',
    'Sertifikat Halal tidak ditemukan',
    'warning',
  ),
  unknown: copy('Unverified', 'Belum terverifikasi', 'Halal status unknown', 'Status Halal tidak diketahui', 'warning'),
  needs_review: copy(
    'Unverified',
    'Belum terverifikasi',
    'Halal needs review',
    'Halal perlu tinjauan',
    'warning',
  ),
  cert_expired: copy(
    'Expired',
    'Kedaluwarsa',
    'Halal certificate expired',
    'Sertifikat Halal kedaluwarsa',
    'danger',
  ),
}

export const BPOM_STATUS_META: Record<BpomStatus, StatusCopy> = {
  verified: copy('Verified', 'Terverifikasi', 'BPOM notification verified', 'Notifikasi BPOM terverifikasi', 'success'),
  not_found: copy(
    'Unverified',
    'Belum terverifikasi',
    'BPOM notification not found',
    'Notifikasi BPOM tidak ditemukan',
    'warning',
  ),
  unknown: copy('Unverified', 'Belum terverifikasi', 'BPOM status unknown', 'Status BPOM tidak diketahui', 'warning'),
  needs_review: copy(
    'Unverified',
    'Belum terverifikasi',
    'BPOM needs review',
    'BPOM perlu tinjauan',
    'warning',
  ),
}

export function isHalalStatus(value: string): value is HalalStatus {
  return Object.prototype.hasOwnProperty.call(HALAL_STATUS_META, value)
}

export function isBpomStatus(value: string): value is BpomStatus {
  return Object.prototype.hasOwnProperty.call(BPOM_STATUS_META, value)
}

/** Ambil metadata; status tak dikenal jatuh ke netral agar tidak salah klaim. */
export function resolveStatusMeta(
  kind: ProductStatusKind,
  status: string,
): StatusCopy | null {
  if (kind === 'halal' && isHalalStatus(status)) return HALAL_STATUS_META[status]
  if (kind === 'bpom' && isBpomStatus(status)) return BPOM_STATUS_META[status]
  return null
}
