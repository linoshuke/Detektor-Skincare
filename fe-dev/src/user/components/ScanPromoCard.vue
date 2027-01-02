<script setup lang="ts">
import { Camera } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'

defineEmits<{ open: [] }>()
</script>

<template>
  <section
    class="flex items-center gap-3 rounded-lg border border-line-soft p-4"
    :style="{ backgroundImage: 'var(--grad-soft)' }"
    aria-labelledby="scan-promo-title"
  >
    <span
      class="flex size-11 shrink-0 items-center justify-center rounded-pill bg-surface/75 text-primary [&_svg]:size-5"
      aria-hidden="true"
    >
      <Camera />
    </span>

    <div class="min-w-0 flex-1">
      <h2
        id="scan-promo-title"
        class="type-title text-ink-deep"
      >
        Scan a product
      </h2>
      <p class="type-caption text-muted-foreground">
        Photo or barcode
      </p>
    </div>

    <Button
      type="button"
      class="shrink-0 px-6"
      @click="$emit('open')"
    >
      Open
    </Button>
  </section>
</template>
