<script setup lang="ts">
import { computed } from 'vue'
import { cn } from '@/shared/lib/utils'

const props = withDefaults(
  defineProps<{
    modelValue?: string
    id?: string
    placeholder?: string
    disabled?: boolean
    invalid?: boolean
    rows?: number
    name?: string
  }>(),
  { disabled: false, invalid: false, rows: 4 },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const classes = computed(() =>
  cn(
    // Multiline memakai radius md (bukan pill) agar bentuk tetap terbaca.
    'flex min-h-[96px] w-full rounded-md border border-line bg-surface px-4 py-3 text-base leading-6 text-ink transition-colors placeholder:text-subtle focus-visible:border-primary disabled:cursor-not-allowed disabled:opacity-50 tablet:text-sm',
    props.invalid && 'border-danger focus-visible:border-danger',
  ),
)

function onInput(event: Event): void {
  emit('update:modelValue', (event.target as HTMLTextAreaElement).value)
}
</script>

<template>
  <textarea
    :id="id"
    :name="name"
    :rows="rows"
    :value="modelValue"
    :placeholder="placeholder"
    :disabled="disabled"
    :aria-invalid="invalid ? 'true' : undefined"
    :class="classes"
    @input="onInput"
  />
</template>
