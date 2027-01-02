<script setup lang="ts">
import { Toaster } from 'vue-sonner'

withDefaults(
  defineProps<{
    position?:
      | 'top-left'
      | 'top-center'
      | 'top-right'
      | 'bottom-left'
      | 'bottom-center'
      | 'bottom-right'
  }>(),
  { position: 'top-center' },
)
</script>

<template>
  <Toaster
    :position="position"
    class="areal-toaster"
    :rich-colors="false"
  />
</template>

<!-- Token-driven theming for vue-sonner (portaled list inherits these vars). -->
<style>
.areal-toaster {
  font-family: var(--font-ui);
  --border-radius: var(--radius-md);
  --normal-bg: var(--surface);
  --normal-text: var(--ink);
  --normal-border: var(--line-soft);
  --success-bg: var(--success-soft);
  --success-text: var(--success);
  --success-border: transparent;
  --error-bg: var(--danger-soft);
  --error-text: var(--danger);
  --error-border: transparent;
  --warning-bg: var(--warning-soft);
  --warning-text: var(--warning);
  --warning-border: transparent;
  --info-bg: var(--tint);
  --info-text: var(--primary-strong);
  --info-border: transparent;
}
.areal-toaster [data-title] {
  font-family: var(--font-ui);
  font-weight: 600;
}
.areal-toaster [data-description] {
  font-family: var(--font-ui);
  color: var(--text-muted);
}
</style>
