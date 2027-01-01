<script setup lang="ts">
import { ref } from 'vue'
import {
  CalendarDays,
  Camera,
  ClipboardList,
  Image as ImageIcon,
  ShieldCheck,
} from 'lucide-vue-next'
import {
  attachmentPrompt,
  isQuotaExhausted,
  quotaExhaustedMessage,
  readImageDimensions,
  validateImageFile,
  type AttachmentActionId,
  type ImageDimensions,
} from '../lib/attachments'
import type { OcrQuota } from '../services/ocr'

const props = defineProps<{
  quota?: OcrQuota | null
  quotaLoading?: boolean
}>()

const emit = defineEmits<{
  action: [action: Exclude<AttachmentActionId, 'photos' | 'camera'>, prompt: string]
  camera: []
  'file-selected': [payload: { file: File; dimensions: ImageDimensions }]
  'file-invalid': [message: string]
}>()

const fileInput = ref<HTMLInputElement | null>(null)
const readingImage = ref(false)
const localError = ref('')

const quickActions = [
  {
    id: 'pao' as const,
    label: 'PAO Shelf Life',
    description: 'Estimate safe usage time after opening.',
    icon: CalendarDays,
  },
  {
    id: 'registration' as const,
    label: 'BPJPH & BPOM Check',
    description: 'Verify halal and cosmetic/food registration.',
    icon: ShieldCheck,
  },
  {
    id: 'ingredients' as const,
    label: 'Ingredients Check',
    description: 'Scan ingredient lists for key components.',
    icon: ClipboardList,
  },
] as const

function openPhotos(): void {
  localError.value = ''
  fileInput.value?.click()
}

function onQuickAction(action: Exclude<AttachmentActionId, 'photos' | 'camera'>): void {
  emit('action', action, attachmentPrompt(action))
}

async function onFileChange(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  // Reset agar file yang sama tetap memicu change setelah perbaikan.
  input.value = ''
  if (!file) return

  const basicValidation = validateImageFile(file)
  if (!basicValidation.ok) {
    localError.value = basicValidation.message
    emit('file-invalid', basicValidation.message)
    return
  }

  readingImage.value = true
  try {
    const dimensions = await readImageDimensions(file)
    const fullValidation = validateImageFile(file, dimensions)
    if (!fullValidation.ok) {
      localError.value = fullValidation.message
      emit('file-invalid', fullValidation.message)
      return
    }

    if (isQuotaExhausted(props.quota)) {
      const message = quotaExhaustedMessage(props.quota)
      localError.value = message
      emit('file-invalid', message)
      return
    }

    localError.value = ''
    emit('file-selected', { file, dimensions })
  } catch (caught) {
    const message =
      caught instanceof Error ? caught.message : 'The selected image could not be read.'
    localError.value = message
    emit('file-invalid', message)
  } finally {
    readingImage.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <input
      ref="fileInput"
      type="file"
      class="sr-only"
      accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
      aria-hidden="true"
      tabindex="-1"
      @change="onFileChange"
    >

    <div class="grid grid-cols-2 gap-3">
      <button
        type="button"
        class="flex min-h-[112px] flex-col items-center justify-center gap-2 rounded-lg border border-line-soft bg-surface p-4 text-ink-deep transition-colors hover:border-primary hover:bg-tint/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50"
        :disabled="readingImage"
        :aria-busy="readingImage ? 'true' : undefined"
        @click="openPhotos"
      >
        <ImageIcon
          class="size-8 text-primary"
          stroke-width="1.8"
          aria-hidden="true"
        />
        <span class="type-button">Photos</span>
      </button>

      <button
        type="button"
        class="flex min-h-[112px] flex-col items-center justify-center gap-2 rounded-lg border border-line-soft bg-surface p-4 text-ink-deep transition-colors hover:border-primary hover:bg-tint/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        @click="emit('camera')"
      >
        <Camera
          class="size-8 text-primary"
          stroke-width="1.8"
          aria-hidden="true"
        />
        <span class="type-button">OCR Camera</span>
      </button>
    </div>

    <div
      v-if="localError"
      role="alert"
      class="rounded-md bg-danger-soft px-3 py-2 type-caption text-danger"
    >
      {{ localError }}
    </div>

    <ul class="flex flex-col gap-2">
      <li
        v-for="item in quickActions"
        :key="item.id"
      >
        <button
          type="button"
          class="flex min-h-[64px] w-full items-center gap-3 rounded-lg border border-line-soft bg-surface p-3 text-left transition-colors hover:border-line hover:bg-tint/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          @click="onQuickAction(item.id)"
        >
          <span
            class="flex size-11 shrink-0 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-5"
            aria-hidden="true"
          >
            <component :is="item.icon" />
          </span>
          <span class="min-w-0">
            <span class="block type-label text-ink-deep">{{ item.label }}</span>
            <span class="block type-caption leading-4 text-muted-foreground">
              {{ item.description }}
            </span>
          </span>
        </button>
      </li>
    </ul>
  </div>
</template>
