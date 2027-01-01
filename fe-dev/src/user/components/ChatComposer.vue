<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { LoaderCircle, Plus, SendHorizontal } from 'lucide-vue-next'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import AttachmentSheet from './AttachmentSheet.vue'
import {
  autosizeTextarea,
  canSubmitChatQuery,
  isSubmitShortcut,
} from '../lib/chatComposer'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'

const props = withDefaults(
  defineProps<{
    modelValue: string
    sending?: boolean
    disabled?: boolean
    placeholder?: string
    showAttachments?: boolean
  }>(),
  {
    sending: false,
    disabled: false,
    placeholder: 'Ask about an ingredient...',
    showAttachments: true,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  submit: [value: string]
  'attachment-action': [
    action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
    prompt: string,
  ]
  camera: []
  'image-selected': [payload: { file: File; dimensions: ImageDimensions }]
  'attachment-invalid': [message: string]
}>()

const textarea = ref<HTMLTextAreaElement | null>(null)
const attachmentOpen = ref(false)
const multiline = ref(false)

function resize(): void {
  const element = textarea.value
  autosizeTextarea(element)
  if (!element) return
  const lineHeight = Number.parseFloat(window.getComputedStyle(element).lineHeight) || 24
  multiline.value = element.scrollHeight > lineHeight + 4
}

function onInput(event: Event): void {
  const value = (event.target as HTMLTextAreaElement).value
  emit('update:modelValue', value)
  resize()
}

function onKeydown(event: KeyboardEvent): void {
  if (!isSubmitShortcut(event)) return
  event.preventDefault()
  submit()
}

function submit(): void {
  if (!canSubmitChatQuery(props.modelValue, props.sending || props.disabled)) return
  emit('submit', props.modelValue)
}

function focus(): void {
  textarea.value?.focus()
}

function onAttachmentAction(
  action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  attachmentOpen.value = false
  emit('attachment-action', action, prompt)
}

function onCamera(): void {
  attachmentOpen.value = false
  emit('camera')
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  attachmentOpen.value = false
  emit('image-selected', payload)
}

function onAttachmentInvalid(message: string): void {
  emit('attachment-invalid', message)
}

watch(
  () => props.modelValue,
  async () => {
    await nextTick()
    resize()
  },
)

defineExpose({ focus, resize })
</script>

<template>
  <form
    class="w-full"
    @submit.prevent="submit"
  >
    <div
      class="flex w-full items-end gap-1 border border-line bg-surface p-2 transition-shadow focus-within:border-primary"
      :class="multiline ? 'rounded-lg' : 'rounded-pill items-center'"
    >
      <AttachmentSheet
        v-if="showAttachments"
        :open="attachmentOpen"
        @update:open="attachmentOpen = $event"
        @action="onAttachmentAction"
        @camera="onCamera"
        @image-selected="onImageSelected"
        @file-invalid="onAttachmentInvalid"
      >
        <template #trigger>
          <IconButton
            label="Add attachment"
            variant="ghost"
            class="shrink-0"
            :disabled="disabled || sending"
            @click="attachmentOpen = true"
          >
            <Plus />
          </IconButton>
        </template>
      </AttachmentSheet>

      <textarea
        ref="textarea"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled || sending"
        rows="1"
        aria-label="Message"
        class="max-h-[120px] min-h-11 w-full min-w-0 flex-1 resize-none self-center overflow-y-auto bg-transparent px-2 py-2 text-base leading-6 text-ink outline-none placeholder:text-subtle disabled:opacity-60 tablet:text-sm"
        @input="onInput"
        @keydown="onKeydown"
      />

      <IconButton
        type="submit"
        variant="primary"
        class="shrink-0"
        :label="sending ? 'Sending message' : 'Send message'"
        :disabled="!canSubmitChatQuery(modelValue, sending || disabled)"
      >
        <LoaderCircle
          v-if="sending"
          class="animate-spin"
          aria-hidden="true"
        />
        <SendHorizontal
          v-else
          aria-hidden="true"
        />
      </IconButton>
    </div>
  </form>
</template>
