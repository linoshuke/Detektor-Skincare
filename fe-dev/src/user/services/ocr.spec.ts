import { beforeEach, describe, expect, it, vi } from 'vitest'

const apiFetchMock = vi.fn()

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: (...args: unknown[]) => apiFetchMock(...args) }
})

import {
  createCheckFromOcrScan,
  getOcrQuota,
  updateOcrScan,
  uploadOcrScan,
} from './ocr'

describe('OCR service', () => {
  beforeEach(() => apiFetchMock.mockReset())

  it('mengambil quota', async () => {
    apiFetchMock.mockResolvedValueOnce({ limit: 10, used: 1, remaining: 9 })
    const quota = await getOcrQuota()
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/checks/ocr-scans/quota')
    expect(quota.remaining).toBe(9)
  })

  it('upload multipart dengan field image', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 'scan-1' })
    const file = new File(['image-bytes'], 'label.png', { type: 'image/png' })
    await uploadOcrScan(file, 'label.png')

    const [path, init] = apiFetchMock.mock.calls[0]
    expect(path).toBe('/api/v1/checks/ocr-scans')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    const uploaded = (init.body as FormData).get('image') as File
    expect(uploaded.name).toBe(file.name)
    expect(uploaded.type).toBe(file.type)
    expect(uploaded.size).toBe(file.size)
  })

  it('PATCH koreksi field', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 'scan-1' })
    await updateOcrScan('scan-1', { brand: 'Wardah', pao_months: 12 })
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/checks/ocr-scans/scan-1', {
      method: 'PATCH',
      body: JSON.stringify({ brand: 'Wardah', pao_months: 12 }),
    })
  })

  it('membuat check dari scan', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 'check-1' })
    await createCheckFromOcrScan('scan-1')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/checks/ocr-scans/scan-1/checks', {
      method: 'POST',
    })
  })
})
