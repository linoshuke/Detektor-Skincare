<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  PopoverContent,
  PopoverPortal,
  PopoverRoot,
  PopoverTrigger,
} from 'reka-ui'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from '@/shared/ui/sheet'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import AttachmentPanel from './AttachmentPanel.vue'
import { getOcrQuota, type OcrQuota } from '../services/ocr'
import type { AttachmentActionId, ImageDimensions } from '../lib/attachments'

const props = defineProps<{ open: boolean }>()

const emit = defineEmits<{
  'update:open': [open: boolean]
  action: [action: Exclude<AttachmentActionId, 'photos' | 'camera'>, prompt: string]
  camera: []
  'file-selected': [payload: { file: File; dimensions: ImageDimensions }]
  'file-invalid': [message: string]
}>()

const { screenClass } = useScreenClass()
// SSR dan hydration awal memakai bentuk Sheet yang sama; Popover desktop
// dipasang setelah mount agar tidak terjadi mismatch markup.
const mounted = ref(false)
onMounted(() => {
  mounted.value = true
})
const isDesktop = computed(() => mounted.value && screenClass.value === 'desktop')

const quota = ref<OcrQuota | null>(null)
const quotaLoading = ref(false)
const quotaLoaded = ref(false)

watch(
  () => props.open,
  async (open) => {
    if (!open || quotaLoaded.value || quotaLoading.value) return
    quotaLoading.value = true
    try {
      quota.value = await getOcrQuota()
      quotaLoaded.value = true
    } catch {
      // Kuota bersifat proteksi tambahan; server tetap sumber kebenaran saat upload 4d.
      quota.value = null
    } finally {
      quotaLoading.value = false
    }
  },
)

function onOpenChange(open: boolean): void {
  emit('update:open', open)
}

function onAction(
  action: Exclude<AttachmentActionId, 'photos' | 'camera'>,
  prompt: string,
): void {
  emit('action', action, prompt)
}

function onCamera(): void {
  emit('camera')
}

function onFileSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  emit('file-selected', payload)
}

function onFileInvalid(message: string): void {
  emit('file-invalid', message)
}
</script>

<template>
  <PopoverRoot
    v-if="isDesktop"
    :open="open"
    @update:open="onOpenChange"
  >
    <PopoverTrigger as-child>
      <slot name="trigger" />
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        align="start"
        side="top"
        :side-offset="12"
        aria-labelledby="attachment-popover-title"
        aria-describedby="attachment-popover-description"
        class="z-50 w-[var(--insight-panel)] max-w-[calc(100vw-2rem)] rounded-lg border border-line-soft bg-surface p-4 shadow-overlay focus-visible:outline-none"
      >
        <h2
          id="attachment-popover-title"
          class="sr-only"
        >
          Add attachment
        </h2>
        <p
          id="attachment-popover-description"
          class="sr-only"
        >
          Choose Photos, OCR Camera, PAO shelf life, BPJPH and BPOM check, or ingredients check.
        </p>
        <AttachmentPanel
          :quota="quota"
          :quota-loading="quotaLoading"
          @action="onAction"
          @camera="onCamera"
          @file-selected="onFileSelected"
          @file-invalid="onFileInvalid"
        />
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>

  <Sheet
    v-else
    :open="open"
    @update:open="onOpenChange"
  >
    <SheetTrigger as-child>
      <slot name="trigger" />
    </SheetTrigger>
    <SheetContent
      side="bottom"
      :show-close="false"
      class="gap-0 p-4"
    >
      <SheetTitle class="sr-only">
        Add attachment
      </SheetTitle>
      <SheetDescription class="sr-only">
        Choose Photos, OCR Camera, PAO shelf life, BPJPH and BPOM check, or ingredients check.
      </SheetDescription>
      <AttachmentPanel
        :quota="quota"
        :quota-loading="quotaLoading"
        @action="onAction"
        @camera="onCamera"
        @file-selected="onFileSelected"
        @file-invalid="onFileInvalid"
      />
    </SheetContent>
  </Sheet>
</template>
