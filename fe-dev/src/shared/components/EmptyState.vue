<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(
  defineProps<{
    icon?: Component
    title: string
    description?: string
  }>(),
  {},
)
</script>

<template>
  <section class="flex flex-col items-center gap-3 px-6 py-10 text-center">
    <span
      class="flex size-12 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-6"
      aria-hidden="true"
    >
      <component
        :is="icon"
        v-if="icon"
      />
      <slot
        v-else
        name="icon"
      />
    </span>
    <h3 class="type-h3 text-ink-deep">
      {{ title }}
    </h3>
    <p
      v-if="description"
      class="max-w-sm type-body text-muted-foreground"
    >
      {{ description }}
    </p>
    <div
      v-if="$slots.action"
      class="mt-2"
    >
      <slot name="action" />
    </div>
  </section>
</template>
