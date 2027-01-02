<script setup lang="ts">
import type { Component } from 'vue'

const props = defineProps<{
  icon: Component
  label: string
  prompt?: string
}>()

const emit = defineEmits<{ select: [prompt: string] }>()

function onSelect(): void {
  emit('select', props.prompt ?? props.label)
}
</script>

<template>
  <button
    type="button"
    class="flex min-h-[44px] w-full items-center gap-3 rounded-lg border border-line-soft bg-surface p-4 text-left transition-colors duration-150 hover:border-line hover:bg-tint/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
    @click="onSelect"
  >
    <span
      class="flex size-11 shrink-0 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-5"
      aria-hidden="true"
    >
      <component :is="icon" />
    </span>
    <span class="min-w-0 type-body font-semibold leading-5 text-ink-deep">
      {{ label }}
    </span>
  </button>
</template>
