import { beforeEach, describe, expect, it, vi } from 'vitest'

const apiFetchMock = vi.fn()

vi.mock('@/shared/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/services/api')>()
  return { ...actual, apiFetch: (...args: unknown[]) => apiFetchMock(...args) }
})

import {
  createChatSession,
  getChatSession,
  listChatSessions,
  sendChatMessage,
} from './chats'

describe('chat API service', () => {
  beforeEach(() => apiFetchMock.mockReset())

  it('lists chat sessions with pagination query', async () => {
    apiFetchMock.mockResolvedValueOnce({ items: [], next_offset: null })
    await listChatSessions(30, 60)
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/chats?limit=30&offset=60')
  })

  it('creates a session with the first query', async () => {
    apiFetchMock.mockResolvedValueOnce({ session: { id: 's1' }, turn: { id: 't1' } })
    await createChatSession('Check this serum')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/chats', {
      method: 'POST',
      body: JSON.stringify({ query: 'Check this serum' }),
    })
  })

  it('gets chat detail by encoded id', async () => {
    apiFetchMock.mockResolvedValueOnce({ id: 's 1', turns: [] })
    await getChatSession('s 1')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/chats/s%201')
  })

  it('posts follow-up messages to the session endpoint', async () => {
    apiFetchMock.mockResolvedValueOnce({ session: { id: 's1' }, turn: { id: 't2' } })
    await sendChatMessage('s1', 'What about PAO?')
    expect(apiFetchMock).toHaveBeenCalledWith('/api/v1/chats/s1/messages', {
      method: 'POST',
      body: JSON.stringify({ query: 'What about PAO?' }),
    })
  })
})
