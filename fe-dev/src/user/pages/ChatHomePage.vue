<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  CalendarDays,
  ClipboardList,
  Leaf,
  ShieldCheck,
  Sparkles,
} from 'lucide-vue-next'
import ChatComposerDock from '../components/ChatComposerDock.vue'
import ScanPromoCard from '../components/ScanPromoCard.vue'
import SuggestionCard from '../components/SuggestionCard.vue'
import { useChatSessions } from '../composables/useChatSessions'
import { useScanDraft } from '../composables/useScanDraft'
import { validateChatQuery } from '../lib/chatComposer'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'
import { createChatSession } from '../services/chats'
import { ApiError } from '@/shared/services/api'
import { toast } from '@/shared/components/toast'

const router = useRouter()
const chatSessions = useChatSessions()
const scanDraft = useScanDraft()

const draft = ref('')
const sending = ref(false)
const formError = ref<string | null>(null)
const requestId = ref<string | null>(null)
const retryable = ref(false)

const suggestions = [
  {
    label: 'Is niacinamide gentle on sensitive skin?',
    prompt: 'Is niacinamide gentle on sensitive skin?',
    icon: Leaf,
  },
  {
    label: 'Is retinol safe during pregnancy?',
    prompt: 'Is retinol safe during pregnancy?',
    icon: ShieldCheck,
  },
  {
    label: 'Check this ingredient list',
    prompt: 'Please check this ingredient list and explain the important ingredients.',
    icon: ClipboardList,
  },
  {
    label: 'How long can I use this after opening?',
    prompt: 'How long can I use this product after opening (PAO)?',
    icon: CalendarDays,
  },
] as const

function clearErrorOnEdit(value: string): void {
  draft.value = value
  if (formError.value) {
    formError.value = null
    requestId.value = null
    retryable.value = false
  }
}

async function send(raw?: string): Promise<void> {
  const candidate = raw ?? draft.value
  const validation = validateChatQuery(candidate)

  if (!validation.ok) {
    formError.value = validation.error
    requestId.value = null
    retryable.value = false
    return
  }

  if (sending.value) return

  sending.value = true
  formError.value = null
  requestId.value = null
  retryable.value = false
  draft.value = validation.value

  try {
    const result = await createChatSession(validation.value)
    draft.value = ''
    void chatSessions.load(true)
    await router.push(`/chat/${result.session.id}`)
  } catch (caught) {
    draft.value = validation.value
    if (caught instanceof ApiError) {
      formError.value = caught.message
      requestId.value = caught.requestId
      retryable.value = caught.status >= 500 || caught.status === 429
    } else {
      formError.value =
        caught instanceof Error ? caught.message : 'Could not start the chat. Please try again.'
      retryable.value = true
    }
    toast.error('Message was not sent', { description: formError.value ?? undefined })
  } finally {
    sending.value = false
  }
}

function onSuggestion(prompt: string): void {
  void send(prompt)
}

function onAttachmentAction(
  _action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  clearErrorOnEdit(prompt)
}

function openScan(): void {
  void router.push('/scan')
}

function onCamera(): void {
  void router.push({ path: '/scan', query: { source: 'camera' } })
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  scanDraft.setImage(payload.file)
  void router.push({ path: '/scan', query: { source: 'photos' } })
}
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="min-h-0 flex-1 overflow-y-auto">
      <div
        class="mx-auto flex w-full max-w-[720px] flex-col gap-6 px-4 pb-6 pt-6 tablet:px-6 tablet:pt-10 desktop:max-w-[880px] desktop:px-8"
      >
        <header class="flex flex-col gap-3">
          <Sparkles
            class="size-6 text-primary"
            stroke-width="1.8"
            aria-hidden="true"
          />
          <h1 class="type-display max-w-[14ch] text-ink-deep">
            What skincare product are we breaking down today?
          </h1>
          <p class="max-w-md type-body text-muted-foreground">
            Ask about an ingredient, paste a label, or scan a product.
          </p>
        </header>

        <section
          class="grid grid-cols-1 gap-3 tablet:grid-cols-2"
          aria-label="Suggested questions"
        >
          <SuggestionCard
            v-for="suggestion in suggestions"
            :key="suggestion.label"
            :icon="suggestion.icon"
            :label="suggestion.label"
            :prompt="suggestion.prompt"
            @select="onSuggestion"
          />
        </section>

        <ScanPromoCard @open="openScan" />
      </div>
    </div>

    <ChatComposerDock
      :model-value="draft"
      :sending="sending"
      :error="formError"
      :request-id="requestId"
      :retryable="retryable"
      @update:model-value="clearErrorOnEdit"
      @submit="send()"
      @retry="send()"
      @attachment-action="onAttachmentAction"
      @camera="onCamera"
      @image-selected="onImageSelected"
    />
  </div>
</template>
