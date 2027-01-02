<script setup lang="ts">
import { computed } from 'vue'
import AnalysisResult from './AnalysisResult.vue'
import MessageActions from './MessageActions.vue'
import type { ChatTurn } from '../services/chats'

const props = defineProps<{
  turn: ChatTurn
  selecting?: boolean
  showActions?: boolean
  actionsDisabled?: boolean
}>()

const emit = defineEmits<{
  ask: [question: string]
  'select-candidate': [barcode: string]
  regenerate: []
}>()

const replyText = computed(() => {
  if (props.turn.reply?.trim()) return props.turn.reply
  if (props.turn.status === 'failed') {
    return 'Sorry, this check could not be completed. Please try again.'
  }
  return 'No response text was returned for this check.'
})
</script>

<template>
  <div class="flex flex-col items-start gap-1">
    <article
      class="max-w-[90%] rounded-lg border border-line-soft bg-surface px-4 py-3 tablet:max-w-[640px]"
      data-ai-answer
    >
      <p class="whitespace-pre-wrap type-reading text-ink">
        {{ replyText }}
      </p>

      <AnalysisResult
        class="mt-4"
        :turn="turn"
        :selecting="selecting"
        @ask="emit('ask', $event)"
        @select-candidate="emit('select-candidate', $event)"
      />

      <p
        v-if="turn.error"
        class="mt-3 rounded-md bg-danger-soft px-3 py-2 type-caption text-danger"
      >
        {{ turn.error }}
      </p>
    </article>

    <MessageActions
      v-if="showActions"
      role="assistant"
      :content="turn.reply"
      :disabled="actionsDisabled"
      @regenerate="emit('regenerate')"
    />
  </div>
</template>
