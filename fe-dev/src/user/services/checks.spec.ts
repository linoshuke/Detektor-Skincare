import { beforeEach, describe, expect, it, vi } from 'vitest'

const apiFetchMock = vi.fn()

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: (...args: unknown[]) => apiFetchMock(...args) }
})

import {
  candidateBarcode,
  candidateName,
  getCheck,
  listChecks,
  selectCheckCandidate,
} from './checks'

describe('checks service', () => {
  beforeEach(() => apiFetchMock.mockReset())

  it('list checks dengan pagination dan filter halal', async () => {
    apiFetchMock.mockResolvedValueOnce({ items: [], next_offset: null })
    await listChecks({ limit: 10, offset: 20, halalStatus: 'verified' })
    expect(apiFetchMock).toHaveBeenCalledWith(
      '/api/v1/checks?limit=10&offset=20&halal_status=verified',
    )
  })

  it('get check detail', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 'c1' })
    await getCheck('c1')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/checks/c1')
  })

  it('select candidate mengirim selected_barcode', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 'c1' })
    await selectCheckCandidate('c1', 'NA123')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/checks/c1/select-candidate', {
      method: 'POST',
      body: JSON.stringify({ selected_barcode: 'NA123' }),
    })
  })

  it('helper kandidat robust terhadap field nama/barcode', () => {
    expect(candidateBarcode({ barcode: 'B1' })).toBe('B1')
    expect(candidateBarcode({ selected_barcode: 'B2' })).toBe('B2')
    expect(candidateName({ product_name: 'Serum' })).toBe('Serum')
    expect(candidateName({})).toBe('Unnamed product')
  })
})
