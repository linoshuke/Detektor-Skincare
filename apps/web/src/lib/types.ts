export type Me = {
  uid: string
  email: string | null
  email_verified: boolean
  is_admin: boolean
  is_guest: boolean
  claims: Record<string, unknown>
}

export type AdminUser = {
  uid: string
  email: string | null
  method: string
  created_at_ms: number
  last_sign_in_at_ms: number | null
}

export type AdminUsersResponse = {
  items: AdminUser[]
  next_page_token: string | null
}

export type OcrQuota = {
  limit: number
  used: number
  remaining: number | null
  reset_at: string
}

export type OcrScanUploadResponse = {
  id: string
  check_id: string | null
  media_type: string
  sha256: string
  ocr_text: string
  extracted: Record<string, unknown>
  corrections: Record<string, unknown>
  image: {
    width: number
    height: number
    original_bytes: number
    stored_bytes: number
  }
  quota: OcrQuota
  created_at: string | null
  updated_at: string | null
}
