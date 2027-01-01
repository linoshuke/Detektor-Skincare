<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, X } from 'lucide-vue-next'
import CameraView from '../components/CameraView.vue'
import ImageUploadView from '../components/ImageUploadView.vue'
import OcrCorrectionForm from '../components/OcrCorrectionForm.vue'
import AiAnswer from '../components/AiAnswer.vue'
import Button from '@/shared/ui/button/Button.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import ErrorState from '@/shared/components/ErrorState.vue'
import { useScanDraft } from '../composables/useScanDraft'
import { detectDeviceKind } from '../lib/device'
import { isQuotaExhausted, quotaExhaustedMessage, type ImageDimensions } from '../lib/attachments'
import {
  createCheckFromOcrScan,
  getOcrQuota,
  updateOcrScan,
  uploadOcrScan,
  type OcrCorrectionInput,
  type OcrQuota,
  type OcrScan,
} from '../services/ocr'
import { createChatSession, type ChatTurn } from '../services/chats'
import { selectCheckCandidate, type CheckDetail } from '../services/checks'
import { ApiError } from '@/shared/services/api'

type ScanView = 'capture' | 'upload' | 'preview' | 'correct' | 'result'

const route = useRoute()
const router = useRouter()
const scanDraft = useScanDraft()

const deviceKind = detectDeviceKind()
const isMobileDevice = deviceKind === 'mobile'

const scanMode = ref<'photo' | 'barcode'>('photo')
const view = ref<ScanView>(isMobileDevice ? 'capture' : 'upload')
const previewReturn = ref<'capture' | 'upload'>(isMobileDevice ? 'capture' : 'upload')

const pendingFile = ref<File | null>(null)
const previewUrl = ref<string | null>(null)
const ocrScan = ref<OcrScan | null>(null)
const checkResult = ref<CheckDetail | null>(null)
const selectingCandidate = ref(false)

const busy = ref(false)
const busyLabel = ref('Processing…')
const errorMessage = ref<string | null>(null)
const requestId = ref<string | null>(null)
const quota = ref<OcrQuota | null>(null)

const resultTurn = computed<ChatTurn | null>(() =>
  checkResult.value ? (checkResult.value as unknown as ChatTurn) : null,
)

function initializeFromRoute(): void {
  const source = route.query.source === 'camera' ? 'camera' : 'photos'
  if (!isMobileDevice) {
    view.value = 'upload'
    previewReturn.value = 'upload'
    return
  }

  if (source === 'photos') {
    if (scanDraft.pendingImage.value && scanDraft.previewUrl.value) {
      pendingFile.value = scanDraft.pendingImage.value
      previewUrl.value = scanDraft.previewUrl.value
      previewReturn.value = 'upload'
      view.value = 'preview'
    } else {
      view.value = 'upload'
      previewReturn.value = 'upload'
    }
  } else {
    view.value = 'capture'
    previewReturn.value = 'capture'
  }
}
initializeFromRoute()

async function refreshQuota(): Promise<void> {
  try {
    quota.value = await getOcrQuota()
  } catch {
    // Server tetap sumber kebenaran saat upload; precheck kuota bersifat optimistis.
    quota.value = null
  }
}

onMounted(() => {
  void refreshQuota()
})

function setPendingFile(file: File): void {
  scanDraft.setImage(file)
  pendingFile.value = file
  previewUrl.value = scanDraft.previewUrl.value
  errorMessage.value = null
  view.value = 'preview'
}

function onCameraCapture(file: File): void {
  previewReturn.value = 'capture'
  setPendingFile(file)
}

function onImageSelected(payload: { file: File; dimensions: ImageDimensions }): void {
  previewReturn.value = 'upload'
  setPendingFile(payload.file)
}

function openGallery(): void {
  view.value = 'upload'
}

function retakeOrChange(): void {
  errorMessage.value = null
  view.value = previewReturn.value
}

function goBack(): void {
  if (view.value === 'correct') {
    view.value = 'preview'
    return
  }
  if (view.value === 'preview') {
    view.value = previewReturn.value
    return
  }
  void router.push('/')
}

async function uploadCurrentFile(): Promise<void> {
  if (!pendingFile.value || busy.value) return
  if (isQuotaExhausted(quota.value)) {
    errorMessage.value = quotaExhaustedMessage(quota.value)
    requestId.value = null
    return
  }

  busy.value = true
  busyLabel.value = 'Reading label…'
  errorMessage.value = null
  requestId.value = null
  try {
    ocrScan.value = await uploadOcrScan(pendingFile.value, pendingFile.value.name)
    quota.value = ocrScan.value.quota
    view.value = 'correct'
  } catch (error) {
    if (error instanceof ApiError) {
      errorMessage.value = error.message
      requestId.value = error.requestId
    } else {
      errorMessage.value = error instanceof Error ? error.message : 'OCR upload failed.'
    }
  } finally {
    busy.value = false
  }
}

async function submitCorrections(corrections: OcrCorrectionInput): Promise<void> {
  if (!ocrScan.value || busy.value) return
  busy.value = true
  busyLabel.value = 'Running analysis…'
  errorMessage.value = null
  requestId.value = null
  try {
    const corrected = await updateOcrScan(ocrScan.value.id, corrections)
    ocrScan.value = corrected
    checkResult.value = await createCheckFromOcrScan(corrected.id)
    view.value = 'result'
  } catch (error) {
    if (error instanceof ApiError) {
      errorMessage.value = error.message
      requestId.value = error.requestId
    } else {
      errorMessage.value = error instanceof Error ? error.message : 'Analysis could not be completed.'
    }
  } finally {
    busy.value = false
  }
}

async function onSelectCandidate(barcode: string): Promise<void> {
  if (!checkResult.value || selectingCandidate.value) return
  selectingCandidate.value = true
  try {
    checkResult.value = await selectCheckCandidate(checkResult.value.id, barcode)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : 'Could not select candidate.'
  } finally {
    selectingCandidate.value = false
  }
}

async function askFromResult(question: string): Promise<void> {
  try {
    const result = await createChatSession(question)
    await router.push(`/chat/${result.session.id}`)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : 'Could not open chat.'
  }
}

function startNewScan(): void {
  scanDraft.clear()
  pendingFile.value = null
  previewUrl.value = null
  ocrScan.value = null
  checkResult.value = null
  errorMessage.value = null
  view.value = isMobileDevice ? 'capture' : 'upload'
}
</script>

<template>
  <main class="flex min-h-0 flex-1 flex-col overflow-hidden bg-bg text-ink">
    <header
      class="grid h-14 shrink-0 grid-cols-[44px_1fr_44px] items-center border-b border-line-soft bg-surface/90 px-2 backdrop-blur tablet:h-16 tablet:px-4"
    >
      <IconButton
        label="Back"
        variant="ghost"
        @click="goBack"
      >
        <ArrowLeft />
      </IconButton>
      <h1 class="text-center type-h3 text-ink-deep">
        Scan product
      </h1>
      <IconButton
        label="Close scan"
        variant="ghost"
        @click="router.push('/')"
      >
        <X />
      </IconButton>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto">
      <div class="mx-auto flex min-h-full w-full max-w-[1100px] flex-col gap-4 p-4 tablet:p-6">
        <div
          v-if="view === 'capture' || view === 'upload' || view === 'preview'"
          class="flex h-[33px] shrink-0 items-center gap-2 rounded-pill bg-tint px-4 type-caption text-primary"
        >
          <span
            class="size-2 shrink-0 rounded-full bg-primary"
            aria-hidden="true"
          />
          <span class="truncate">MVP checks: Ingredients · BPOM · Halal · Expiry</span>
        </div>

        <div
          v-if="view === 'capture' || view === 'upload'"
          class="mx-auto flex h-[46px] w-[215px] shrink-0 items-center rounded-pill border border-line bg-surface p-1"
          role="tablist"
          aria-label="Scan mode"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="scanMode === 'photo'"
            class="h-9 flex-1 rounded-pill type-button transition-colors"
            :class="scanMode === 'photo' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
            @click="scanMode = 'photo'"
          >
            Photo
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="scanMode === 'barcode'"
            class="h-9 flex-1 rounded-pill type-button transition-colors"
            :class="scanMode === 'barcode' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
            @click="scanMode = 'barcode'"
          >
            Barcode
          </button>
        </div>

        <CameraView
          v-if="view === 'capture'"
          :scan-mode="scanMode"
          @capture="onCameraCapture"
          @gallery="openGallery"
        />

        <ImageUploadView
          v-else-if="view === 'upload'"
          @selected="onImageSelected"
        />

        <section
          v-else-if="view === 'preview'"
          class="flex min-h-0 flex-1 flex-col gap-4"
        >
          <div class="flex min-h-[280px] flex-1 items-center justify-center overflow-hidden rounded-lg border border-line-soft bg-surface p-3">
            <img
              v-if="previewUrl"
              :src="previewUrl"
              alt="Selected product label preview"
              class="max-h-[60dvh] w-full rounded-md object-contain"
            >
          </div>

          <ErrorState
            v-if="errorMessage"
            :message="errorMessage"
            :request-id="requestId"
            retry-label="Try upload again"
            :retrying="busy"
            @retry="uploadCurrentFile"
          />

          <div class="flex shrink-0 flex-col-reverse gap-3 tablet:flex-row tablet:justify-center">
            <Button
              variant="secondary"
              :disabled="busy"
              @click="retakeOrChange"
            >
              {{ previewReturn === 'capture' ? 'Retake' : 'Change image' }}
            </Button>
            <Button
              :loading="busy"
              @click="uploadCurrentFile"
            >
              Use photo
            </Button>
          </div>
        </section>

        <OcrCorrectionForm
          v-else-if="view === 'correct' && ocrScan"
          :scan="ocrScan"
          :submitting="busy"
          @submit="submitCorrections"
          @cancel="view = 'preview'"
        />

        <section
          v-else-if="view === 'result' && resultTurn"
          class="flex flex-col gap-4"
        >
          <AiAnswer
            :turn="resultTurn"
            :selecting="selectingCandidate"
            :show-actions="false"
            @ask="askFromResult"
            @select-candidate="onSelectCandidate"
          />
          <div class="flex flex-col-reverse gap-3 tablet:flex-row tablet:justify-center">
            <Button
              variant="secondary"
              @click="router.push('/')"
            >
              Back to chat
            </Button>
            <Button @click="startNewScan">
              Scan another product
            </Button>
          </div>
        </section>

        <div
          v-if="busy && view !== 'correct'"
          class="fixed inset-0 z-40 grid place-items-center bg-overlay px-6"
          role="status"
          aria-live="polite"
        >
          <div class="flex items-center gap-3 rounded-lg bg-surface px-5 py-4 shadow-overlay">
            <span
              class="size-5 animate-spin rounded-full border-2 border-line border-t-primary"
              aria-hidden="true"
            />
            <p class="type-body text-ink-deep">
              {{ busyLabel }}
            </p>
          </div>
        </div>
      </div>
    </div>
  </main>
</template>
