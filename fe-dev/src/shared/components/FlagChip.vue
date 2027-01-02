<script setup lang="ts">
import { computed } from 'vue'
import { cn } from '@/shared/lib/utils'
import { deriveFlagSeverity, flagLabel, type FlagSeverity } from '@/shared/types/flags'

const props = withDefaults(
  defineProps<{
    /** String flag/family persis dari backend (CR-022). */
    flag: string
    dot?: boolean
  }>(),
  { dot: true },
)

const severityClasses: Record<FlagSeverity, string> = {
  high: 'bg-danger-soft text-danger',
  caution: 'bg-warning-soft text-warning',
  neutral: 'bg-neutral-soft text-neutral',
}

const severity = computed(() => deriveFlagSeverity(props.flag))
const label = computed(() => flagLabel(props.flag))
</script>

<template>
  <span
    :class="
      cn(
        'inline-flex h-[26px] w-fit items-center gap-2 whitespace-nowrap rounded-pill px-3 type-badge',
        severityClasses[severity],
      )
    "
    :data-flag="flag"
    :data-severity="severity"
    :title="`${flag} · UI severity: ${severity}`"
  >
    <span
      v-if="dot"
      class="size-2 shrink-0 rounded-full bg-current"
      aria-hidden="true"
    />
    {{ label }}
  </span>
</template>
