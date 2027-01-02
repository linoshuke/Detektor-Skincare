<script setup lang="ts">
import { PanelLeftClose } from 'lucide-vue-next'
import BrandLogo from '@/shared/components/BrandLogo.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import UserNavContent from './UserNavContent.vue'
import UserRail from './UserRail.vue'

defineProps<{ collapsed: boolean }>()
const emit = defineEmits<{ collapse: []; expand: [] }>()
</script>

<template>
  <aside
    class="fixed inset-y-0 left-0 z-40 hidden flex-col border-r border-line-soft bg-surface transition-[width] duration-200 desktop:flex"
    :style="{ width: collapsed ? '92px' : '280px' }"
    aria-label="User sidebar"
  >
    <div
      v-if="!collapsed"
      class="flex h-16 shrink-0 items-center justify-between gap-2 px-5"
    >
      <BrandLogo size="sm" />
      <IconButton
        label="Collapse sidebar"
        variant="ghost"
        @click="emit('collapse')"
      >
        <PanelLeftClose />
      </IconButton>
    </div>

    <div
      v-if="collapsed"
      class="min-h-0 flex-1"
    >
      <UserRail
        embedded
        @expand="emit('expand')"
      />
    </div>
    <UserNavContent
      v-else
      class="min-h-0 flex-1"
    />
  </aside>
</template>
