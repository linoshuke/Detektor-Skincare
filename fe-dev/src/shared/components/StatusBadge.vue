<script setup lang="ts">
import { computed } from 'vue'
import { cn } from '@/shared/lib/utils'
import {
  resolveStatusMeta,
  type ProductStatusKind,
  type StatusTone,
} from '@/shared/types/status'

const props = withDefaults(
  defineProps<{
    kind: ProductStatusKind
    /** Nilai enum backend, mis. `verified`, `label_only`, `cert_expired`. */
    status: string
    locale?: 'en' | 'id'
    /** Tampilkan label presisi enum, bukan label ringkas produk. */
    detailed?: boolean
    dot?: boolean
  }>(),
  { locale: 'en', detailed: false, dot: true },
)

const toneClasses: Record<StatusTone, string> = {
  success: 'bg-success-soft text-success',
  warning: 'bg-warning-soft text-warning',
  danger: 'bg-danger-soft text-danger',
  neutral: 'bg-neutral-soft text-neutral',
}

const meta = computed(() => resolveStatusMeta(props.kind, props.status))

const label = computed(() => {
  if (!meta.value) return props.status
  const copy = props.detailed ? meta.value.detailed : meta.value.badge
  return copy[props.locale]
})

const tone = computed<StatusTone>(() => meta.value?.tone ?? 'neutral')
const tooltip = computed(() =>
  meta.value ? `${meta.value.detailed.en} · raw=${props.status}` : `Unknown status: ${props.status}`,
)
</script>

<template>
  <span
    :class="
      cn(
        'inline-flex w-fit items-center gap-1.5 whitespace-nowrap rounded-pill px-2.5 py-1 type-badge',
        toneClasses[tone],
      )
    "
    :data-kind="kind"
    :data-status="status"
    :title="tooltip"
  >
    <span
      v-if="dot"
      class="size-1.5 rounded-full bg-current"
      aria-hidden="true"
    />
    {{ label }}
  </span>
</template>
