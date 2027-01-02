<script setup lang="ts">
import { computed } from 'vue'
import { cn } from '@/shared/lib/utils'

const props = withDefaults(
  defineProps<{
    modelValue?: string | number
    id?: string
    type?: string
    placeholder?: string
    disabled?: boolean
    invalid?: boolean
    autocomplete?: string
    name?: string
  }>(),
  { type: 'text', disabled: false, invalid: false },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const classes = computed(() =>
  cn(
    // Teks 16px di mobile mencegah auto-zoom iOS (03 §3); 14px di tablet+.
    'flex h-11 w-full rounded-control border border-line bg-surface px-4 text-base text-ink transition-colors placeholder:text-subtle focus-visible:border-primary disabled:cursor-not-allowed disabled:opacity-50 tablet:text-sm',
    props.invalid && 'border-danger focus-visible:border-danger',
  ),
)

function onInput(event: Event): void {
  emit('update:modelValue', (event.target as HTMLInputElement).value)
}
</script>

<template>
  <input
    :id="id"
    :name="name"
    :type="type"
    :value="modelValue"
    :placeholder="placeholder"
    :disabled="disabled"
    :autocomplete="autocomplete"
    :aria-invalid="invalid ? 'true' : undefined"
    :class="classes"
    @input="onInput"
  >
</template>
