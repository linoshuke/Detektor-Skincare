<script setup lang="ts">
import { computed, ref } from 'vue'
import { Plus, Trash2 } from 'lucide-vue-next'
import FlagChip from '@/shared/components/FlagChip.vue'
import Button from '@/shared/ui/button/Button.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import {
  FLAG_PICKER_OPTIONS,
  requiresFlagEvidence,
  type IngredientFlagAssignment,
} from '../services/adminCatalogMock'

const props = defineProps<{
  modelValue: IngredientFlagAssignment[]
  /** Bahan dari komposisi produk; bila kosong user bisa mengetik manual. */
  ingredients?: string[]
}>()

const emit = defineEmits<{ 'update:modelValue': [value: IngredientFlagAssignment[]] }>()

const ingredient = ref('')
const customIngredient = ref('')
const flag = ref('')
const reason = ref('')
const source = ref('')
const formError = ref<string | null>(null)

const ingredientOptions = computed(() => props.ingredients ?? [])
const selectedIngredient = computed(() =>
  ingredient.value === '__custom__' ? customIngredient.value.trim() : ingredient.value.trim(),
)
const evidenceRequired = computed(() => (flag.value ? requiresFlagEvidence(flag.value) : false))

function onAdd(): void {
  formError.value = null
  if (!selectedIngredient.value) {
    formError.value = 'Pilih atau ketik nama bahan terlebih dahulu.'
    return
  }
  if (!flag.value) {
    formError.value = 'Pilih flag bahan dari katalog.'
    return
  }
  if (evidenceRequired.value && (!reason.value.trim() || !source.value.trim())) {
    formError.value = 'Alasan dan sumber wajib diisi untuk flag ini.'
    return
  }

  emit('update:modelValue', [
    ...props.modelValue,
    {
      ingredient: selectedIngredient.value,
      flag: flag.value,
      reason: reason.value.trim(),
      source: source.value.trim(),
    },
  ])
  ingredient.value = ''
  customIngredient.value = ''
  flag.value = ''
  reason.value = ''
  source.value = ''
}

function onRemove(index: number): void {
  emit(
    'update:modelValue',
    props.modelValue.filter((_, i) => i !== index),
  )
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <p class="type-label text-ink-deep">
        Flag bahan
      </p>
      <p class="type-caption text-muted-foreground">
        Pilih bahan dan flag dari katalog string backend (CR-022). Alasan dan sumber wajib untuk flag merah/kuning.
      </p>
    </div>

    <div
      v-if="modelValue.length === 0"
      class="rounded-md border border-line-soft bg-bg-admin px-4 py-3 type-body text-muted-foreground"
    >
      Belum ada flag yang dipasang.
    </div>

    <ul
      v-else
      class="flex flex-col gap-2"
    >
      <li
        v-for="(item, index) in modelValue"
        :key="`${item.ingredient}-${item.flag}-${index}`"
        class="flex items-start justify-between gap-3 rounded-md border border-line-soft bg-bg-admin px-3 py-2"
      >
        <div class="flex min-w-0 flex-col gap-1.5">
          <div class="flex flex-wrap items-center gap-2">
            <span class="type-label text-ink-deep">{{ item.ingredient }}</span>
            <FlagChip :flag="item.flag" />
          </div>
          <p
            v-if="item.reason || item.source"
            class="type-caption text-muted-foreground"
          >
            {{ [item.reason, item.source].filter(Boolean).join(' · ') }}
          </p>
        </div>
        <IconButton
          :label="`Hapus flag ${item.flag}`"
          variant="ghost"
          class="size-11 shrink-0 text-danger hover:bg-danger-soft"
          @click="onRemove(index)"
        >
          <Trash2 class="size-4" />
        </IconButton>
      </li>
    </ul>

    <div class="flex flex-col gap-3 rounded-md border border-line-soft bg-surface p-3">
      <div class="grid gap-3 tablet:grid-cols-2">
        <div class="flex flex-col gap-1.5">
          <label
            for="flag-ingredient"
            class="type-label text-ink-deep"
          >Bahan</label>
          <select
            id="flag-ingredient"
            v-model="ingredient"
            class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
          >
            <option value="">
              Pilih bahan...
            </option>
            <option
              v-for="item in ingredientOptions"
              :key="item"
              :value="item"
            >
              {{ item }}
            </option>
            <option value="__custom__">
              Ketik bahan lain...
            </option>
          </select>
          <Input
            v-if="ingredient === '__custom__'"
            v-model="customIngredient"
            placeholder="Nama bahan"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label
            for="flag-option"
            class="type-label text-ink-deep"
          >Flag</label>
          <select
            id="flag-option"
            v-model="flag"
            class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
          >
            <option value="">
              Pilih flag...
            </option>
            <option
              v-for="option in FLAG_PICKER_OPTIONS"
              :key="option"
              :value="option"
            >
              {{ option }}
            </option>
          </select>
        </div>
      </div>

      <div
        v-if="flag"
        class="flex flex-wrap items-center gap-2"
      >
        <span class="type-caption text-muted-foreground">Pratinjau:</span>
        <FlagChip :flag="flag" />
        <span
          v-if="evidenceRequired"
          class="type-caption text-warning"
        >Alasan & sumber wajib</span>
      </div>

      <div class="grid gap-3 tablet:grid-cols-2">
        <div class="flex flex-col gap-1.5">
          <label
            for="flag-reason"
            class="type-label text-ink-deep"
          >
            Alasan {{ evidenceRequired ? '*' : '(opsional)' }}
          </label>
          <Textarea
            id="flag-reason"
            v-model="reason"
            :rows="2"
            placeholder="Mengapa flag ini dipasang"
          />
        </div>
        <div class="flex flex-col gap-1.5">
          <label
            for="flag-source"
            class="type-label text-ink-deep"
          >
            Sumber {{ evidenceRequired ? '*' : '(opsional)' }}
          </label>
          <Input
            id="flag-source"
            v-model="source"
            placeholder="Mis. ingredient_families.json"
          />
        </div>
      </div>

      <p
        v-if="formError"
        class="type-label text-danger"
        role="alert"
      >
        {{ formError }}
      </p>

      <div class="flex justify-end">
        <Button
          variant="secondary"
          @click="onAdd"
        >
          <Plus
            class="size-[18px]"
            aria-hidden="true"
          />
          Pasang flag
        </Button>
      </div>
    </div>
  </div>
</template>
