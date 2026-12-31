<script setup lang="ts">
import { computed } from 'vue'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/shared/lib/utils'

const iconButtonVariants = cva(
  'inline-flex h-11 w-11 shrink-0 select-none items-center justify-center rounded-control transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-5 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        ghost: 'bg-transparent text-ink-deep hover:bg-tint',
        outline: 'border border-line bg-surface text-ink-deep hover:bg-tint',
        primary: 'bg-primary text-primary-foreground hover:bg-primary-strong',
        tint: 'bg-tint text-primary hover:bg-tint-strong',
      },
    },
    defaultVariants: { variant: 'ghost' },
  },
)

type IconButtonVariants = VariantProps<typeof iconButtonVariants>

const props = withDefaults(
  defineProps<{
    /** Wajib untuk aksesibilitas: nama aksi yang dibacakan screen reader. */
    label: string
    variant?: IconButtonVariants['variant']
    type?: 'button' | 'submit' | 'reset'
    disabled?: boolean
  }>(),
  { variant: 'ghost', type: 'button', disabled: false },
)

const classes = computed(() => cn(iconButtonVariants({ variant: props.variant })))
</script>

<template>
  <button
    :type="type"
    :class="classes"
    :aria-label="label"
    :title="label"
    :disabled="disabled"
  >
    <slot />
  </button>
</template>
