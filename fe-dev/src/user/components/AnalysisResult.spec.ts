import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import AnalysisResult from './AnalysisResult.vue'
import type { ChatTurn } from '../services/chats'

function turn(overrides: Partial<ChatTurn> = {}): ChatTurn {
  return {
    id: 'check-1',
    session_id: 'session-1',
    context_check_id: null,
    status: 'completed',
    source: 'searched',
    query: 'Check serum',
    intents: [],
    verdict: null,
    missing_data: [],
    hitl: null,
    error: null,
    reply: 'Here is the result.',
    follow_ups: ['Check BPOM'],
    created_at: null,
    updated_at: null,
    completed_at: null,
    report: {
      product: { name: 'Aqua Serum', brand: 'AReal', barcode: 'NA1' },
      halal: { status: 'verified', certificate_no: 'ID-HALAL-1' },
      bpom: { status: 'verified', notification_no: 'NA-BPOM-1' },
      ingredients: [
        {
          name: 'Parfum',
          functions: ['Fragrance'],
          flags: ['fragrance/perfuming'],
          families: ['fragrance'],
        },
      ],
      verdict: {
        halal: 'verified',
        bpom: 'verified',
        reasons: ['Fragrance may irritate sensitive skin.'],
        note: 'Verify the package.',
        ingredient_flags: ['fragrance/perfuming'],
      },
      follow_ups: ['Check BPOM'],
    },
    ...overrides,
  } as ChatTurn
}

describe('AnalysisResult', () => {
  it('merender registrasi, bahan, good-to-know, dan follow-up', () => {
    const wrapper = mount(AnalysisResult, { props: { turn: turn() } })
    const text = wrapper.text()
    expect(text).toContain('Aqua Serum')
    expect(text).toContain('ID-HALAL-1')
    expect(text).toContain('NA-BPOM-1')
    expect(text).toContain('Parfum')
    expect(text).toContain('Fragrance may irritate sensitive skin.')
    expect(text).toContain('Check BPOM')
  })

  it('memancarkan ask saat chip diklik', async () => {
    const wrapper = mount(AnalysisResult, { props: { turn: turn() } })
    const chip = wrapper.findAll('button').find((button) => button.text().includes('Check BPOM'))
    await chip!.trigger('click')
    expect(wrapper.emitted('ask')?.[0]).toEqual(['Check BPOM'])
  })

  it('merender kandidat HITL dan memancarkan barcode', async () => {
    const hitlTurn = turn({
      status: 'pending_hitl',
      hitl: {
        candidates: [{ barcode: '789', name: 'Candidate Serum', brand: 'AReal' }],
      },
    })
    const wrapper = mount(AnalysisResult, { props: { turn: hitlTurn } })
    const candidate = wrapper
      .findAll('button')
      .find((button) => button.text().includes('Candidate Serum'))
    expect(candidate).toBeTruthy()
    await candidate!.trigger('click')
    expect(wrapper.emitted('select-candidate')?.[0]).toEqual(['789'])
  })
})
