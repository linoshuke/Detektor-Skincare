<script setup lang="ts">
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from '@/shared/ui/sheet'
import UserNavContent from './UserNavContent.vue'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

function onOpenChange(open: boolean): void {
  if (!open) emit('close')
}
</script>

<template>
  <Sheet
    :open="open"
    @update:open="onOpenChange"
  >
    <SheetContent
      side="left"
      :show-close="false"
      class="w-[280px] max-w-[88vw] gap-0 p-0"
    >
      <SheetTitle class="sr-only">
        User navigation
      </SheetTitle>
      <SheetDescription class="sr-only">
        Chats, library, favorites and settings.
      </SheetDescription>
      <UserNavContent @navigate="emit('close')" />
    </SheetContent>
  </Sheet>
</template>
