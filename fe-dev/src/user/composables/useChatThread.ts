import { ref, type Ref } from 'vue'
import { ApiError } from '@/shared/services/api'
import {
  getChatSession,
  sendChatMessage,
  type ChatSessionDetail,
  type ChatTurn,
} from '../services/chats'
import { getCheck, selectCheckCandidate } from '../services/checks'
import { validateChatQuery } from '../lib/chatComposer'
import { useChatSessions } from './useChatSessions'

/**
 * State thread chat. Detail session hanya berisi turn ringkas tanpa report;
 * report penuh diambil dari GET /checks/{turnId} (CR-023).
 */
export function useChatThread(sessionId: Ref<string>) {
  const chatSessions = useChatSessions()

  const session = ref<ChatSessionDetail | null>(null)
  const loading = ref(true)
  const loadError = ref<string | null>(null)
  const loadRequestId = ref<string | null>(null)

  const draft = ref('')
  const sending = ref(false)
  const sendError = ref<string | null>(null)
  const sendRequestId = ref<string | null>(null)
  const sendRetryable = ref(false)
  const selectingTurnId = ref<string | null>(null)

  let loadToken = 0

  function clearSendError(value?: string): void {
    if (typeof value === 'string') draft.value = value
    if (sendError.value) {
      sendError.value = null
      sendRequestId.value = null
      sendRetryable.value = false
    }
  }

  function mergeTurn(turn: ChatTurn): void {
    if (!session.value) return
    const index = session.value.turns.findIndex((item) => item.id === turn.id)
    if (index === -1) {
      session.value = { ...session.value, turns: [...session.value.turns, turn] }
      return
    }
    const turns = [...session.value.turns]
    turns[index] = { ...turns[index], ...turn }
    session.value = { ...session.value, turns }
  }

  async function hydrateReports(detail: ChatSessionDetail, token: number): Promise<void> {
    await Promise.all(
      detail.turns.map(async (turn) => {
        if (turn.report) return
        try {
          const full = await getCheck(turn.id)
          if (token !== loadToken) return
          mergeTurn({ ...turn, ...full, report: full.report })
        } catch {
          // Ringkasan turn tetap bisa dirender; report kaya bersifat progresif.
        }
      }),
    )
  }

  async function loadSession(): Promise<void> {
    const id = sessionId.value
    if (!id) return
    const token = ++loadToken
    loading.value = true
    loadError.value = null
    loadRequestId.value = null

    try {
      const detail = await getChatSession(id)
      if (token !== loadToken) return
      session.value = detail
      void hydrateReports(detail, token)
    } catch (caught) {
      if (token !== loadToken) return
      session.value = null
      if (caught instanceof ApiError) {
        loadError.value = caught.message
        loadRequestId.value = caught.requestId
      } else {
        loadError.value = caught instanceof Error ? caught.message : 'Could not load this conversation.'
      }
    } finally {
      if (token === loadToken) loading.value = false
    }
  }

  async function submit(raw?: string): Promise<boolean> {
    const candidate = raw ?? draft.value
    const validation = validateChatQuery(candidate)
    if (!validation.ok) {
      sendError.value = validation.error
      sendRetryable.value = false
      return false
    }
    if (!sessionId.value || sending.value || loading.value || loadError.value) return false

    sending.value = true
    sendError.value = null
    sendRequestId.value = null
    sendRetryable.value = false
    draft.value = validation.value

    try {
      const result = await sendChatMessage(sessionId.value, validation.value)
      if (session.value) {
        session.value = {
          ...session.value,
          ...result.session,
          turns: [...session.value.turns, result.turn],
        }
      } else {
        session.value = { ...result.session, turns: [result.turn] }
      }
      draft.value = ''
      void chatSessions.load(true)
      return true
    } catch (caught) {
      draft.value = validation.value
      if (caught instanceof ApiError) {
        sendError.value = caught.message
        sendRequestId.value = caught.requestId
        sendRetryable.value = caught.status >= 500 || caught.status === 429
      } else {
        sendError.value = caught instanceof Error ? caught.message : 'Could not send your message.'
        sendRetryable.value = true
      }
      return false
    } finally {
      sending.value = false
    }
  }

  async function selectCandidate(turnId: string, barcode: string): Promise<void> {
    if (!barcode || selectingTurnId.value) return
    selectingTurnId.value = turnId
    try {
      const updated = await selectCheckCandidate(turnId, barcode)
      mergeTurn({ ...updated, report: updated.report })
    } catch (caught) {
      if (caught instanceof ApiError) {
        sendError.value = caught.message
        sendRequestId.value = caught.requestId
      } else {
        sendError.value = caught instanceof Error ? caught.message : 'Could not select candidate.'
      }
      sendRetryable.value = false
    } finally {
      selectingTurnId.value = null
    }
  }

  async function regenerate(turn: ChatTurn): Promise<boolean> {
    return submit(turn.query)
  }

  return {
    session,
    loading,
    loadError,
    loadRequestId,
    draft,
    sending,
    sendError,
    sendRequestId,
    sendRetryable,
    selectingTurnId,
    loadSession,
    submit,
    clearSendError,
    selectCandidate,
    regenerate,
  }
}
