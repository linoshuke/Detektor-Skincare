<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/shared/ui/dialog'
import ErrorState from '@/shared/components/ErrorState.vue'
import AiAnswer from './AiAnswer.vue'
import { getCheck, selectCheckCandidate, type CheckDetail } from '../services/checks'
import { createChatSession, type ChatTurn } from '../services/chats'
import { ApiError } from '@/shared/services/api'

const props = defineProps<{
  open: boolean
  checkId: string | null
}>()

const emit = defineEmits<{ 'update:open': [open: boolean] }>()

const router = useRouter()
const fullCheck = ref<CheckDetail | null>(null)
const loading = ref(false)
const errorMessage = ref<string | null>(null)
const requestId = ref<string | null>(null)
const selecting = ref(false)

const turn = computed<ChatTurn | null>(() =>
  fullCheck.value ? (fullCheck.value as unknown as ChatTurn) : null,
)

async function load(): Promise<void> {
  if (!props.checkId) return
  loading.value = true
  errorMessage.value = null
  requestId.value = null
  try {
    fullCheck.value = await getCheck(props.checkId)
  } catch (error) {
    if (error instanceof ApiError) {
      errorMessage.value = error.message
      requestId.value = error.requestId
    } else {
      errorMessage.value = error instanceof Error ? error.message : 'Could not load check.'
    }
  } finally {
    loading.value = false
  }
}

async function onSelectCandidate(barcode: string): Promise<void> {
  if (!fullCheck.value || selecting.value) return
  selecting.value = true
  try {
    fullCheck.value = await selectCheckCandidate(fullCheck.value.id, barcode)
  } finally {
    selecting.value = false
  }
}

async function onAsk(question: string): Promise<void> {
  const result = await createChatSession(question)
  emit('update:open', false)
  await router.push(`/chat/${result.session.id}`)
}

watch(
  () => [props.open, props.checkId] as const,
  ([open]) => {
    if (open) void load()
    if (!open) fullCheck.value = null
  },
)
</script>

<template>
  <Dialog
    :open="open"
    @update:open="emit('update:open', $event)"
  >
    <DialogContent class="max-h-[90dvh] w-[min(880px,calc(100%-2rem))] gap-0 overflow-y-auto p-0">
      <DialogTitle class="sr-only">
        Check details
      </DialogTitle>
      <DialogDescription class="sr-only">
        Full analysis result for the selected library item.
      </DialogDescription>

      <div class="p-4 tablet:p-6">
        <div
          v-if="loading"
          class="flex flex-col gap-4"
          aria-busy="true"
        >
          <div class="h-20 animate-pulse rounded-lg bg-surface" />
          <div class="h-40 animate-pulse rounded-lg bg-surface" />
        </div>

        <ErrorState
          v-else-if="errorMessage"
          :message="errorMessage"
          :request-id="requestId"
          @retry="load"
        />

        <AiAnswer
          v-else-if="turn"
          :turn="turn"
          :selecting="selecting"
          :show-actions="false"
          @ask="onAsk"
          @select-candidate="onSelectCandidate"
        />
      </div>
    </DialogContent>
  </Dialog>
</template>
