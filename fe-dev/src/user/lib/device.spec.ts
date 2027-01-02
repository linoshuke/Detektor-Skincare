import { describe, expect, it } from 'vitest'
import { detectDeviceKind } from './device'

describe('detectDeviceKind (01 §6.1)', () => {
  it('mengklasifikasi Android/iPhone/iPad/iPod sebagai mobile/iPad', () => {
    expect(detectDeviceKind({ userAgent: 'Mozilla Android 14 Pixel', maxTouchPoints: 5 })).toBe('mobile')
    expect(detectDeviceKind({ userAgent: 'Mozilla iPhone', maxTouchPoints: 5 })).toBe('mobile')
    expect(detectDeviceKind({ userAgent: 'Mozilla iPad', maxTouchPoints: 5 })).toBe('mobile')
    expect(detectDeviceKind({ userAgent: 'iPod touch', maxTouchPoints: 5 })).toBe('mobile')
  })

  it('mengenali iPadOS yang menyamar sebagai Mac melalui maxTouchPoints', () => {
    expect(
      detectDeviceKind({
        userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
        maxTouchPoints: 5,
      }),
    ).toBe('mobile')
  })

  it('Mac tanpa sentuh dan Windows/Linux = desktop', () => {
    expect(
      detectDeviceKind({
        userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
        maxTouchPoints: 0,
      }),
    ).toBe('desktop')
    expect(detectDeviceKind({ userAgent: 'Windows NT 10.0', maxTouchPoints: 0 })).toBe('desktop')
    expect(detectDeviceKind({ userAgent: 'X11 Linux x86_64', maxTouchPoints: 0 })).toBe('desktop')
  })
})
