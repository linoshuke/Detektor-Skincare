<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { cn } from '@/shared/lib/utils'

const props = withDefaults(
  defineProps<{
    src?: string
    alt?: string
    name?: string
    size?: 'sm' | 'md' | 'lg'
  }>(),
  { size: 'md' },
)

const failed = ref(false)
watch(
  () => props.src,
  () => {
    failed.value = false
  },
)

const initials = computed(() => {
  const source = (props.name || props.alt || '').trim()
  if (!source) return '?'
  const parts = source.split(/\s+/).filter(Boolean)
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
})

const sizeClass = computed(
  () =>
    ({
      sm: 'size-8 text-caption',
      md: 'size-10 text-label',
      lg: 'size-12 text-body',
    })[props.size],
)
</script>

<template>
  <span
    :class="
      cn(
        'relative inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-pill bg-tint font-semibold text-primary-strong',
        sizeClass,
      )
    "
    aria-hidden="true"
  >
    <img
      v-if="src && !failed"
      :src="src"
      :alt="alt || name || ''"
      class="size-full object-cover"
      @error="failed = true"
    >
    <span v-else>{{ initials }}</span>
  </span>
</template>
