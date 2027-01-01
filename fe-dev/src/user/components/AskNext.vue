<script setup lang="ts">
defineProps<{
  suggestions: string[]
  disabled?: boolean
}>()

const emit = defineEmits<{ ask: [question: string] }>()
</script>

<template>
  <section
    v-if="suggestions.length"
    class="flex flex-col gap-2"
    aria-label="Suggested follow-up questions"
  >
    <h3 class="type-title text-ink-deep">
      Ask next
    </h3>
    <div class="flex flex-wrap gap-2">
      <button
        v-for="suggestion in suggestions.slice(0, 3)"
        :key="suggestion"
        type="button"
        class="min-h-11 rounded-pill border border-line bg-surface px-4 py-2 text-left type-label text-primary transition-colors hover:border-primary hover:bg-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50"
        :disabled="disabled"
        @click="emit('ask', suggestion)"
      >
        {{ suggestion }}
      </button>
    </div>
  </section>
</template>
