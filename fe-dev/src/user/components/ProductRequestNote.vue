<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ImagePlus, Send } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import { toast } from '@/shared/components/toast'
import {
  createMockProductRequest,
  isProductRequestMockEnabled,
  PRODUCT_REQUEST_MOCK_BADGE,
} from '../services/productRequestMock'

const props = withDefaults(
  defineProps<{
    productName?: string | null
    brand?: string | null
    bpomNumber?: string | null
  }>(),
  { productName: '', brand: '', bpomNumber: '' },
)

const enabled = computed(() => isProductRequestMockEnabled())
const open = ref(false)
const photoName = ref('')
const form = reactive({
  productName: props.productName ?? '',
  brand: props.brand ?? '',
  bpomNumber: props.bpomNumber ?? '',
  note: '',
})

function onPhotoChange(event: Event): void {
  const file = (event.target as HTMLInputElement).files?.[0]
  photoName.value = file?.name ?? ''
}

function submit(): void {
  if (!form.productName.trim()) {
    toast.error('Product name is required')
    return
  }
  createMockProductRequest({
    productName: form.productName.trim(),
    brand: form.brand.trim(),
    bpomNumber: form.bpomNumber.trim(),
    note: form.note.trim(),
    photoName: photoName.value,
  })
  toast.success('Request saved in local mock storage', {
    description: 'MOCK · CR-024 — no data was sent to the server.',
  })
  open.value = false
  form.note = ''
  photoName.value = ''
}
</script>

<template>
  <section
    v-if="enabled"
    class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-4"
    aria-label="Product request note"
  >
    <div class="flex flex-wrap items-center gap-2">
      <h3 class="type-h3 text-ink-deep">
        Can&apos;t verify this product?
      </h3>
      <span class="rounded-pill bg-warning-soft px-2 py-0.5 type-badge text-warning">
        {{ PRODUCT_REQUEST_MOCK_BADGE }}
      </span>
    </div>

    <p class="type-body text-muted-foreground">
      Send a product request for admin review. This temporary demo stores the note locally only.
    </p>

    <Button
      v-if="!open"
      variant="outline"
      class="self-start"
      @click="open = true"
    >
      Request this product
    </Button>

    <form
      v-else
      class="flex flex-col gap-3"
      @submit.prevent="submit"
    >
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Product name</span>
        <Input
          v-model="form.productName"
          required
        />
      </label>
      <div class="grid grid-cols-1 gap-3 tablet:grid-cols-2">
        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">Brand</span>
          <Input v-model="form.brand" />
        </label>
        <label class="flex flex-col gap-1.5">
          <span class="type-label text-ink-deep">BPOM number</span>
          <Input
            v-model="form.bpomNumber"
            class="nums-tabular"
          />
        </label>
      </div>
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Note</span>
        <Textarea
          v-model="form.note"
          :rows="3"
          placeholder="Add the variant, size, or details from the package."
        />
      </label>
      <label class="flex min-h-11 cursor-pointer items-center gap-2 rounded-md border border-line px-3 type-label text-primary transition-colors hover:bg-tint">
        <ImagePlus
          class="size-4"
          aria-hidden="true"
        />
        <span class="truncate">{{ photoName || 'Add package photo (mock only)' }}</span>
        <input
          type="file"
          class="sr-only"
          accept="image/jpeg,image/png,image/webp"
          @change="onPhotoChange"
        >
      </label>
      <div class="flex justify-end gap-3">
        <Button
          type="button"
          variant="secondary"
          @click="open = false"
        >
          Cancel
        </Button>
        <Button type="submit">
          <Send />
          Send request
        </Button>
      </div>
    </form>
  </section>
</template>
