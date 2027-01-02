import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Idle timeout admin 30 menit (01 §4, CR-017 — gap server; murni frontend).
 * Aktivitas pengguna (pointer, keyboard, scroll, sentuh) menyegarkan timer.
 */

export const ADMIN_IDLE_TIMEOUT_MS = 30 * 60 * 1000

const ACTIVITY_EVENTS = [
  'mousemove',
  'mousedown',
  'keydown',
  'touchstart',
  'scroll',
  'wheel',
  'click',
] as const

export interface IdleController {
  start: () => void
  stop: () => void
  /** Segarkan timer seolah ada aktivitas. */
  poke: () => void
}

/**
 * Controller bebas framework agar mudah diuji dengan fake timers.
 * `target` default ke `window`; bisa diinjeksikan EventTarget lain.
 */
export function createIdleController(
  timeoutMs: number,
  onIdle: () => void,
  target: EventTarget | undefined = typeof window === 'undefined' ? undefined : window,
): IdleController {
  let timer: ReturnType<typeof setTimeout> | null = null
  let stopped = true

  const clear = (): void => {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }

  const arm = (): void => {
    clear()
    timer = setTimeout(() => {
      if (!stopped) onIdle()
    }, timeoutMs)
  }

  const handleActivity = (): void => {
    if (!stopped) arm()
  }

  return {
    start() {
      if (!stopped) return
      stopped = false
      if (target) {
        for (const eventName of ACTIVITY_EVENTS) {
          target.addEventListener(eventName, handleActivity, { passive: true })
        }
      }
      arm()
    },
    stop() {
      stopped = true
      clear()
      if (target) {
        for (const eventName of ACTIVITY_EVENTS) {
          target.removeEventListener(eventName, handleActivity)
        }
      }
    },
    poke() {
      if (!stopped) arm()
    },
  }
}

/** Versi composable yang otomatis start/stop mengikuti lifecycle komponen. */
export function useIdleTimeout(timeoutMs: number, onIdle: () => void): IdleController {
  const controller = createIdleController(timeoutMs, onIdle)
  onMounted(controller.start)
  onBeforeUnmount(controller.stop)
  return controller
}
