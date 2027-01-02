import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ChatHomePage from './ChatHomePage.vue'
import SuggestionCard from '../components/SuggestionCard.vue'
import { ApiError } from '@/shared/services/api'

vi.mock('../services/chats', () => ({
  createChatSession: vi.fn(),
  listChatSessions: vi.fn().mockResolvedValue({ items: [] }),
}))

import { createChatSession } from '../services/chats'

const createChatMock = vi.mocked(createChatSession)

async function mountHome() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/chat/:id', component: { template: '<div />' } },
      { path: '/scan', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  await router.isReady()
  const push = vi.spyOn(router, 'push')
  const wrapper = mount(ChatHomePage, { global: { plugins: [router] } })
  return { wrapper, push }
}

describe('ChatHomePage (Fase 4c)', () => {
  beforeEach(() => {
    createChatMock.mockReset()
    createChatMock.mockResolvedValue({
      session: { id: 'session-1', title: 'Test', created_at: null, updated_at: null },
      turn: {
        id: 'turn-1',
        session_id: 'session-1',
        context_check_id: null,
        status: 'completed',
        source: 'searched',
        query: 'Test',
        intents: [],
        verdict: null,
        missing_data: [],
        hitl: null,
        error: null,
        reply: 'Answer',
        follow_ups: [],
        created_at: null,
        updated_at: null,
        completed_at: null,
      },
    })
  })

  it('renders hero, four suggestions, scan promo, composer, and disclaimer', async () => {
    const { wrapper } = await mountHome()
    const text = wrapper.text()
    expect(text).toContain('What skincare product are we breaking down today?')
    expect(text).toContain('Is niacinamide gentle on sensitive skin?')
    expect(text).toContain('Is retinol safe during pregnancy?')
    expect(text).toContain('Check this ingredient list')
    expect(text).toContain('How long can I use this after opening?')
    expect(text).toContain('Scan a product')
    expect(text).toContain('Photo or barcode')
    expect(text).toContain('AReal can make mistakes. Verify with a professional.')
    expect(wrapper.findAllComponents(SuggestionCard)).toHaveLength(4)
  })

  it('sends a suggestion through POST /chats and navigates to the new session', async () => {
    const { wrapper, push } = await mountHome()
    const firstSuggestion = wrapper.findAllComponents(SuggestionCard)[0]
    firstSuggestion.vm.$emit('select', 'Is niacinamide gentle on sensitive skin?')
    await flushPromises()

    expect(createChatMock).toHaveBeenCalledWith(
      'Is niacinamide gentle on sensitive skin?',
    )
    expect(push).toHaveBeenCalledWith('/chat/session-1')
  })

  it('sends typed composer text', async () => {
    const { wrapper } = await mountHome()
    await wrapper.find('textarea').setValue('Check this fragrance')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(createChatMock).toHaveBeenCalledWith('Check this fragrance')
  })

  it('keeps input and shows request id when chat creation fails', async () => {
    createChatMock.mockRejectedValueOnce(
      new ApiError(429, 'Too many requests', 'RATE_LIMITED', 'req-429', 30),
    )
    const { wrapper } = await mountHome()
    await wrapper.find('textarea').setValue('Retinol?')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Too many requests')
    expect(wrapper.text()).toContain('req-429')
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('Retinol?')
  })
})
