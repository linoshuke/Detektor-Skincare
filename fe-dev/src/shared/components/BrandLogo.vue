<script setup lang="ts">
import { computed } from 'vue'
import logoUrl from '@/assets/Logo.svg'

const props = withDefaults(
  defineProps<{
    size?: 'sm' | 'md' | 'lg' | 'xl'
    alt?: string
  }>(),
  { size: 'md', alt: 'AReal: Skincare Detector' },
)

const heightClass = computed(
  () =>
    ({
      sm: 'h-7',
      md: 'h-9',
      lg: 'h-11',
      xl: 'h-14',
    })[props.size],
)
</script>

<template>
  <img
    :src="logoUrl"
    :alt="alt"
    :class="['w-auto select-none', heightClass]"
    draggable="false"
  >
</template>
