<script setup lang="ts">
import { CheckboxIndicator, CheckboxRoot } from 'reka-ui'
import { Check } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    modelValue?: boolean
    disabled?: boolean
    invalid?: boolean
    id?: string
  }>(),
  { modelValue: false, disabled: false, invalid: false },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
}>()

function onCheckedChange(value: unknown): void {
  // reka-ui v2.13 CheckboxRoot memancarkan `update:modelValue` (bukan `update:checked`).
  // Checkbox biner: state indeterminate tidak dipakai di Fase 3.
  emit('update:modelValue', value === true)
}
</script>

<template>
  <CheckboxRoot
    :id="id"
    :model-value="modelValue"
    :disabled="disabled"
    :aria-invalid="invalid ? 'true' : undefined"
    class="peer flex size-5 shrink-0 items-center justify-center rounded-[5px] border-[1.5px] border-line bg-surface transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-danger data-[state=checked]:border-primary data-[state=checked]:bg-primary data-[state=indeterminate]:border-primary data-[state=indeterminate]:bg-primary"
    @update:model-value="onCheckedChange"
  >
    <CheckboxIndicator class="flex items-center justify-center text-primary-foreground">
      <Check
        class="size-3.5"
        :stroke-width="3.5"
        aria-hidden="true"
      />
    </CheckboxIndicator>
  </CheckboxRoot>
</template>
