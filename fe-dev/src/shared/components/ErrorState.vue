<script setup lang="ts">
import { TriangleAlert } from 'lucide-vue-next'
import Button from '@/shared/ui/button/Button.vue'

withDefaults(
  defineProps<{
    title?: string
    message?: string
    /** X-Request-ID / error.request_id untuk dilaporkan (02 §5). */
    requestId?: string | null
    retryLabel?: string
    retrying?: boolean
    showRetry?: boolean
  }>(),
  {
    title: 'Something went wrong',
    retryLabel: 'Try again',
    retrying: false,
    showRetry: true,
    requestId: null,
  },
)

const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <section
    role="alert"
    class="flex flex-col items-center gap-3 rounded-lg border border-line-soft bg-surface px-6 py-10 text-center"
  >
    <span
      class="flex size-12 items-center justify-center rounded-pill bg-danger-soft text-danger [&_svg]:size-6"
      aria-hidden="true"
    >
      <TriangleAlert />
    </span>
    <h3 class="type-h3 text-ink-deep">
      {{ title }}
    </h3>
    <p
      v-if="message"
      class="max-w-sm type-body text-muted-foreground"
    >
      {{ message }}
    </p>
    <p
      v-if="requestId"
      class="type-caption nums-tabular text-subtle"
    >
      Request ID: <span class="select-all">{{ requestId }}</span>
    </p>
    <Button
      v-if="showRetry"
      variant="outline-danger"
      class="mt-1"
      :loading="retrying"
      @click="emit('retry')"
    >
      {{ retryLabel }}
    </Button>
  </section>
</template>
