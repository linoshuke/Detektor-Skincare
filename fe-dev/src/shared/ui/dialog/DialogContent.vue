<script setup lang="ts">
import {
  DialogClose,
  DialogOverlay,
  DialogPortal,
  DialogContent as RekaDialogContent,
} from 'reka-ui'
import { X } from 'lucide-vue-next'
import { cn } from '@/shared/lib/utils'

withDefaults(defineProps<{ showClose?: boolean; class?: string }>(), {
  showClose: true,
  class: undefined,
})
</script>

<template>
  <DialogPortal>
    <DialogOverlay
      class="fixed inset-0 z-50 bg-[var(--overlay)] data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0"
    />
    <RekaDialogContent
      :class="
        cn(
          'fixed left-1/2 top-1/2 z-50 grid max-h-[90dvh] w-[min(520px,calc(100%-2rem))] -translate-x-1/2 -translate-y-1/2 gap-4 overflow-y-auto rounded-lg border border-line-soft bg-surface p-6 duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95',
          $props.class,
        )
      "
    >
      <slot />
      <DialogClose
        v-if="showClose"
        class="absolute right-4 top-4 inline-flex size-9 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-ink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary [&_svg]:size-5"
        aria-label="Close dialog"
      >
        <X aria-hidden="true" />
      </DialogClose>
    </RekaDialogContent>
  </DialogPortal>
</template>
