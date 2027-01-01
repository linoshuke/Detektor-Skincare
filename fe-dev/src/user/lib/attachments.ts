/**
 * Aturan lampiran Fase 4c/U-04 dan batas OCR backend (CR-020).
 *
 * Backend menerima JPEG/PNG/WEBP, maksimal 8 MB dan 20 megapiksel; kuota
 * upload sukses default 10 per user per hari WIB. Bukti:
 * backend/API.md:126-127,199-201; backend/app/config.py:55-63.
 */
import type { OcrQuota } from '../services/ocr'

export const IMAGE_UPLOAD_LIMITS = {
  maxBytes: 8 * 1024 * 1024,
  maxMegapixels: 20,
  acceptedMimeTypes: ['image/jpeg', 'image/png', 'image/webp'] as const,
  acceptedExtensions: ['jpg', 'jpeg', 'png', 'webp'] as const,
} as const

export type AttachmentActionId =
  | 'photos'
  | 'camera'
  | 'pao'
  | 'registration'
  | 'ingredients'

export interface ImageDimensions {
  width: number
  height: number
}

export type ImageValidationErrorCode =
  | 'unsupported-type'
  | 'file-too-large'
  | 'too-many-megapixels'

export type ImageValidationResult =
  | { ok: true }
  | { ok: false; code: ImageValidationErrorCode; message: string }

export function hasAcceptedImageExtension(fileName: string): boolean {
  const extension = fileName.split('.').pop()?.toLowerCase() ?? ''
  return (IMAGE_UPLOAD_LIMITS.acceptedExtensions as readonly string[]).includes(extension)
}

export function isAcceptedImageType(file: File): boolean {
  if ((IMAGE_UPLOAD_LIMITS.acceptedMimeTypes as readonly string[]).includes(file.type)) {
    return true
  }
  // Beberapa OS/browser dapat mengosongkan MIME untuk file gambar lokal.
  return !file.type.startsWith('image/') && hasAcceptedImageExtension(file.name)
}

export function validateImageFile(
  file: File,
  dimensions: ImageDimensions | null = null,
): ImageValidationResult {
  if (!isAcceptedImageType(file)) {
    return {
      ok: false,
      code: 'unsupported-type',
      message: 'Use a JPEG, PNG, or WEBP image. HEIC is not supported.',
    }
  }

  if (file.size > IMAGE_UPLOAD_LIMITS.maxBytes) {
    return {
      ok: false,
      code: 'file-too-large',
      message: 'Image must be 8 MB or smaller.',
    }
  }

  if (dimensions) {
    const megapixels = (dimensions.width * dimensions.height) / 1_000_000
    if (megapixels > IMAGE_UPLOAD_LIMITS.maxMegapixels) {
      return {
        ok: false,
        code: 'too-many-megapixels',
        message: 'Image must be 20 megapixels or smaller.',
      }
    }
  }

  return { ok: true }
}

export function readImageDimensions(file: File): Promise<ImageDimensions> {
  return new Promise((resolve, reject) => {
    if (typeof createImageBitmap === 'function') {
      createImageBitmap(file)
        .then((bitmap) => {
          const dimensions = { width: bitmap.width, height: bitmap.height }
          bitmap.close?.()
          resolve(dimensions)
        })
        .catch(reject)
      return
    }

    if (typeof Image === 'undefined' || typeof URL === 'undefined') {
      reject(new Error('Image dimension reading is not available in this environment.'))
      return
    }

    const objectUrl = URL.createObjectURL(file)
    const image = new Image()
    image.onload = () => {
      URL.revokeObjectURL(objectUrl)
      resolve({ width: image.naturalWidth, height: image.naturalHeight })
    }
    image.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('The selected image could not be read.'))
    }
    image.src = objectUrl
  })
}

export function quotaRemaining(quota: OcrQuota | null | undefined): number | null {
  if (!quota) return null
  if (typeof quota.remaining === 'number' && Number.isFinite(quota.remaining)) {
    return Math.max(0, quota.remaining)
  }
  if (Number.isFinite(quota.limit) && Number.isFinite(quota.used)) {
    return Math.max(0, quota.limit - quota.used)
  }
  return null
}

export function isQuotaExhausted(quota: OcrQuota | null | undefined): boolean {
  return quotaRemaining(quota) === 0
}

export function quotaExhaustedMessage(quota: OcrQuota | null | undefined): string {
  const resetAt = quota?.reset_at ? new Date(quota.reset_at) : null
  const resetLabel =
    resetAt && !Number.isNaN(resetAt.getTime())
      ? ` Try again after ${resetAt.toLocaleString()}.`
      : ' Try again after the daily reset at 00:00 WIB.'
  return `Today's 10 image uploads have been used.${resetLabel}`
}

/**
 * Aksi non-OCR pada sheet diperlakukan sebagai shortcut pertanyaan agar
 * tetap memakai POST /chats dan tidak membuat endpoint/mock baru.
 */
export function attachmentPrompt(action: Exclude<AttachmentActionId, 'photos' | 'camera'>): string {
  switch (action) {
    case 'pao':
      return 'How long can I use this product after opening (PAO)?'
    case 'registration':
      return 'Check the BPOM and BPJPH registration status for this product.'
    case 'ingredients':
      return 'Check this ingredient list for the key ingredients and flags.'
  }
}
