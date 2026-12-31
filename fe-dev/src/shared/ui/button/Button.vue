<script setup lang="ts">
import { computed } from 'vue'
import { LoaderCircle } from 'lucide-vue-next'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/shared/lib/utils'

const buttonVariants = cva(
  'inline-flex select-none items-center justify-center gap-2 whitespace-nowrap type-button transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-[18px] [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-foreground hover:bg-primary-strong',
        outline:
          'border-[1.5px] border-primary bg-transparent text-primary hover:bg-tint',
        secondary:
          'border border-line bg-surface text-ink-deep hover:bg-tint',
        ghost: 'bg-transparent text-ink-deep hover:bg-tint',
        danger: 'bg-danger text-danger-foreground hover:opacity-90',
        'outline-danger':
          'border-[1.5px] border-danger bg-transparent text-danger hover:bg-danger-soft',
      },
      size: {
        // Semua ukuran memenuhi target sentuh minimum 44px (03 §4).
        default: 'h-11 rounded-control px-5',
        lg: 'h-12 rounded-control px-7',
        icon: 'h-11 w-11 rounded-control px-0',
      },
      block: {
        true: 'w-full',
      },
    },
    defaultVariants: { variant: 'primary', size: 'default', block: false },
  },
)

type ButtonVariants = VariantProps<typeof buttonVariants>

const props = withDefaults(
  defineProps<{
    variant?: ButtonVariants['variant']
    size?: ButtonVariants['size']
    block?: boolean
    loading?: boolean
    type?: 'button' | 'submit' | 'reset'
    disabled?: boolean
  }>(),
  { variant: 'primary', size: 'default', block: false, loading: false, type: 'button', disabled: false },
)

const classes = computed(() =>
  cn(buttonVariants({ variant: props.variant, size: props.size, block: props.block })),
)
</script>

<template>
  <button
    :type="type"
    :class="classes"
    :disabled="disabled || loading"
    :aria-busy="loading ? 'true' : undefined"
  >
    <LoaderCircle
      v-if="loading"
      class="animate-spin"
      aria-hidden="true"
    />
    <slot />
  </button>
</template>
