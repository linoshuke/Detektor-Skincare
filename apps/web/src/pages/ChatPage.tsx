import { useCallback, useEffect, useRef, useState, type FormEvent, type MouseEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createChat, deleteChat, getChat, listChats, sendChatMessage } from '../lib/api'
import type { ChatDetail, ChatSession, ChatTurn } from '../lib/types'
import '../App.css'

const STARTERS = [
  'Cek halal Wardah UV Shield Aqua Fresh Essence',
  'Cek BPOM Emina Bright Stuff Face Serum',
  'Bandingkan Wardah UV Shield vs Azarine sunscreen',
]

function ChatAvatar({ large = false }: { large?: boolean }) {
  return (
    <span className={large ? 'chat-avatar chat-avatar-lg' : 'chat-avatar'} aria-hidden="true">
      SD
    </span>
  )
}

function Typewriter({ text, animate }: { text: string; animate: boolean }) {
  const [shown, setShown] = useState(animate ? 0 : text.length)

  useEffect(() => {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (!animate || reduce) {
      setShown(text.length)
      return
    }
    setShown(0)
    let current = 0
    const step = Math.max(1, Math.ceil(text.length / 80))
    const timer = window.setInterval(() => {
      current = Math.min(text.length, current + step)
      setShown(current)
      if (current >= text.length) window.clearInterval(timer)
    }, 16)
    return () => window.clearInterval(timer)
  }, [text, animate])

  return <>{shown >= text.length ? text : text.slice(0, shown)}</>
}

function assistantText(turn: ChatTurn): string {
  if (turn.reply) return turn.reply
  if (turn.status === 'failed') return 'Maaf, aku gagal memproses pengecekan ini. Coba kirim ulang, ya.'
  return 'Aku belum punya jawaban untuk pengecekan ini.'
}

export default function ChatPage() {
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [nextOffset, setNextOffset] = useState<number | null>(null)
  const [active, setActive] = useState<ChatDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [pendingUser, setPendingUser] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [animatedTurnId, setAnimatedTurnId] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const activeIdRef = useRef<string | null>(null)
  const viewTokenRef = useRef(0)
  const endRef = useRef<HTMLDivElement>(null)
  const sessionUnavailable = Boolean(sessionId) && active?.id !== sessionId

  const refreshSessions = useCallback(async () => {
    try {
      const data = await listChats()
      setSessions(data.items)
      setNextOffset(data.next_offset)
    } catch {
      // Sidebar refresh failure should not interrupt the chat thread.
    }
  }, [])

  async function loadMoreSessions() {
    if (nextOffset === null) return
    try {
      const data = await listChats(30, nextOffset)
      setSessions((prev) => {
        const seen = new Set(prev.map((session) => session.id))
        return [...prev, ...data.items.filter((session) => !seen.has(session.id))]
      })
      setNextOffset(data.next_offset)
    } catch {
      // Keep the current list; the user can retry.
    }
  }

  useEffect(() => {
    void refreshSessions()
  }, [refreshSessions])

  useEffect(() => {
    viewTokenRef.current += 1
    if (!sessionId) {
      activeIdRef.current = null
      setActive(null)
      setError(null)
      setAnimatedTurnId(null)
      return
    }
    if (activeIdRef.current === sessionId) return
    let cancelled = false
    setLoading(true)
    setError(null)
    setAnimatedTurnId(null)
    getChat(sessionId)
      .then((data) => {
        if (cancelled) return
        activeIdRef.current = data.id
        setActive(data)
      })
      .catch((cause: unknown) => {
        if (cancelled) return
        activeIdRef.current = null
        setActive(null)
        setError(cause instanceof Error ? cause.message : 'Gagal memuat chat.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [sessionId, reloadKey])

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' })
  }, [active?.turns.length, sending, pendingUser])

  async function submit(raw: string) {
    const query = raw.trim()
    if (!query || sending || sessionUnavailable) return
    const token = viewTokenRef.current
    setSending(true)
    setError(null)
    setPendingUser(query)
    setInput('')
    try {
      if (!sessionId || !active) {
        const res = await createChat(query)
        if (token !== viewTokenRef.current) {
          await refreshSessions()
          return
        }
        const detail: ChatDetail = { ...res.session, turns: [res.turn] }
        activeIdRef.current = detail.id
        setActive(detail)
        setAnimatedTurnId(res.turn.id)
        navigate(`/chat/${res.session.id}`)
      } else {
        const res = await sendChatMessage(sessionId, query)
        if (token !== viewTokenRef.current) {
          await refreshSessions()
          return
        }
        activeIdRef.current = res.session.id
        setActive((prev) =>
          prev ? { ...prev, ...res.session, turns: [...prev.turns, res.turn] } : prev,
        )
        setAnimatedTurnId(res.turn.id)
      }
      await refreshSessions()
    } catch (cause) {
      if (token === viewTokenRef.current) {
        setError(cause instanceof Error ? cause.message : 'Gagal mengirim pesan.')
        setInput(query)
      }
    } finally {
      setPendingUser(null)
      setSending(false)
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(input)
  }

  function startNewChat() {
    viewTokenRef.current += 1
    activeIdRef.current = null
    setActive(null)
    setError(null)
    setAnimatedTurnId(null)
    navigate('/chat')
  }

  function openSession(id: string) {
    if (id === active?.id) return
    viewTokenRef.current += 1
    activeIdRef.current = null
    navigate(`/chat/${id}`)
  }

  async function removeSession(event: MouseEvent, id: string) {
    event.preventDefault()
    event.stopPropagation()
    if (!window.confirm('Hapus chat ini?')) return
    try {
      await deleteChat(id)
      if (sessionId === id) startNewChat()
      await refreshSessions()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Gagal menghapus chat.')
    }
  }

  const turns = active?.turns ?? []
  const lastTurn = turns[turns.length - 1]
  const lastTurnIndex = turns.length - 1
  const lastAssistantReply = lastTurn ? assistantText(lastTurn) : ''

  return (
    <div className="chat-page">
      <aside className="chat-sidebar" aria-label="Riwayat chat">
        <div className="chat-sidebar-head">
          <strong>Chat terbaru</strong>
          <button type="button" className="chat-new-button" onClick={startNewChat}>
            + Baru
          </button>
        </div>
        <nav className="chat-session-list">
          {sessions.length === 0 && <p className="chat-sidebar-empty">Belum ada chat.</p>}
          {sessions.map((session) => (
            <div key={session.id} className="chat-session-row">
              <Link
                to={`/chat/${session.id}`}
                className={session.id === sessionId ? 'chat-session-link is-active' : 'chat-session-link'}
                onClick={(event) => {
                  event.preventDefault()
                  openSession(session.id)
                }}
              >
                <span className="chat-session-title">{session.title}</span>
                <span className="chat-session-preview">
                  {session.last_turn?.reply || session.last_turn?.query || ''}
                </span>
              </Link>
              <button
                type="button"
                className="chat-session-delete"
                aria-label={`Hapus chat ${session.title}`}
                title="Hapus chat"
                onClick={(event) => void removeSession(event, session.id)}
              >
                ×
              </button>
            </div>
          ))}
        </nav>
        {nextOffset !== null && (
          <button type="button" className="chat-load-more" onClick={() => void loadMoreSessions()}>
            Muat lebih banyak
          </button>
        )}
      </aside>

      <main className="chat-main">
        <div className="chat-thread">
          {loading && <p className="chat-status">Memuat chat...</p>}
          {!loading && !sessionUnavailable && turns.length === 0 && !sending && (
            <section className="chat-empty">
              <ChatAvatar large />
              <h1>Hai, aku SkinDetektif</h1>
              <p>
                Tanya produk skincare atau minta cek halal, BPOM, kandungan, dan expired. Aku jawab
                berdasarkan data yang bisa dicek.
              </p>
              <div className="chat-chips">
                {STARTERS.map((starter) => (
                  <button
                    key={starter}
                    type="button"
                    className="chat-chip"
                    onClick={() => void submit(starter)}
                  >
                    {starter}
                  </button>
                ))}
              </div>
            </section>
          )}

          {turns.map((turn, index) => (
            <div key={turn.id} className="chat-turn">
              <div className="chat-row chat-row-user">
                <div className="chat-bubble chat-bubble-user">{turn.query}</div>
              </div>
              <div className="chat-row chat-row-assistant">
                <ChatAvatar />
                <div className="chat-assistant-body">
                  <span className="chat-name">SkinDetektif</span>
                  <div className="chat-bubble chat-bubble-assistant">
                    <Typewriter
                      text={assistantText(turn)}
                      animate={turn.id === animatedTurnId && index === lastTurnIndex}
                    />
                  </div>
                  {index === lastTurnIndex &&
                    !sending &&
                    lastTurn?.follow_ups &&
                    lastTurn.follow_ups.length > 0 && (
                      <div className="chat-chips">
                        {lastTurn.follow_ups.map((chip) => (
                          <button
                            key={chip}
                            type="button"
                            className="chat-chip"
                            onClick={() => void submit(chip)}
                          >
                            {chip}
                          </button>
                        ))}
                      </div>
                    )}
                </div>
              </div>
            </div>
          ))}

          {pendingUser && (
            <div className="chat-row chat-row-user">
              <div className="chat-bubble chat-bubble-user">{pendingUser}</div>
            </div>
          )}
          {sending && (
            <div className="chat-row chat-row-assistant">
              <ChatAvatar />
              <div className="chat-assistant-body">
                <span className="chat-name">SkinDetektif</span>
                <div className="chat-bubble chat-bubble-assistant chat-typing" role="status">
                  <span className="chat-dots" aria-hidden="true">
                    <i />
                    <i />
                    <i />
                  </span>
                  Sedang berfikir...
                </div>
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <p className="chat-sr-only" role="status">
          {sending ? '' : lastAssistantReply}
        </p>

        {error && (
          <div className="chat-error" role="alert">
            <span>{error}</span>
            {sessionId && !active && !loading && (
              <button type="button" onClick={() => setReloadKey((key) => key + 1)}>
                Coba lagi
              </button>
            )}
            <button type="button" onClick={() => setError(null)}>
              Tutup
            </button>
          </div>
        )}

        <form className="chat-composer" onSubmit={onSubmit}>
          <input
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder={
              sessionUnavailable
                ? loading
                  ? 'Memuat chat...'
                  : 'Chat tidak tersedia'
                : 'Tanya produk skincare...'
            }
            aria-label="Pesan untuk SkinDetektif"
            maxLength={1000}
            disabled={sending || sessionUnavailable}
          />
          <button type="submit" disabled={sending || sessionUnavailable || !input.trim()}>
            {sending ? 'Mengirim...' : 'Kirim'}
          </button>
        </form>
      </main>
    </div>
  )
}
