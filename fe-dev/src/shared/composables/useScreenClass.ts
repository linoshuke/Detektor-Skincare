import { computed, ref, type ComputedRef, type Ref } from 'vue'

/**
 * Aturan layar 01_PRODUCT_REQUIREMENT.md §5 dan breakpoint 03 §5.1:
 * - mobile  < 744
 * - tablet  744–1279
 * - desktop >= 1280
 *
 * Guard admin lolos HANYA jika lebar viewport >= 744 DAN sisi terpendek
 * layar perangkat >= 744, supaya ponsel landscape (viewport bisa >744
 * tetapi sisi pendek layar tetap ~390) tidak lolos.
 */

export const TABLET_MIN_WIDTH = 744
export const DESKTOP_MIN_WIDTH = 1280
export const ADMIN_MIN_SHORT_SIDE = 744

export type ScreenClass = 'mobile' | 'tablet' | 'desktop'

export function resolveScreenClass(viewportWidth: number): ScreenClass {
  if (viewportWidth >= DESKTOP_MIN_WIDTH) return 'desktop'
  if (viewportWidth >= TABLET_MIN_WIDTH) return 'tablet'
  return 'mobile'
}

/**
 * Evaluasi murni kelayakan layar admin.
 * @param viewportWidth lebar viewport saat ini (`window.innerWidth`)
 * @param deviceScreenWidth `window.screen.width`
 * @param deviceScreenHeight `window.screen.height`
 */
export function evaluateAdminScreen(
  viewportWidth: number,
  deviceScreenWidth: number,
  deviceScreenHeight: number,
): boolean {
  if (!Number.isFinite(viewportWidth) || viewportWidth < TABLET_MIN_WIDTH) return false
  const shortestDeviceSide = Math.min(deviceScreenWidth, deviceScreenHeight)
  return Number.isFinite(shortestDeviceSide) && shortestDeviceSide >= ADMIN_MIN_SHORT_SIDE
}

function readViewportWidth(): number {
  return typeof window === 'undefined' ? DESKTOP_MIN_WIDTH : window.innerWidth
}
function readViewportHeight(): number {
  return typeof window === 'undefined' ? 900 : window.innerHeight
}
function readScreenWidth(): number {
  return typeof window === 'undefined' ? DESKTOP_MIN_WIDTH : window.screen.width
}
function readScreenHeight(): number {
  return typeof window === 'undefined' ? 900 : window.screen.height
}

// State singleton tingkat aplikasi: satu listener resize untuk seluruh app.
const viewportWidth = ref<number>(readViewportWidth())
const viewportHeight = ref<number>(readViewportHeight())
const screenWidth = ref<number>(readScreenWidth())
const screenHeight = ref<number>(readScreenHeight())

let listenerStarted = false

function syncFromWindow(): void {
  viewportWidth.value = readViewportWidth()
  viewportHeight.value = readViewportHeight()
  screenWidth.value = readScreenWidth()
  screenHeight.value = readScreenHeight()
}

function ensureListener(): void {
  if (listenerStarted || typeof window === 'undefined') return
  listenerStarted = true
  syncFromWindow()
  window.addEventListener('resize', syncFromWindow, { passive: true })
  window.addEventListener('orientationchange', syncFromWindow, { passive: true })
}

export interface ScreenClassApi {
  viewportWidth: Ref<number>
  viewportHeight: Ref<number>
  screenWidth: Ref<number>
  screenHeight: Ref<number>
  screenClass: ComputedRef<ScreenClass>
  isAdminScreenAllowed: ComputedRef<boolean>
  /** Baca ulang dimensi dari window (dipanggil guard setelah navigasi). */
  sync: () => void
}

/** Dipakai di setup komponen DAN di dalam router guard (tanpa lifecycle hook). */
export function useScreenClass(): ScreenClassApi {
  ensureListener()
  const screenClass = computed<ScreenClass>(() => resolveScreenClass(viewportWidth.value))
  const isAdminScreenAllowed = computed<boolean>(() =>
    evaluateAdminScreen(viewportWidth.value, screenWidth.value, screenHeight.value),
  )
  return {
    viewportWidth,
    viewportHeight,
    screenWidth,
    screenHeight,
    screenClass,
    isAdminScreenAllowed,
    sync: syncFromWindow,
  }
}
