import { ref } from 'vue'

/**
 * Draft gambar lintas-route dari AttachmentSheet (4c) ke alur scan/OCR (4d).
 * File tidak diunggah di 4c; composable ini hanya menjaga pilihan user dan
 * preview lokal sampai halaman scan mengambil alih.
 */
const pendingImage = ref<File | null>(null)
const previewUrl = ref<string | null>(null)

export function useScanDraft() {
  function setImage(file: File): void {
    if (previewUrl.value && typeof URL !== 'undefined') {
      URL.revokeObjectURL(previewUrl.value)
    }
    pendingImage.value = file
    previewUrl.value = typeof URL !== 'undefined' ? URL.createObjectURL(file) : null
  }

  function clear(): void {
    if (previewUrl.value && typeof URL !== 'undefined') {
      URL.revokeObjectURL(previewUrl.value)
    }
    pendingImage.value = null
    previewUrl.value = null
  }

  return { pendingImage, previewUrl, setImage, clear }
}
