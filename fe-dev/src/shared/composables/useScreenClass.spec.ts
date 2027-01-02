import { afterEach, describe, expect, it } from 'vitest'
import {
  ADMIN_MIN_SHORT_SIDE,
  DESKTOP_MIN_WIDTH,
  TABLET_MIN_WIDTH,
  evaluateAdminScreen,
  resolveScreenClass,
  useScreenClass,
} from './useScreenClass'

describe('resolveScreenClass (03 §5.1)', () => {
  it('mengklasifikasikan mobile/tablet/desktop pada batas 744 dan 1280', () => {
    expect(resolveScreenClass(390)).toBe('mobile')
    expect(resolveScreenClass(TABLET_MIN_WIDTH - 1)).toBe('mobile')
    expect(resolveScreenClass(TABLET_MIN_WIDTH)).toBe('tablet')
    expect(resolveScreenClass(834)).toBe('tablet')
    expect(resolveScreenClass(DESKTOP_MIN_WIDTH - 1)).toBe('tablet')
    expect(resolveScreenClass(DESKTOP_MIN_WIDTH)).toBe('desktop')
    expect(resolveScreenClass(1440)).toBe('desktop')
  })
})

describe('evaluateAdminScreen (01 §5)', () => {
  it('menolak ponsel portrait 390x844', () => {
    expect(evaluateAdminScreen(390, 390, 844)).toBe(false)
  })

  it('MENOLAK ponsel landscape meski viewport >= 744 karena sisi pendek layar 390', () => {
    // iPhone/Android landscape: innerWidth bisa 844, tetapi layar fisik 390x844.
    expect(evaluateAdminScreen(844, 390, 844)).toBe(false)
    expect(evaluateAdminScreen(844, 844, 390)).toBe(false)
  })

  it('mengizinkan iPad portrait 834 dan landscape 1194 (sisi pendek 834)', () => {
    expect(evaluateAdminScreen(834, 834, 1194)).toBe(true)
    expect(evaluateAdminScreen(1194, 834, 1194)).toBe(true)
  })

  it('mengizinkan tepat di batas 744 dan menolak 743', () => {
    expect(evaluateAdminScreen(744, 744, 1024)).toBe(true)
    expect(evaluateAdminScreen(743, 744, 1024)).toBe(false)
  })

  it('mengizinkan desktop 1440x900', () => {
    expect(evaluateAdminScreen(1440, 1440, 900)).toBe(true)
  })

  it('memakai ambang sisi pendek 744 yang stabil', () => {
    expect(ADMIN_MIN_SHORT_SIDE).toBe(744)
  })
})

describe('useScreenClass reaktif (happy-dom)', () => {
  afterEach(() => {
    // Kembalikan ke ukuran default happy-dom agar tidak bocor ke tes lain.
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 })
    window.dispatchEvent(new Event('resize'))
  })

  it('memperbarui screenClass saat resize ke lebar mobile', () => {
    const screen = useScreenClass()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 390 })
    window.dispatchEvent(new Event('resize'))
    expect(screen.screenClass.value).toBe('mobile')
    expect(screen.viewportWidth.value).toBe(390)
  })

  it('memperbarui screenClass ke desktop pada 1440', () => {
    const screen = useScreenClass()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1440 })
    window.dispatchEvent(new Event('resize'))
    expect(screen.screenClass.value).toBe('desktop')
  })
})
