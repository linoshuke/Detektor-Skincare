<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Camera, Image as ImageIcon, ScanLine } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import { useScanDraft } from '../composables/useScanDraft'
import { IMAGE_UPLOAD_LIMITS } from '../lib/attachments'

const route = useRoute()
const router = useRouter()
const { pendingImage, previewUrl } = useScanDraft()

const source = computed(() => (route.query.source === 'camera' ? 'camera' : 'photos'))
const sourceLabel = computed(() => (source.value === 'camera' ? 'OCR Camera' : 'Photos'))

function backToChat(): void {
  void router.push('/')
}
</script>

<template>
  <main class="flex min-h-dvh flex-col bg-bg text-ink">
    <header
      class="grid h-14 shrink-0 grid-cols-[44px_1fr_44px] items-center border-b border-line-soft bg-surface/85 px-2 backdrop-blur tablet:h-16 tablet:px-4"
    >
      <IconButton
        label="Back to chat"
        variant="ghost"
        @click="backToChat"
      >
        <ArrowLeft />
      </IconButton>
      <h1 class="text-center type-h3 text-ink-deep">
        Scan product
      </h1>
      <span aria-hidden="true" />
    </header>

    <section class="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center gap-6 px-4 py-8 tablet:px-6">
      <div
        class="flex flex-col items-center gap-4 rounded-lg border border-line-soft bg-surface p-6 text-center"
      >
        <span
          class="flex size-14 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-7"
          aria-hidden="true"
        >
          <ScanLine />
        </span>
        <div class="flex flex-col gap-2">
          <h2 class="type-h2 text-ink-deep">
            {{ sourceLabel }} selected
          </h2>
          <p class="type-body text-muted-foreground">
            Camera capture, image upload, OCR correction, candidate selection, and analysis
            results are implemented in Fase 4d.
          </p>
        </div>

        <div
          v-if="pendingImage && previewUrl"
          class="flex w-full flex-col gap-3 rounded-lg border border-line-soft bg-bg p-4"
        >
          <img
            :src="previewUrl"
            :alt="`Selected preview for ${pendingImage.name}`"
            class="max-h-72 w-full rounded-md object-contain"
          >
          <div class="flex items-center gap-2 text-left">
            <ImageIcon
              class="size-5 shrink-0 text-primary"
              aria-hidden="true"
            />
            <p class="min-w-0 truncate type-caption text-muted-foreground">
              {{ pendingImage.name }} · {{ Math.round(pendingImage.size / 1024) }} KB
            </p>
          </div>
        </div>

        <div
          v-else
          class="flex w-full items-center gap-3 rounded-lg bg-tint px-4 py-3 text-left"
        >
          <Camera
            class="size-5 shrink-0 text-primary"
            aria-hidden="true"
          />
          <p class="type-caption text-muted-foreground">
            JPEG, PNG, or WEBP · max {{ IMAGE_UPLOAD_LIMITS.maxBytes / 1024 / 1024 }} MB ·
            {{ IMAGE_UPLOAD_LIMITS.maxMegapixels }} MP · 10 successful uploads/day.
          </p>
        </div>

        <Button
          variant="outline"
          block
          @click="backToChat"
        >
          Back to chat
        </Button>
      </div>
    </section>
  </main>
</template>
