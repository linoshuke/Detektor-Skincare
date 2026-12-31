import { beforeEach, describe, expect, it } from 'vitest'
import { useConsent } from './useConsent'

describe('useConsent — alur modal C1/C2/C3 (02 §3.1)', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('awal: C3 belum disetujui dan draft belum lengkap', () => {
    const c = useConsent()
    expect(c.agreed.value).toBe(false)
    expect(c.draftComplete.value).toBe(false)
    expect(c.modalOpen.value).toBe(false)
  })

  it('Agree ditolak saat C1/C2 belum lengkap; tidak menutup modal/menyimpan', () => {
    const c = useConsent()
    c.openModal()
    expect(c.modalOpen.value).toBe(true)

    c.draftC1.value = true // C2 masih false
    expect(c.draftComplete.value).toBe(false)
    expect(c.agree()).toBe(false)
    expect(c.modalOpen.value).toBe(true)
    expect(c.agreed.value).toBe(false)
    expect(window.localStorage.getItem('areal:consent:v1')).toBeNull()
  })

  it('lengkapi C1+C2 → Agree menyimpan, C3 true, modal tertutup', () => {
    const c = useConsent()
    c.draftC1.value = true
    c.draftC2.value = true
    expect(c.draftComplete.value).toBe(true)

    expect(c.agree()).toBe(true)
    expect(c.modalOpen.value).toBe(false)
    expect(c.agreed.value).toBe(true)

    const raw = window.localStorage.getItem('areal:consent:v1')
    expect(raw).not.toBeNull()
    const parsed = JSON.parse(raw as string)
    expect(parsed.c1).toBe(true)
    expect(parsed.c2).toBe(true)
    expect(typeof parsed.agreedAt).toBe('string')
  })

  it('cancel membuang perubahan draft dan tidak mencabut persetujuan tersimpan', () => {
    const c = useConsent()
    // Persetujuan sudah ada dari tes sebelumnya (singleton).
    expect(c.agreed.value).toBe(true)

    c.openModal()
    expect(c.draftC1.value).toBe(true)
    c.draftC1.value = false // user mengubah draft lalu membatalkan
    c.cancel()

    expect(c.modalOpen.value).toBe(false)
    expect(c.draftC1.value).toBe(true) // dikembalikan ke nilai tersimpan
    expect(c.agreed.value).toBe(true)
  })
})
