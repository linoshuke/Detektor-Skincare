import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/services/api', () => ({
  apiFetch: vi.fn(),
}))

import { apiFetch } from '@/shared/services/api'
import { getAdminUsers, getLlmCalls, getLlmModels, getLlmStatus, pingLlm } from './adminApi'

const mockedApiFetch = vi.mocked(apiFetch)

afterEach(() => {
  mockedApiFetch.mockReset()
})

describe('adminApi', () => {
  it('memanggil endpoint status LLM', async () => {
    mockedApiFetch.mockResolvedValueOnce({ enabled: true })
    await getLlmStatus()
    expect(mockedApiFetch).toHaveBeenCalledWith('/api/v1/admin/llm/status')
  })

  it('memanggil ping/model dengan method POST', async () => {
    mockedApiFetch.mockResolvedValue({})
    await pingLlm()
    await getLlmModels()
    expect(mockedApiFetch).toHaveBeenCalledWith('/api/v1/admin/llm/ping', { method: 'POST' })
    expect(mockedApiFetch).toHaveBeenCalledWith('/api/v1/admin/llm/models', { method: 'POST' })
  })

  it('membatasi limit calls dan users ke 1..100', async () => {
    mockedApiFetch.mockResolvedValue({ items: [], limit: 50 })
    await getLlmCalls(999)
    await getAdminUsers(0, 'tok_abc')
    expect(mockedApiFetch).toHaveBeenCalledWith('/api/v1/admin/llm/calls?limit=100')
    expect(mockedApiFetch).toHaveBeenCalledWith('/api/v1/admin/users?limit=1&page_token=tok_abc')
  })
})
