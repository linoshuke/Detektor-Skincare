<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  Camera,
  Image as ImageIcon,
  RefreshCw,
  SwitchCamera,
  VideoOff,
} from 'lucide-vue-next'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import Button from '@/shared/ui/button/Button.vue'
import { useCamera } from '../composables/useCamera'
import { captureVideoFrame } from '../lib/camera'

const props = withDefaults(defineProps<{ scanMode?: 'photo' | 'barcode' }>(), {
  scanMode: 'photo',
})

const emit = defineEmits<{
  capture: [file: File]
  gallery: []
}>()

const camera = useCamera()
const capturing = ref(false)

onMounted(() => {
  void camera.start('environment')
})

async function onShutter(): Promise<void> {
  const video = camera.videoElement.value
  if (!video || capturing.value || !camera.isReady.value) return
  capturing.value = true
  try {
    const file = await captureVideoFrame(video)
    emit('capture', file)
  } finally {
    capturing.value = false
  }
}
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-4">
    <div
      class="relative min-h-[280px] flex-1 overflow-hidden rounded-lg border border-line-soft"
      :style="{ backgroundImage: 'var(--grad-soft)' }"
    >
      <video
        :ref="camera.setVideoElement"
        class="absolute inset-0 h-full w-full object-cover"
        :class="camera.facingMode.value === 'user' ? '-scale-x-100' : ''"
        autoplay
        muted
        playsinline
        aria-label="Camera preview"
      />

      <div
        v-if="camera.isReady.value"
        class="pointer-events-none absolute inset-0 grid place-items-center"
        aria-hidden="true"
      >
        <div class="relative h-[240px] w-[240px]">
          <span class="absolute left-0 top-0 h-10 w-10 rounded-tl-lg border-l-[3px] border-t-[3px] border-primary" />
          <span class="absolute right-0 top-0 h-10 w-10 rounded-tr-lg border-r-[3px] border-t-[3px] border-primary" />
          <span class="absolute bottom-0 left-0 h-10 w-10 rounded-bl-lg border-b-[3px] border-l-[3px] border-primary" />
          <span class="absolute bottom-0 right-0 h-10 w-10 rounded-br-lg border-b-[3px] border-r-[3px] border-primary" />
          <span class="absolute left-6 right-6 top-1/2 h-[3px] -translate-y-1/2 rounded-pill bg-brand-accent shadow-glow-accent" />
        </div>
      </div>

      <div
        v-if="camera.status.value !== 'ready'"
        class="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-surface/80 px-6 text-center backdrop-blur-sm"
      >
        <span
          class="flex size-14 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-7"
          aria-hidden="true"
        >
          <VideoOff />
        </span>
        <div class="flex flex-col gap-2">
          <h2 class="type-h3 text-ink-deep">
            {{
              camera.status.value === 'requesting'
                ? 'Requesting camera access…'
                : camera.status.value === 'denied'
                  ? 'Camera access is blocked'
                  : 'Camera is unavailable'
            }}
          </h2>
          <p class="max-w-sm type-body text-muted-foreground">
            {{
              camera.errorMessage.value ??
                'Allow camera access to scan a label. You can also upload an image.'
            }}
          </p>
        </div>
        <div class="flex flex-wrap items-center justify-center gap-3">
          <Button
            v-if="camera.status.value === 'denied' || camera.status.value === 'error' || camera.status.value === 'unavailable'"
            variant="outline"
            @click="camera.start()"
          >
            <RefreshCw />
            Try again
          </Button>
          <Button
            v-if="camera.status.value === 'idle' || camera.status.value === 'requesting'"
            :loading="camera.status.value === 'requesting'"
            @click="camera.start()"
          >
            Allow camera
          </Button>
          <Button
            variant="secondary"
            @click="emit('gallery')"
          >
            <ImageIcon />
            Upload image
          </Button>
        </div>
      </div>

      <div
        v-if="camera.switching.value"
        class="absolute inset-0 grid place-items-center bg-surface/45"
        aria-live="polite"
      >
        <RefreshCw class="size-8 animate-spin text-primary" />
      </div>
    </div>

    <p class="text-center type-body text-muted-foreground">
      {{
        props.scanMode === 'barcode'
          ? 'Hold the barcode inside the frame.'
          : 'Hold the ingredient list or barcode inside the frame.'
      }}
    </p>

    <div class="grid h-[95px] shrink-0 grid-cols-[44px_84px_44px] items-center justify-between px-6">
      <IconButton
        label="Choose image from gallery"
        variant="outline"
        class="size-11"
        @click="emit('gallery')"
      >
        <ImageIcon />
      </IconButton>

      <button
        type="button"
        class="mx-auto flex size-[84px] items-center justify-center rounded-pill border-[5px] border-surface bg-primary text-primary-foreground shadow-primary transition-transform duration-150 hover:bg-primary-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary active:scale-95 disabled:opacity-50"
        :aria-label="capturing ? 'Capturing photo' : 'Take photo'"
        :disabled="!camera.isReady.value || capturing"
        @click="onShutter"
      >
        <Camera
          class="size-8"
          aria-hidden="true"
        />
      </button>

      <IconButton
        v-if="camera.hasMultipleCameras.value"
        label="Switch camera"
        variant="outline"
        class="size-11"
        :disabled="camera.switching.value"
        @click="camera.switchCamera()"
      >
        <SwitchCamera />
      </IconButton>
      <span
        v-else
        class="size-11"
        aria-hidden="true"
      />
    </div>
  </div>
</template>
