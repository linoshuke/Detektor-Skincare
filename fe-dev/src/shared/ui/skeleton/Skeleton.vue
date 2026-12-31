<script setup lang="ts">
import { useAttrs } from 'vue'
import { cn } from '@/shared/lib/utils'

defineOptions({ inheritAttrs: false })
const attrs = useAttrs()
</script>

<template>
  <div
    :class="cn('animate-pulse rounded-md bg-neutral-soft', attrs.class as string | undefined)"
    aria-hidden="true"
  />
</template>
