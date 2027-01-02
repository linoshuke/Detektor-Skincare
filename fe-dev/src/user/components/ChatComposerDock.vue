<script setup lang="ts">
import { TriangleAlert } from 'lucide-vue-next'
import ChatComposer from './ChatComposer.vue'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'

withDefaults(
  defineProps<{
    modelValue: string
    sending?: boolean
    disabled?: boolean
    error?: string | null
    requestId?: string | null
    retryable?: boolean
    placeholder?: string
    disclaimer?: string
  }>(),
  {
    sending: false,
    disabled: false,
    error: null,
    requestId: null,
    retryable: false,
    placeholder: 'Ask about an ingredient...',
    disclaimer: 'AReal can make mistakes. Verify with a professional.',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  submit: [value: string]
  retry: []
  'attachment-action': [
    action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
    prompt: string,
  ]
  camera: []
  'image-selected': [payload: { file: File; dimensions: ImageDimensions }]
  'attachment-invalid': [message: string]
}>()

function onAttachmentAction(
  action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  emit('attachment-action', action, prompt)
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  emit('image-selected', payload)
}

function onAttachmentInvalid(message: string): void {
  emit('attachment-invalid', message)
}
</script>

<template>
  <footer
    class="z-20 shrink-0 bg-bg/95 pt-3 backdrop-blur"
    :style="{ paddingBottom: 'max(var(--space-4), env(safe-area-inset-bottom))' }"
  >
    <div
      class="mx-auto w-full max-w-[720px] px-4 tablet:px-6 desktop:max-w-[880px] desktop:px-8"
    >
      <div
        v-if="error"
        role="alert"
        class="mb-3 flex items-start gap-3 rounded-md border border-danger/25 bg-danger-soft px-3 py-2"
      >
        <TriangleAlert
          class="mt-0.5 size-4 shrink-0 text-danger"
          aria-hidden="true"
        />
        <div class="min-w-0 flex-1">
          <p class="type-caption leading-5 text-danger">
            {{ error }}
          </p>
          <p
            v-if="requestId"
            class="mt-0.5 select-all type-badge text-danger/80"
          >
            Request ID: {{ requestId }}
          </p>
        </div>
        <button
          v-if="retryable"
          type="button"
          class="min-h-11 shrink-0 rounded-md px-2 type-label text-danger underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-danger"
          @click="emit('retry')"
        >
          Retry
        </button>
      </div>

      <ChatComposer
        :model-value="modelValue"
        :sending="sending"
        :disabled="disabled"
        :placeholder="placeholder"
        @update:model-value="emit('update:modelValue', $event)"
        @submit="emit('submit', $event)"
        @attachment-action="onAttachmentAction"
        @camera="emit('camera')"
        @image-selected="onImageSelected"
        @attachment-invalid="onAttachmentInvalid"
      />

      <p class="pt-2 text-center type-caption leading-4 text-subtle">
        {{ disclaimer }}
      </p>
    </div>
  </footer>
</template>
