<script setup lang="ts">
import { computed } from 'vue'
import { cva, type VariantProps } from 'class-variance-authority'
import {
  DialogClose,
  DialogOverlay,
  DialogPortal,
  DialogContent as RekaDialogContent,
} from 'reka-ui'
import { X } from 'lucide-vue-next'
import { cn } from '@/shared/lib/utils'

const sheetVariants = cva(
  'fixed z-50 flex flex-col gap-4 bg-surface p-6 transition ease-out data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:duration-200 data-[state=open]:duration-300',
  {
    variants: {
      side: {
        bottom:
          'inset-x-0 bottom-0 mx-auto max-h-[90dvh] w-full max-w-[640px] overflow-y-auto rounded-t-lg border-t border-line-soft data-[state=closed]:slide-out-to-bottom data-[state=open]:slide-in-from-bottom',
        right:
          'inset-y-0 right-0 h-full w-[min(520px,100%)] overflow-y-auto rounded-l-lg border-l border-line-soft data-[state=closed]:slide-out-to-right data-[state=open]:slide-in-from-right',
        left: 'inset-y-0 left-0 h-full w-[min(360px,88%)] overflow-y-auto rounded-r-lg border-r border-line-soft data-[state=closed]:slide-out-to-left data-[state=open]:slide-in-from-left',
        top: 'inset-x-0 top-0 max-h-[90dvh] overflow-y-auto rounded-b-lg border-b border-line-soft data-[state=closed]:slide-out-to-top data-[state=open]:slide-in-from-top',
      },
    },
    defaultVariants: { side: 'bottom' },
  },
)

type SheetVariants = VariantProps<typeof sheetVariants>

const props = withDefaults(
  defineProps<{ side?: SheetVariants['side']; showClose?: boolean; class?: string }>(),
  { side: 'bottom', showClose: true, class: undefined },
)

const classes = computed(() => cn(sheetVariants({ side: props.side }), props.class))
</script>

<template>
  <DialogPortal>
    <DialogOverlay
      class="fixed inset-0 z-50 bg-[var(--overlay)] data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0"
    />
    <RekaDialogContent :class="classes">
      <div
        v-if="side === 'bottom'"
        class="mx-auto -mt-1 h-1 w-10 shrink-0 rounded-pill bg-line"
        aria-hidden="true"
      />
      <slot />
      <DialogClose
        v-if="showClose"
        class="absolute right-4 top-4 inline-flex size-9 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-ink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary [&_svg]:size-5"
        aria-label="Close panel"
      >
        <X aria-hidden="true" />
      </DialogClose>
    </RekaDialogContent>
  </DialogPortal>
</template>
