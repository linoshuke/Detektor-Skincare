<script setup lang="ts">
import { Check, Copy, Pencil, RefreshCw } from 'lucide-vue-next'
import { ref } from 'vue'
import { toast } from '@/shared/components/toast'

const props = defineProps<{
  role: 'user' | 'assistant'
  content: string
  disabled?: boolean
}>()

const emit = defineEmits<{
  edit: [content: string]
  regenerate: []
}>()

const copied = ref(false)
let resetTimer: ReturnType<typeof setTimeout> | null = null

async function copyContent(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.content)
    copied.value = true
    toast.success('Copied to clipboard')
    if (resetTimer) clearTimeout(resetTimer)
    resetTimer = setTimeout(() => {
      copied.value = false
    }, 1600)
  } catch {
    toast.error('Copy failed', { description: 'Your browser blocked clipboard access.' })
  }
}
</script>

<template>
  <div
    class="flex items-center gap-1"
    :aria-label="`${role} message actions`"
  >
    <button
      type="button"
      class="inline-flex size-11 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      :aria-label="copied ? 'Copied' : 'Copy message'"
      :disabled="disabled"
      @click="copyContent"
    >
      <Check
        v-if="copied"
        class="size-4 text-success"
        aria-hidden="true"
      />
      <Copy
        v-else
        class="size-4"
        aria-hidden="true"
      />
    </button>

    <button
      v-if="role === 'user'"
      type="button"
      class="inline-flex size-11 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      aria-label="Edit message"
      :disabled="disabled"
      @click="emit('edit', content)"
    >
      <Pencil
        class="size-4"
        aria-hidden="true"
      />
    </button>

    <button
      v-if="role === 'assistant'"
      type="button"
      class="inline-flex size-11 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      aria-label="Ask again"
      :disabled="disabled"
      @click="emit('regenerate')"
    >
      <RefreshCw
        class="size-4"
        aria-hidden="true"
      />
    </button>
  </div>
</template>
