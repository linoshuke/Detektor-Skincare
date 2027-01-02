<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChatComposerDock from '../components/ChatComposerDock.vue'
import UserMessage from '../components/UserMessage.vue'
import AiAnswer from '../components/AiAnswer.vue'
import ErrorState from '@/shared/components/ErrorState.vue'
import { useChatThread } from '../composables/useChatThread'
import { useScanDraft } from '../composables/useScanDraft'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'

const route = useRoute()
const router = useRouter()
const scanDraft = useScanDraft()

const sessionId = computed(() => (typeof route.params.id === 'string' ? route.params.id : ''))
const thread = useChatThread(sessionId)
const scrollRegion = ref<HTMLElement | null>(null)

function scrollToBottom(): void {
  const region = scrollRegion.value
  if (!region) return
  region.scrollTop = region.scrollHeight
}

function onEdit(content: string): void {
  thread.draft.value = content
  thread.clearSendError()
}

function onAttachmentAction(
  _action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  thread.clearSendError(prompt)
}

function onCamera(): void {
  void router.push({ path: '/scan', query: { source: 'camera' } })
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  scanDraft.setImage(payload.file)
  void router.push({ path: '/scan', query: { source: 'photos' } })
}

watch(
  sessionId,
  async (id) => {
    if (!id) {
      await router.replace('/')
      return
    }
    thread.draft.value = ''
    thread.sendError.value = null
    await thread.loadSession()
    await nextTick()
    scrollToBottom()
  },
  { immediate: true },
)

watch(
  () => thread.session.value?.turns.length,
  async () => {
    await nextTick()
    scrollToBottom()
  },
)

watch(thread.sending, async (sending) => {
  if (sending) {
    await nextTick()
    scrollToBottom()
  }
})
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div
      ref="scrollRegion"
      class="min-h-0 flex-1 overflow-y-auto"
    >
      <div
        class="mx-auto flex w-full max-w-[720px] flex-col gap-6 px-4 py-6 tablet:px-6 desktop:max-w-[880px] desktop:px-8"
      >
        <div
          v-if="thread.loading.value"
          class="flex flex-col gap-4"
          aria-label="Loading conversation"
          aria-busy="true"
        >
          <div class="ml-auto h-16 w-4/5 max-w-[640px] animate-pulse rounded-lg bg-tint" />
          <div class="h-28 w-11/12 max-w-[640px] animate-pulse rounded-lg bg-surface" />
          <div class="ml-auto h-12 w-2/3 max-w-[640px] animate-pulse rounded-lg bg-tint" />
        </div>

        <ErrorState
          v-else-if="thread.loadError.value"
          title="Could not open chat"
          :message="thread.loadError.value ?? undefined"
          :request-id="thread.loadRequestId.value"
          retry-label="Reload chat"
          @retry="thread.loadSession()"
        />

        <template v-else-if="thread.session.value">
          <section
            v-for="turn in thread.session.value.turns"
            :key="turn.id"
            class="flex flex-col gap-2"
          >
            <UserMessage
              :turn="turn"
              show-actions
              :actions-disabled="thread.sending.value"
              @edit="onEdit"
            />
            <AiAnswer
              :turn="turn"
              show-actions
              :selecting="thread.selectingTurnId.value === turn.id"
              :actions-disabled="thread.sending.value"
              @ask="thread.submit($event)"
              @select-candidate="thread.selectCandidate(turn.id, $event)"
              @regenerate="thread.regenerate(turn)"
            />
          </section>

          <div
            v-if="thread.sending.value"
            class="flex justify-start"
            aria-live="polite"
          >
            <div class="h-24 w-11/12 max-w-[640px] animate-pulse rounded-lg border border-line-soft bg-surface" />
          </div>
        </template>
      </div>
    </div>

    <ChatComposerDock
      :model-value="thread.draft.value"
      :sending="thread.sending.value"
      :disabled="thread.loading.value || Boolean(thread.loadError.value)"
      :error="thread.sendError.value"
      :request-id="thread.sendRequestId.value"
      :retryable="thread.sendRetryable.value"
      @update:model-value="thread.clearSendError($event)"
      @submit="thread.submit()"
      @retry="thread.submit()"
      @attachment-action="onAttachmentAction"
      @camera="onCamera"
      @image-selected="onImageSelected"
    />
  </div>
</template>
