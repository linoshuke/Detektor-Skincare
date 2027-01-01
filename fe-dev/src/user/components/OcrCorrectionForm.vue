<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from '@/shared/ui/button/Button.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import type { OcrCorrectionInput, OcrScan } from '../services/ocr'

const props = defineProps<{
  scan: OcrScan
  submitting?: boolean
}>()

const emit = defineEmits<{
  submit: [corrections: OcrCorrectionInput]
  cancel: []
}>()

type FormState = {
  brand: string
  product_name: string
  bpom_number: string
  expiry: string
  pao_months: string
  ingredients_text: string
}

function field(key: keyof OcrCorrectionInput): string {
  const corrections = props.scan.corrections as Record<string, unknown>
  const extracted = props.scan.extracted as Record<string, unknown>
  const value = corrections[key] ?? extracted[key]
  return value === null || value === undefined ? '' : String(value)
}

const form = reactive<FormState>({
  brand: field('brand'),
  product_name: field('product_name'),
  bpom_number: field('bpom_number'),
  expiry: field('expiry'),
  pao_months: field('pao_months'),
  ingredients_text: field('ingredients_text'),
})

const validationError = ref<string | null>(null)

function onSubmit(): void {
  validationError.value = null
  const paoRaw = form.pao_months.trim()
  let paoMonths: number | null = null
  if (paoRaw) {
    paoMonths = Number(paoRaw)
    if (!Number.isInteger(paoMonths) || paoMonths < 1 || paoMonths > 36) {
      validationError.value = 'PAO must be a whole number from 1 to 36 months.'
      return
    }
  }

  if (form.ingredients_text.length > 15_000) {
    validationError.value = 'Ingredient text must be at most 15,000 characters.'
    return
  }

  emit('submit', {
    brand: form.brand.trim() || null,
    product_name: form.product_name.trim() || null,
    bpom_number: form.bpom_number.trim() || null,
    expiry: form.expiry.trim() || null,
    pao_months: paoMonths,
    ingredients_text: form.ingredients_text.trim() || null,
  })
}
</script>

<template>
  <form
    class="flex min-h-0 flex-1 flex-col gap-4"
    @submit.prevent="onSubmit"
  >
    <header class="flex flex-col gap-1">
      <h2 class="type-h2 text-ink-deep">
        Review scanned details
      </h2>
      <p class="type-body text-muted-foreground">
        Correct any field before running the analysis.
      </p>
    </header>

    <div class="grid min-h-0 flex-1 grid-cols-1 gap-3 overflow-y-auto pr-1 tablet:grid-cols-2">
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Brand</span>
        <Input
          v-model="form.brand"
          maxlength="128"
          placeholder="e.g. Wardah"
        />
      </label>

      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Product name</span>
        <Input
          v-model="form.product_name"
          maxlength="500"
          placeholder="Product name"
        />
      </label>

      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">BPOM number</span>
        <Input
          v-model="form.bpom_number"
          maxlength="64"
          placeholder="NA..."
          class="nums-tabular"
        />
      </label>

      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Expiry date</span>
        <Input
          v-model="form.expiry"
          maxlength="64"
          placeholder="YYYY-MM or date on package"
        />
      </label>

      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">PAO (months)</span>
        <Input
          v-model="form.pao_months"
          type="number"
          min="1"
          max="36"
          step="1"
          placeholder="12"
          class="nums-tabular"
        />
      </label>

      <label class="flex flex-col gap-1.5 tablet:col-span-2">
        <span class="type-label text-ink-deep">Ingredient list</span>
        <Textarea
          v-model="form.ingredients_text"
          :rows="7"
          maxlength="15000"
          placeholder="Paste or correct the ingredient list"
        />
      </label>

      <details class="tablet:col-span-2 rounded-md border border-line-soft bg-bg px-3 py-2">
        <summary class="cursor-pointer type-label text-primary">
          Raw OCR text
        </summary>
        <p class="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap type-caption leading-5 text-muted-foreground">
          {{ scan.ocr_text || 'No raw OCR text was returned.' }}
        </p>
      </details>
    </div>

    <p
      v-if="validationError"
      role="alert"
      class="rounded-md bg-danger-soft px-3 py-2 type-caption text-danger"
    >
      {{ validationError }}
    </p>

    <footer class="flex shrink-0 flex-col-reverse gap-3 tablet:flex-row tablet:justify-end">
      <Button
        type="button"
        variant="secondary"
        :disabled="submitting"
        @click="emit('cancel')"
      >
        Back
      </Button>
      <Button
        type="submit"
        :loading="submitting"
      >
        Analyze product
      </Button>
    </footer>
  </form>
</template>
