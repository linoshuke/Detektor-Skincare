/**
 * Deteksi perangkat untuk alur scan (01 §6.1, 02 §3.2).
 *
 * PENTING: jenis perangkat tidak ditentukan dari lebar layar. iPad landscape
 * bisa >=1280 px dan desktop window bisa sempit. Aturan memakai UA + sentuh.
 */

export type DeviceKind = 'mobile' | 'desktop'

export interface DeviceSignals {
  userAgent?: string
  maxTouchPoints?: number
}

export function detectDeviceKind(signals: DeviceSignals = {}): DeviceKind {
  const userAgent =
    signals.userAgent ?? (typeof navigator === 'undefined' ? '' : navigator.userAgent)
  const maxTouchPoints =
    signals.maxTouchPoints ??
    (typeof navigator === 'undefined' ? 0 : navigator.maxTouchPoints || 0)

  if (/Android|iPhone|iPad|iPod/i.test(userAgent)) return 'mobile'

  // iPadOS 13+ menyamar sebagai Macintosh, tetapi memiliki layar sentuh.
  if (/Macintosh/i.test(userAgent) && maxTouchPoints > 1) return 'mobile'

  return 'desktop'
}

export function isCameraApiAvailable(): boolean {
  return (
    typeof navigator !== 'undefined' &&
    typeof navigator.mediaDevices?.getUserMedia === 'function'
  )
}

export function isScreenCaptureAvailable(): boolean {
  return (
    typeof navigator !== 'undefined' &&
    typeof navigator.mediaDevices?.getDisplayMedia === 'function'
  )
}

export function isBarcodeDetectorAvailable(): boolean {
  return typeof window !== 'undefined' && 'BarcodeDetector' in window
}
