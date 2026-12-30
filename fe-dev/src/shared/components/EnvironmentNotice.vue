<script setup lang="ts">
import { Info } from 'lucide-vue-next'
import { environmentNotice } from '@/shared/lib/env'
</script>

<template>
  <div
    v-if="environmentNotice"
    data-environment-notice
    role="status"
    class="flex items-center justify-center gap-2 border-b border-warning/20 bg-warning-soft px-4 py-2 text-center text-warning"
  >
    <Info
      :size="16"
      :stroke-width="2.25"
      aria-hidden="true"
      class="shrink-0"
    />
    <p class="type-label">
      {{ environmentNotice }}
    </p>
  </div>
</template>
