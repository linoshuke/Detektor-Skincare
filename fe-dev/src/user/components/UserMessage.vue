<script setup lang="ts">
import { computed } from 'vue'
import { Package, ScanLine } from 'lucide-vue-next'
import MessageActions from './MessageActions.vue'
import { productOf } from '../lib/analysis'
import type { ChatTurn } from '../services/chats'

const props = defineProps<{
  turn: ChatTurn
  showActions?: boolean
  actionsDisabled?: boolean
}>()

const emit = defineEmits<{ edit: [content: string] }>()

const product = computed(() => productOf(props.turn.report ?? null))
const variant = computed<'scan' | 'product' | 'text'>(() => {
  if (props.turn.source === 'scanned') return 'scan'
  if (product.value) return 'product'
  return 'text'
})
</script>

<template>
  <div class="flex flex-col items-end gap-1">
    <div
      class="max-w-[90%] rounded-lg bg-tint px-4 py-3 tablet:max-w-[640px]"
      :data-message-variant="variant"
    >
      <div
        v-if="variant === 'scan'"
        class="mb-1.5 flex items-center gap-2 type-label text-primary"
      >
        <ScanLine
          class="size-4"
          aria-hidden="true"
        />
        Scanned label
      </div>

      <div
        v-if="variant === 'product' && product"
        class="mb-2 flex items-center gap-2 rounded-md bg-surface/75 px-3 py-2"
      >
        <span
          class="flex size-9 shrink-0 items-center justify-center rounded-pill bg-tint text-primary"
          aria-hidden="true"
        >
          <Package class="size-4" />
        </span>
        <span class="min-w-0">
          <span class="block truncate type-label text-ink-deep">
            {{ product.name ?? product.product_name ?? 'Scanned product' }}
          </span>
          <span class="block truncate type-caption text-muted-foreground">
            {{ [product.brand, product.barcode].filter(Boolean).join(' · ') || 'Product reference' }}
          </span>
        </span>
      </div>

      <p
        v-if="variant !== 'scan' || turn.query"
        class="whitespace-pre-wrap type-reading text-ink"
      >
        {{ turn.query }}
      </p>
    </div>

    <MessageActions
      v-if="showActions"
      role="user"
      :content="turn.query"
      :disabled="actionsDisabled"
      @edit="emit('edit', $event)"
    />
  </div>
</template>
