<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ClipboardPaste, ImageUp, MonitorUp, Upload } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'
import {
  readImageDimensions,
  validateImageFile,
  type ImageDimensions,
} from '../lib/attachments'
import { captureScreenFrame } from '../lib/screenCapture'
import { isScreenCaptureAvailable } from '../lib/device'

const emit = defineEmits<{
  selected: [payload: { file: File; dimensions: ImageDimensions }]
  invalid: [message: string]
}>()

const fileInput = ref<HTMLInputElement | null>(null)
const dragging = ref(false)
const reading = ref(false)
const capturing = ref(false)
const errorMessage = ref<string | null>(null)
const screenSupported = isScreenCaptureAvailable()

async function processFile(file: File | null | undefined): Promise<void> {
  if (!file) return
  errorMessage.value = null

  const basic = validateImageFile(file)
  if (!basic.ok) {
    errorMessage.value = basic.message
    emit('invalid', basic.message)
    return
  }

  reading.value = true
  try {
    const dimensions = await readImageDimensions(file)
    const full = validateImageFile(file, dimensions)
    if (!full.ok) {
      errorMessage.value = full.message
      emit('invalid', full.message)
      return
    }
    emit('selected', { file, dimensions })
  } catch (error) {
    const message = error instanceof Error ? error.message : 'The image could not be read.'
    errorMessage.value = message
    emit('invalid', message)
  } finally {
    reading.value = false
  }
}

function openFilePicker(): void {
  fileInput.value?.click()
}

function onInputChange(event: Event): void {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files ?? [])
  input.value = ''
  if (files.length > 1) {
    errorMessage.value = 'Please select one image at a time.'
    emit('invalid', errorMessage.value)
    return
  }
  void processFile(files[0])
}

function onDrop(event: DragEvent): void {
  dragging.value = false
  const files = Array.from(event.dataTransfer?.files ?? [])
  if (files.length > 1) {
    errorMessage.value = 'Please select one image at a time.'
    emit('invalid', errorMessage.value)
    return
  }
  void processFile(files[0])
}

function onDragOver(event: DragEvent): void {
  event.preventDefault()
  dragging.value = true
}

function onDragLeave(): void {
  dragging.value = false
}

function onPaste(event: ClipboardEvent): void {
  const file = Array.from(event.clipboardData?.files ?? []).find((item) =>
    item.type.startsWith('image/'),
  )
  if (file) {
    void processFile(file)
  } else {
    // 02 §5: clipboard tanpa gambar diabaikan dengan pesan singkat.
    errorMessage.value = 'Clipboard does not contain an image.'
  }
}

async function onScreenCapture(): Promise<void> {
  capturing.value = true
  errorMessage.value = null
  try {
    const file = await captureScreenFrame()
    await processFile(file)
  } catch (error) {
    const name = error instanceof DOMException ? error.name : ''
    if (name !== 'NotAllowedError') {
      const message = error instanceof Error ? error.message : 'Screen capture failed.'
      errorMessage.value = message
      emit('invalid', message)
    }
  } finally {
    capturing.value = false
  }
}

onMounted(() => window.addEventListener('paste', onPaste))
onBeforeUnmount(() => window.removeEventListener('paste', onPaste))
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-4">
    <div
      class="relative flex min-h-[280px] flex-1 flex-col items-center justify-center gap-4 rounded-lg border-[1.5px] border-dashed border-primary p-6 text-center transition-colors"
      :class="dragging ? 'bg-tint' : ''"
      :style="dragging ? undefined : { backgroundImage: 'var(--grad-soft)' }"
      @drop.prevent="onDrop"
      @dragover="onDragOver"
      @dragleave="onDragLeave"
    >
      <input
        ref="fileInput"
        type="file"
        class="sr-only"
        accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
        @change="onInputChange"
      >

      <span
        class="flex size-16 items-center justify-center rounded-pill bg-surface/80 text-primary [&_svg]:size-8"
        aria-hidden="true"
      >
        <ImageUp />
      </span>

      <div class="flex flex-col gap-2">
        <h2 class="type-h2 text-ink-deep">
          Drop an image or paste a screenshot
        </h2>
        <p class="mx-auto max-w-md type-body text-muted-foreground">
          Upload a clear image of the ingredient list or barcode. JPEG, PNG, or WEBP · 8 MB · 20 MP.
        </p>
      </div>

      <div class="flex flex-wrap items-center justify-center gap-3">
        <Button
          :loading="reading"
          @click="openFilePicker"
        >
          <Upload />
          Choose file
        </Button>
        <Button
          v-if="screenSupported"
          variant="outline"
          :loading="capturing"
          @click="onScreenCapture"
        >
          <MonitorUp />
          Capture screen
        </Button>
      </div>

      <p class="flex items-center gap-1.5 type-caption text-subtle">
        <ClipboardPaste
          class="size-4"
          aria-hidden="true"
        />
        You can also paste from the clipboard with Ctrl/Cmd+V.
      </p>

      <p
        v-if="errorMessage"
        role="alert"
        class="max-w-md rounded-md bg-danger-soft px-3 py-2 type-caption text-danger"
      >
        {{ errorMessage }}
      </p>
    </div>
  </div>
</template>
