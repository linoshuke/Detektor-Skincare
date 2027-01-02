<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Trash2 } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/ui/dialog'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import FlagPicker from './FlagPicker.vue'
import {
  validateFlagAssignments,
  type AdminBpomStatus,
  type AdminHalalStatus,
  type AdminProduct,
  type AdminProductInput,
  type IngredientFlagAssignment,
} from '../services/adminCatalogMock'

const props = withDefaults(
  defineProps<{
    open: boolean
    product?: AdminProduct | null
    prefill?: AdminProductInput | null
    showDelete?: boolean
  }>(),
  { product: null, prefill: null, showDelete: false },
)

const emit = defineEmits<{
  'update:open': [value: boolean]
  save: [input: AdminProductInput]
  delete: [id: string]
}>()

const HALAL_STATUSES: readonly AdminHalalStatus[] = [
  'verified',
  'label_only',
  'not_found',
  'unknown',
  'needs_review',
  'cert_expired',
]
const BPOM_STATUSES: readonly AdminBpomStatus[] = [
  'verified',
  'not_found',
  'unknown',
  'needs_review',
]

const name = ref('')
const brand = ref('')
const bpomNumber = ref('')
const halalNumber = ref('')
const halalStatus = ref<AdminHalalStatus>('unknown')
const bpomStatus = ref<AdminBpomStatus>('unknown')
const compositionText = ref('')
const flags = ref<IngredientFlagAssignment[]>([])
const formError = ref<string | null>(null)
const confirmDelete = ref(false)

const isEdit = computed(() => Boolean(props.product))
const composition = computed(() =>
  compositionText.value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean),
)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    const source = props.product ?? props.prefill
    name.value = source?.name ?? ''
    brand.value = source?.brand ?? ''
    bpomNumber.value = source?.bpomNumber ?? ''
    halalNumber.value = source?.halalNumber ?? ''
    halalStatus.value = source?.halalStatus ?? 'unknown'
    bpomStatus.value = source?.bpomStatus ?? 'unknown'
    compositionText.value = (source?.composition ?? []).join('\n')
    flags.value = (source?.flags ?? []).map((item) => ({ ...item }))
    formError.value = null
    confirmDelete.value = false
  },
)

function onOpenChange(value: boolean): void {
  emit('update:open', value)
}

function onSubmit(): void {
  formError.value = null
  if (!name.value.trim()) {
    formError.value = 'Nama produk wajib diisi.'
    return
  }
  const flagError = validateFlagAssignments(flags.value)
  if (flagError) {
    formError.value = flagError
    return
  }
  emit('save', {
    name: name.value.trim(),
    brand: brand.value.trim(),
    bpomNumber: bpomNumber.value.trim(),
    halalNumber: halalNumber.value.trim(),
    halalStatus: halalStatus.value,
    bpomStatus: bpomStatus.value,
    composition: composition.value,
    flags: flags.value,
  })
  emit('update:open', false)
}

function onDelete(): void {
  if (!props.product) return
  emit('delete', props.product.id)
  emit('update:open', false)
}
</script>

<template>
  <Dialog
    :open="open"
    @update:open="onOpenChange"
  >
    <DialogContent
      class="w-[min(520px,100%-48px)] max-h-[90dvh] gap-0 overflow-hidden p-0"
      :show-close="true"
    >
      <DialogHeader class="shrink-0 border-b border-line-soft px-6 py-5">
        <DialogTitle class="type-h2 text-ink-deep">
          {{ isEdit ? 'Ubah Produk' : 'Tambah Produk' }}
        </DialogTitle>
        <DialogDescription class="type-body text-muted-foreground">
          Data disimpan pada mock lokal (CR-024); tidak dikirim ke backend.
        </DialogDescription>
      </DialogHeader>

      <form
        class="flex min-h-0 flex-1 flex-col"
        @submit.prevent="onSubmit"
      >
        <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-6 py-5">
          <div class="grid gap-3 tablet:grid-cols-2">
            <div class="flex flex-col gap-1.5">
              <label
                for="product-name"
                class="type-label text-ink-deep"
              >Nama produk *</label>
              <Input
                id="product-name"
                v-model="name"
                placeholder="Nama produk"
              />
            </div>
            <div class="flex flex-col gap-1.5">
              <label
                for="product-brand"
                class="type-label text-ink-deep"
              >Brand</label>
              <Input
                id="product-brand"
                v-model="brand"
                placeholder="Nama brand"
              />
            </div>
          </div>

          <div class="grid gap-3 tablet:grid-cols-2">
            <div class="flex flex-col gap-1.5">
              <label
                for="product-bpom"
                class="type-label text-ink-deep"
              >Nomor BPOM</label>
              <Input
                id="product-bpom"
                v-model="bpomNumber"
                class="nums-tabular"
                placeholder="NA18231200001"
              />
            </div>
            <div class="flex flex-col gap-1.5">
              <label
                for="product-halal-no"
                class="type-label text-ink-deep"
              >Nomor BPJPH</label>
              <Input
                id="product-halal-no"
                v-model="halalNumber"
                class="nums-tabular"
                placeholder="ID001000001"
              />
            </div>
          </div>

          <div class="grid gap-3 tablet:grid-cols-2">
            <div class="flex flex-col gap-1.5">
              <label
                for="product-halal-status"
                class="type-label text-ink-deep"
              >Status Halal</label>
              <select
                id="product-halal-status"
                v-model="halalStatus"
                class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
              >
                <option
                  v-for="status in HALAL_STATUSES"
                  :key="status"
                  :value="status"
                >
                  {{ status }}
                </option>
              </select>
            </div>
            <div class="flex flex-col gap-1.5">
              <label
                for="product-bpom-status"
                class="type-label text-ink-deep"
              >Status BPOM</label>
              <select
                id="product-bpom-status"
                v-model="bpomStatus"
                class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
              >
                <option
                  v-for="status in BPOM_STATUSES"
                  :key="status"
                  :value="status"
                >
                  {{ status }}
                </option>
              </select>
            </div>
          </div>

          <div class="flex flex-col gap-1.5">
            <label
              for="product-composition"
              class="type-label text-ink-deep"
            >Komposisi (satu bahan per baris)</label>
            <Textarea
              id="product-composition"
              v-model="compositionText"
              :rows="3"
              placeholder="Aqua&#10;Glycerin&#10;Parfum"
            />
          </div>

          <FlagPicker
            v-model="flags"
            :ingredients="composition"
          />

          <p
            v-if="formError"
            class="type-label text-danger"
            role="alert"
          >
            {{ formError }}
          </p>

          <div
            v-if="showDelete && product"
            class="rounded-md border border-danger/20 bg-danger-soft p-3"
          >
            <template v-if="!confirmDelete">
              <Button
                variant="outline-danger"
                size="default"
                @click="confirmDelete = true"
              >
                <Trash2
                  class="size-[18px]"
                  aria-hidden="true"
                />
                Hapus Produk
              </Button>
            </template>
            <div
              v-else
              class="flex flex-col gap-2"
            >
              <p class="type-label text-danger">
                Hapus "{{ product.name }}" dari mock? Tindakan ini tidak dapat dibatalkan.
              </p>
              <div class="flex flex-wrap gap-2">
                <Button
                  variant="danger"
                  @click="onDelete"
                >
                  Ya, hapus
                </Button>
                <Button
                  variant="secondary"
                  @click="confirmDelete = false"
                >
                  Batal
                </Button>
              </div>
            </div>
          </div>
        </div>

        <DialogFooter class="flex flex-row shrink-0 justify-end gap-2 border-t border-line-soft px-6 py-4">
          <Button
            variant="secondary"
            type="button"
            @click="onOpenChange(false)"
          >
            Batal
          </Button>
          <Button
            variant="primary"
            type="submit"
          >
            Simpan
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
</template>
