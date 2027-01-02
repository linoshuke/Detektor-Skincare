<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import UserHeader from '../components/UserHeader.vue'
import UserDrawer from '../components/UserDrawer.vue'
import UserRail from '../components/UserRail.vue'
import UserSidebar from '../components/UserSidebar.vue'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import { ROUTE_NAMES } from '@/app/router/guards'

const drawerOpen = ref(false)
const collapsed = ref(false)
const route = useRoute()
const { screenClass } = useScreenClass()

const isChatSurface = computed(
  () => route.name === ROUTE_NAMES.home || route.name === 'chat-session',
)

const contentStyle = computed<Record<string, string>>(() => ({
  '--user-sidebar-w': collapsed.value ? '92px' : '280px',
}))

function onHeaderMenu(): void {
  // Desktop: tombol yang sama menciutkan/melebarkan sidebar; tablet/mobile: buka drawer.
  if (screenClass.value === 'desktop') collapsed.value = !collapsed.value
  else drawerOpen.value = true
}
</script>

<template>
  <div class="min-h-dvh bg-bg text-ink">
    <UserSidebar
      :collapsed="collapsed"
      @collapse="collapsed = true"
      @expand="collapsed = false"
    />
    <UserRail @expand="drawerOpen = true" />
    <UserDrawer
      :open="drawerOpen"
      @close="drawerOpen = false"
    />

    <div
      class="flex min-h-0 flex-1 flex-col overflow-hidden tablet:pl-[92px] desktop:pl-[var(--user-sidebar-w)]"
      :style="contentStyle"
    >
      <UserHeader @menu="onHeaderMenu" />
      <main
        class="relative mx-auto flex w-full min-h-0 flex-1 flex-col"
        :class="
          isChatSurface
            ? 'max-w-[880px]'
            : 'max-w-[720px] overflow-y-auto px-4 py-6 tablet:px-6 desktop:max-w-[880px] desktop:px-8'
        "
      >
        <RouterView />
      </main>
    </div>
  </div>
</template>
