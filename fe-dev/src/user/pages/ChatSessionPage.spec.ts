import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ChatSessionPage from './ChatSessionPage.vue'
import type { ChatSessionDetail, ChatTurnResponse } from '../services/chats'

const getChatSessionMock = vi.fn()
const sendChatMessageMock = vi.fn()

vi.mock('../services/chats', () => ({
  getChatSession: (...args: unknown[]) => getChatSessionMock(...args),
  sendChatMessage: (...args: unknown[]) => sendChatMessageMock(...args),
  listChatSessions: vi.fn().mockResolvedValue({ items: [] }),
}))

vi.mock('../services/checks', () => ({
  getCheck: vi.fn().mockRejectedValue(new Error('Report hydration is not required for this test.')),
  selectCheckCandidate: vi.fn(),
}))

function turn(overrides: Partial<ChatSessionDetail['turns'][number]> = {}) {
  return {
    id: 'turn-1',
    session_id: 'session-1',
    context_check_id: null,
    status: 'completed',
    source: 'searched',
    query: 'First question',
    intents: [],
    verdict: null,
    missing_data: [],
    hitl: null,
    error: null,
    reply: 'First answer',
    follow_ups: [],
    created_at: null,
    updated_at: null,
    completed_at: null,
    ...overrides,
  }
}

async function mountSession() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/chat/:id', component: ChatSessionPage },
      { path: '/scan', component: { template: '<div />' } },
    ],
  })
  await router.push('/chat/session-1')
  await router.isReady()
  const wrapper = mount(ChatSessionPage, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('ChatSessionPage minimal thread', () => {
  beforeEach(() => {
    getChatSessionMock.mockReset()
    sendChatMessageMock.mockReset()
    getChatSessionMock.mockResolvedValue({
      id: 'session-1',
      title: 'Cream',
      created_at: null,
      updated_at: null,
      turns: [turn()],
    } satisfies ChatSessionDetail)
  })

  it('loads and renders existing turns', async () => {
    const wrapper = await mountSession()
    expect(getChatSessionMock).toHaveBeenCalledWith('session-1')
    expect(wrapper.text()).toContain('First question')
    expect(wrapper.text()).toContain('First answer')
  })

  it('sends a follow-up and appends the returned turn', async () => {
    const response: ChatTurnResponse = {
      session: { id: 'session-1', title: 'Cream', created_at: null, updated_at: null },
      turn: turn({
        id: 'turn-2',
        query: 'What about PAO?',
        reply: 'Use within 12 months after opening.',
      }),
    }
    sendChatMessageMock.mockResolvedValue(response)

    const wrapper = await mountSession()
    await wrapper.find('textarea').setValue('What about PAO?')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(sendChatMessageMock).toHaveBeenCalledWith('session-1', 'What about PAO?')
    expect(wrapper.text()).toContain('What about PAO?')
    expect(wrapper.text()).toContain('Use within 12 months after opening.')
  })
})
