<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChatComposerDock from '../components/ChatComposerDock.vue'
import ErrorState from '@/shared/components/ErrorState.vue'
import { useChatSessions } from '../composables/useChatSessions'
import { useScanDraft } from '../composables/useScanDraft'
import { validateChatQuery } from '../lib/chatComposer'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'
import {
  getChatSession,
  sendChatMessage,
  type ChatSessionDetail,
} from '../services/chats'
import { ApiError } from '@/shared/services/api'

const route = useRoute()
const router = useRouter()
const chatSessions = useChatSessions()
const scanDraft = useScanDraft()

const session = ref<ChatSessionDetail | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)
const loadRequestId = ref<string | null>(null)

const draft = ref('')
const sending = ref(false)
const sendError = ref<string | null>(null)
const sendRequestId = ref<string | null>(null)
const sendRetryable = ref(false)

const scrollRegion = ref<HTMLElement | null>(null)
let loadToken = 0

function currentSessionId(): string {
  return typeof route.params.id === 'string' ? route.params.id : ''
}

function scrollToBottom(): void {
  const region = scrollRegion.value
  if (!region) return
  region.scrollTop = region.scrollHeight
}

async function loadSession(): Promise<void> {
  const sessionId = currentSessionId()
  if (!sessionId) {
    await router.replace('/')
    return
  }

  const token = ++loadToken
  loading.value = true
  loadError.value = null
  loadRequestId.value = null

  try {
    const data = await getChatSession(sessionId)
    if (token !== loadToken) return
    session.value = data
    await nextTick()
    scrollToBottom()
  } catch (caught) {
    if (token !== loadToken) return
    session.value = null
    if (caught instanceof ApiError) {
      loadError.value = caught.message
      loadRequestId.value = caught.requestId
    } else {
      loadError.value =
        caught instanceof Error ? caught.message : 'Could not load this conversation.'
    }
  } finally {
    if (token === loadToken) loading.value = false
  }
}

function clearSendError(value: string): void {
  draft.value = value
  if (sendError.value) {
    sendError.value = null
    sendRequestId.value = null
    sendRetryable.value = false
  }
}

async function sendMessage(raw?: string): Promise<void> {
  const sessionId = currentSessionId()
  const candidate = raw ?? draft.value
  const validation = validateChatQuery(candidate)

  if (!validation.ok || !sessionId || sending.value || loading.value || loadError.value) {
    if (!validation.ok) {
      sendError.value = validation.error
      sendRetryable.value = false
    }
    return
  }

  sending.value = true
  sendError.value = null
  sendRequestId.value = null
  sendRetryable.value = false
  draft.value = validation.value

  try {
    const result = await sendChatMessage(sessionId, validation.value)
    session.value = session.value
      ? {
          ...session.value,
          ...result.session,
          turns: [...session.value.turns, result.turn],
        }
      : { ...result.session, turns: [result.turn] }
    draft.value = ''
    void chatSessions.load(true)
    await nextTick()
    scrollToBottom()
  } catch (caught) {
    draft.value = validation.value
    if (caught instanceof ApiError) {
      sendError.value = caught.message
      sendRequestId.value = caught.requestId
      sendRetryable.value = caught.status >= 500 || caught.status === 429
    } else {
      sendError.value =
        caught instanceof Error ? caught.message : 'Could not send your message.'
      sendRetryable.value = true
    }
  } finally {
    sending.value = false
  }
}

function onAttachmentAction(
  _action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  clearSendError(prompt)
}

function onCamera(): void {
  void router.push({ path: '/scan', query: { source: 'camera' } })
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  // Draft gambar dipakai oleh alur scan 4d; di 4c kita hanya meneruskan pilihan.
  scanDraft.setImage(payload.file)
  void router.push({ path: '/scan', query: { source: 'photos' } })
}

watch(
  () => route.params.id,
  () => {
    draft.value = ''
    sendError.value = null
    void loadSession()
  },
  { immediate: true },
)

watch(
  () => session.value?.turns.length,
  async () => {
    await nextTick()
    scrollToBottom()
  },
)
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div
      ref="scrollRegion"
      class="min-h-0 flex-1 overflow-y-auto"
    >
      <div
        class="mx-auto flex w-full max-w-[720px] flex-col gap-4 px-4 py-6 tablet:px-6 desktop:max-w-[880px] desktop:px-8"
      >
        <div
          v-if="loading"
          class="flex flex-col gap-4"
          aria-label="Loading conversation"
          aria-busy="true"
        >
          <div class="ml-auto h-16 w-4/5 max-w-[640px] animate-pulse rounded-lg bg-tint" />
          <div class="h-24 w-11/12 max-w-[640px] animate-pulse rounded-lg bg-surface" />
          <div class="ml-auto h-12 w-2/3 max-w-[640px] animate-pulse rounded-lg bg-tint" />
        </div>

        <ErrorState
          v-else-if="loadError"
          title="Could not open chat"
          :message="loadError"
          :request-id="loadRequestId"
          retry-label="Reload chat"
          @retry="loadSession"
        />

        <template v-else-if="session">
          <article
            v-for="turn in session.turns"
            :key="turn.id"
            class="flex flex-col gap-2"
          >
            <div class="flex justify-end">
              <p
                class="max-w-[90%] whitespace-pre-wrap rounded-lg bg-tint px-4 py-3 type-reading text-ink tablet:max-w-[640px]"
              >
                {{ turn.query }}
              </p>
            </div>

            <div class="flex justify-start">
              <div
                class="max-w-[90%] whitespace-pre-wrap rounded-lg border border-line-soft bg-surface px-4 py-3 tablet:max-w-[640px]"
              >
                <p class="type-reading text-ink">
                  {{ turn.reply || 'No response text was returned for this turn.' }}
                </p>
                <p
                  v-if="turn.status !== 'completed'"
                  class="mt-2 rounded-md bg-warning-soft px-2 py-1 type-caption text-warning"
                >
                  Status: {{ turn.status }}
                </p>
                <p
                  v-if="turn.error"
                  class="mt-2 type-caption text-danger"
                >
                  {{ turn.error }}
                </p>
              </div>
            </div>
          </article>

          <div
            v-if="sending"
            class="flex justify-start"
            aria-live="polite"
          >
            <div class="h-20 w-11/12 max-w-[640px] animate-pulse rounded-lg border border-line-soft bg-surface" />
          </div>
        </template>
      </div>
    </div>

    <ChatComposerDock
      :model-value="draft"
      :sending="sending"
      :disabled="loading || Boolean(loadError)"
      :error="sendError"
      :request-id="sendRequestId"
      :retryable="sendRetryable"
      @update:model-value="clearSendError"
      @submit="sendMessage()"
      @retry="sendMessage()"
      @attachment-action="onAttachmentAction"
      @camera="onCamera"
      @image-selected="onImageSelected"
    />
  </div>
</template>
