import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ADMIN_IDLE_TIMEOUT_MS, createIdleController } from './useIdleTimeout'

describe('createIdleController (CR-017 idle admin 30 menit)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('memakai tepat 30 menit sebagai default', () => {
    expect(ADMIN_IDLE_TIMEOUT_MS).toBe(30 * 60 * 1000)
  })

  it('memanggil onIdle setelah timeout tanpa aktivitas', () => {
    const onIdle = vi.fn()
    const target = new EventTarget()
    const controller = createIdleController(1000, onIdle, target)
    controller.start()

    vi.advanceTimersByTime(999)
    expect(onIdle).not.toHaveBeenCalled()

    vi.advanceTimersByTime(1)
    expect(onIdle).toHaveBeenCalledTimes(1)

    controller.stop()
  })

  it('aktivitas (event) menyegarkan timer', () => {
    const onIdle = vi.fn()
    const target = new EventTarget()
    const controller = createIdleController(1000, onIdle, target)
    controller.start()

    vi.advanceTimersByTime(600)
    target.dispatchEvent(new Event('keydown'))

    vi.advanceTimersByTime(900) // total 1500, tetapi timer di-reset pada 600 -> deadline 1600
    expect(onIdle).not.toHaveBeenCalled()

    vi.advanceTimersByTime(200)
    expect(onIdle).toHaveBeenCalledTimes(1)

    controller.stop()
  })

  it('poke() menyegarkan timer; stop() membatalkan', () => {
    const onIdle = vi.fn()
    const controller = createIdleController(1000, onIdle, new EventTarget())
    controller.start()

    vi.advanceTimersByTime(800)
    controller.poke()
    vi.advanceTimersByTime(900)
    expect(onIdle).not.toHaveBeenCalled()

    controller.stop()
    vi.advanceTimersByTime(5000)
    expect(onIdle).not.toHaveBeenCalled()
  })
})
