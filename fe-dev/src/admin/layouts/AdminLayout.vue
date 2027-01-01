<script setup lang="ts">
/**
 * Shell area admin (Fase 5a–5g):
 * - menandai `data-area="admin"` pada root DAN `<body>` sehingga radius kontrol
 *   memakai md, termasuk konten teleport (Dialog/Sheet) (03 §6);
 * - memblokir layar ponsel secara reaktif TANPA me-mount halaman admin anak
 *   (jadi tidak ada request data admin saat diblokir);
 * - memasang idle timeout 30 menit (CR-017);
 * - layout responsif: tablet = rail 92 + overlay 260, desktop = sidebar 260 (03 §5.3);
 * - banner `DEMO` / `DEV AUTH` dari `EnvironmentNotice` (CR-027).
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import MobileBlockedScreen from '@/admin/components/MobileBlockedScreen.vue'
import AdminHeader from '@/admin/components/AdminHeader.vue'
import AdminSidebar from '@/admin/components/AdminSidebar.vue'
import EnvironmentNotice from '@/shared/components/EnvironmentNotice.vue'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import { ADMIN_IDLE_TIMEOUT_MS, useIdleTimeout } from '@/shared/composables/useIdleTimeout'
import { useAuthStore } from '@/shared/stores/auth'
import { ROUTE_NAMES } from '@/app/router/guards'

let previousBodyArea: string | undefined
onMounted(() => {
  previousBodyArea = document.body.dataset.area
  document.body.dataset.area = 'admin'
})
onUnmounted(() => {
  if (previousBodyArea === undefined) delete document.body.dataset.area
  else document.body.dataset.area = previousBodyArea
})

const { isAdminScreenAllowed, screenClass } = useScreenClass()
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const blocked = computed(() => !isAdminScreenAllowed.value)
const collapsed = ref(false)
const mobileOpen = ref(false)
const search = ref('')

const pageTitle = computed(() => (typeof route.meta.title === 'string' ? route.meta.title : 'Dashboard'))
const isTablet = computed(() => screenClass.value === 'tablet')

watch(screenClass, (value) => {
  // Tablet: rail tetap, drawer tertutup saat berganti mode; desktop: sidebar penuh default.
  if (value === 'tablet') {
    collapsed.value = true
    mobileOpen.value = false
  } else if (value === 'desktop') {
    collapsed.value = false
    mobileOpen.value = false
  }
}, { immediate: true })

watch(
  () => route.fullPath,
  () => {
    mobileOpen.value = false
  },
)

useIdleTimeout(ADMIN_IDLE_TIMEOUT_MS, async () => {
  await auth.logout()
  await router.replace({ name: ROUTE_NAMES.adminLogin, query: { reason: 'idle' } })
})

async function exitBlocked(): Promise<void> {
  await auth.logout()
  await router.replace({ name: ROUTE_NAMES.adminLogin })
}

async function onLogout(): Promise<void> {
  await auth.logout()
  await router.replace({ name: ROUTE_NAMES.adminLogin })
}

function onMenu(): void {
  if (screenClass.value === 'desktop') {
    collapsed.value = !collapsed.value
    return
  }
  mobileOpen.value = !mobileOpen.value
}

function onSidebarExpand(): void {
  if (screenClass.value === 'desktop') collapsed.value = false
  else mobileOpen.value = true
}

function onSidebarCollapse(): void {
  if (screenClass.value === 'desktop') collapsed.value = true
  else mobileOpen.value = false
}
</script>

<template>
  <div
    data-area="admin"
    class="min-h-dvh bg-bg-admin text-ink"
  >
    <EnvironmentNotice />

    <MobileBlockedScreen
      v-if="blocked"
      @exit="exitBlocked"
    />

    <div
      v-else
      class="min-h-dvh"
    >
      <AdminSidebar
        :collapsed="collapsed"
        :mobile-open="mobileOpen"
        :mode="isTablet ? 'tablet' : 'desktop'"
        @collapse="onSidebarCollapse"
        @expand="onSidebarExpand"
        @close-mobile="mobileOpen = false"
        @logout="onLogout"
      />

      <div
        class="flex min-h-dvh min-w-0 flex-col transition-[padding-left] duration-200 tablet:pl-[92px]"
        :class="collapsed ? 'desktop:pl-[92px]' : 'desktop:pl-[260px]'"
      >
        <AdminHeader
          :title="pageTitle"
          :search="search"
          @update:search="search = $event"
          @menu="onMenu"
        />

        <main class="min-w-0 flex-1 px-4 py-5 tablet:px-6 tablet:py-6 desktop:px-8">
          <RouterView :search="search" />
        </main>
      </div>
    </div>
  </div>
</template>
