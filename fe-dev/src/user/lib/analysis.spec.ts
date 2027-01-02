import { describe, expect, it } from 'vitest'
import {
  candidatesOf,
  followUpsOf,
  halalOf,
  ingredientsOf,
  needsClarification,
  noteOf,
  reasonsOf,
  statusFrom,
  watchIngredients,
} from './analysis'
import type { AgentReport } from '../types/analysis'
import type { ChatTurn } from '../services/chats'

function turn(overrides: Partial<ChatTurn> = {}): ChatTurn {
  return {
    id: 't1',
    session_id: 's1',
    context_check_id: null,
    status: 'completed',
    source: 'searched',
    query: 'Check',
    intents: [],
    verdict: null,
    missing_data: [],
    hitl: null,
    error: null,
    reply: 'Reply',
    follow_ups: [],
    created_at: null,
    updated_at: null,
    completed_at: null,
    ...overrides,
  }
}

describe('analysis helpers', () => {
  it('membaca status string atau objek', () => {
    expect(statusFrom('verified')).toBe('verified')
    expect(statusFrom({ status: 'unknown' })).toBe('unknown')
    expect(statusFrom(null, { status: 'ok' })).toBe('ok')
  })

  it('mengambil halal dari report.halal atau verdict', () => {
    const report: AgentReport = {
      halal: { status: 'verified', certificate_no: 'ID123' },
      verdict: { halal: 'verified' },
    }
    expect(halalOf(report)?.certificate_no).toBe('ID123')
    expect(halalOf({ verdict: { halal: 'not_found' } })?.status).toBe('not_found')
  })

  it('mengambil ingredients dan memfilter yang punya flag/family', () => {
    const report: AgentReport = {
      ingredients: [
        { name: 'Niacinamide', functions: ['skin conditioning'], flags: [], families: [] },
        { name: 'Parfum', functions: ['fragrance'], flags: ['fragrance/perfuming'], families: ['fragrance'] },
      ],
    }
    expect(ingredientsOf(report)).toHaveLength(2)
    expect(watchIngredients(report).map((item) => item.name)).toEqual(['Parfum'])
  })

  it('meratakan reasons dan note', () => {
    const report: AgentReport = {
      verdict: { reasons: ['Reason A', { reason: 'Reason B' }], note: 'Verify packaging.' },
    }
    expect(reasonsOf(report)).toEqual(['Reason A', 'Reason B'])
    expect(noteOf(report)).toBe('Verify packaging.')
  })

  it('follow-up maksimal 3 dari turn atau report', () => {
    expect(followUpsOf(turn({ follow_ups: ['a', 'b', 'c', 'd'] }))).toEqual(['a', 'b', 'c'])
    const withReport = turn({ follow_ups: [], report: { follow_ups: ['x', 'y'] } })
    expect(followUpsOf(withReport)).toEqual(['x', 'y'])
  })

  it('mengenali kandidat HITL dan clarification', () => {
    const hitlTurn = turn({
      status: 'pending_hitl',
      hitl: { candidates: [{ barcode: '123', name: 'Product A' }] },
    })
    expect(candidatesOf(hitlTurn)).toHaveLength(1)
    expect(candidatesOf(hitlTurn)[0].barcode).toBe('123')

    const clarify = turn({ status: 'needs_clarification', missing_data: ['klarifikasi_diperlukan'] })
    expect(needsClarification(clarify)).toBe(true)
  })
})
