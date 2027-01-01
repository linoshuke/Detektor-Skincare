<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ImagePlus, Send } from 'lucide-vue-next'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/shared/ui/dialog'
import Button from '@/shared/ui/button/Button.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import { toast } from '@/shared/components/toast'
import {
  createMockErrorReport,
  isReportMockEnabled,
  REPORT_MOCK_BADGE,
} from '../services/reportErrorMock'

const props = defineProps<{
  open: boolean
  context?: string
}>()

const emit = defineEmits<{ 'update:open': [open: boolean] }>()

const enabled = isReportMockEnabled()
const imageName = ref('')
const form = reactive({
  summary: '',
  details: '',
  contact: '',
})

watch(
  () => props.open,
  (open) => {
    if (open) imageName.value = ''
  },
)

function onImageChange(event: Event): void {
  imageName.value = (event.target as HTMLInputElement).files?.[0]?.name ?? ''
}

function submit(): void {
  if (!form.summary.trim()) {
    toast.error('Add a short summary')
    return
  }
  createMockErrorReport({
    summary: form.summary.trim(),
    details: form.details.trim(),
    contact: form.contact.trim(),
    context: props.context,
    imageName: imageName.value,
  })
  toast.success('Report saved in local mock storage', {
    description: 'MOCK · CR-024 — no report was sent to the server.',
  })
  form.summary = ''
  form.details = ''
  form.contact = ''
  emit('update:open', false)
}
</script>

<template>
  <Dialog
    :open="open"
    @update:open="emit('update:open', $event)"
  >
    <DialogContent class="max-h-[90dvh] overflow-y-auto">
      <DialogTitle>Report system error</DialogTitle>
      <DialogDescription>
        Tell us what happened and where the issue occurred.
      </DialogDescription>

      <div
        v-if="!enabled"
        class="flex flex-col gap-3 rounded-lg bg-warning-soft p-4"
      >
        <span class="w-fit rounded-pill bg-surface px-2 py-0.5 type-badge text-warning">
          Gap · CR-024
        </span>
        <p class="type-body text-ink">
          The error-report endpoint is not available in the active backend. The form is provided as a marked local mock when
          <code>VITE_USE_MOCK_DATA=true</code> and <code>reports</code> is enabled.
        </p>
        <Button
          variant="secondary"
          class="self-end"
          @click="emit('update:open', false)"
        >
          Close
        </Button>
      </div>

      <form
        v-else
        class="flex flex-col gap-3"
        @submit.prevent="submit"
      >
        <span class="w-fit rounded-pill bg-warning-soft px-2 py-0.5 type-badge text-warning">
          {{ REPORT_MOCK_BADGE }}
        </span>

        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">What happened?</span>
          <Input
            v-model="form.summary"
            required
            placeholder="Short summary"
          />
        </label>

        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">Where did it happen?</span>
          <Input
            :model-value="context"
            disabled
            placeholder="Current page or action"
          />
        </label>

        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">Details</span>
          <Textarea
            v-model="form.details"
            :rows="4"
            placeholder="Steps, expected result, and actual result."
          />
        </label>

        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">Contact (optional)</span>
          <Input
            v-model="form.contact"
            type="email"
            placeholder="you@example.com"
          />
        </label>

        <label class="flex min-h-11 cursor-pointer items-center gap-2 rounded-md border border-line px-3 type-label text-primary hover:bg-tint">
          <ImagePlus
            class="size-4"
            aria-hidden="true"
          />
          <span class="truncate">{{ imageName || 'Add screenshot (mock metadata only)' }}</span>
          <input
            type="file"
            class="sr-only"
            accept="image/jpeg,image/png,image/webp"
            @change="onImageChange"
          >
        </label>

        <div class="flex justify-end gap-3">
          <Button
            type="button"
            variant="secondary"
            @click="emit('update:open', false)"
          >
            Cancel
          </Button>
          <Button type="submit">
            <Send />
            Send report
          </Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>
</template>
