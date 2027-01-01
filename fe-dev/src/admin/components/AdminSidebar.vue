<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, RouterLink } from 'vue-router'
import {
  ClipboardList,
  FileSpreadsheet,
  Inbox,
  LayoutDashboard,
  LogOut,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-vue-next'
import BrandLogo from '@/shared/components/BrandLogo.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import { ROUTE_NAMES } from '@/app/router/guards'
import { isAdminCatalogMockEnabled, useAdminCatalogMock } from '../services/adminCatalogMock'

const props = defineProps<{
  collapsed: boolean
  mobileOpen: boolean
  /** tablet = rail 92 tetap + overlay 260; desktop = sidebar tetap bisa diciutkan */
  mode: 'tablet' | 'desktop'
}>()

const emit = defineEmits<{
  collapse: []
  expand: []
  closeMobile: []
  logout: []
}>()

const route = useRoute()
const catalog = useAdminCatalogMock()
const mockEnabled = isAdminCatalogMockEnabled()

const newRequestCount = computed(() =>
  mockEnabled
    ? catalog.value.requests.filter((item) => item.status === 'Baru').length
    : 0,
)

const navItems = computed(() => [
  {
    name: ROUTE_NAMES.adminDashboard,
    to: { name: ROUTE_NAMES.adminDashboard },
    label: 'Dashboard',
    icon: LayoutDashboard,
    badge: 0,
  },
  {
    name: 'admin-products',
    to: { name: 'admin-products' },
    label: 'Data Produk',
    icon: Package,
    badge: 0,
  },
  {
    name: 'admin-csv-import',
    to: { name: 'admin-csv-import' },
    label: 'Impor CSV',
    icon: FileSpreadsheet,
    badge: 0,
  },
  {
    name: 'admin-reports',
    to: { name: 'admin-reports' },
    label: 'Laporan Sistem',
    icon: ClipboardList,
    badge: 0,
  },
  {
    name: 'admin-requests',
    to: { name: 'admin-requests' },
    label: 'Permintaan Produk',
    icon: Inbox,
    badge: newRequestCount.value,
  },
])

function isActive(name: string): boolean {
  return route.name === name
}

const showRail = computed(() => props.mode === 'tablet')
const showDesktopSidebar = computed(() => props.mode === 'desktop')
</script>

<template>
  <!-- Backdrop overlay (tablet: saat drawer dibuka) -->
  <button
    v-if="mobileOpen && showRail"
    type="button"
    class="fixed inset-0 z-40 bg-ink/35 desktop:hidden"
    aria-label="Tutup navigasi"
    @click="emit('closeMobile')"
  />

  <!-- Tablet rail tetap 92px -->
  <aside
    v-if="showRail"
    class="fixed inset-y-0 left-0 z-30 hidden w-[92px] flex-col border-r border-line-soft bg-surface tablet:flex desktop:hidden"
    aria-label="Navigasi admin ringkas"
  >
    <div class="flex h-16 shrink-0 items-center justify-center border-b border-line-soft px-2">
      <IconButton
        label="Buka navigasi"
        variant="ghost"
        @click="emit('expand')"
      >
        <PanelLeftOpen />
      </IconButton>
    </div>
    <nav class="flex min-h-0 flex-1 flex-col items-center gap-2 px-3 py-4">
      <RouterLink
        v-for="item in navItems"
        :key="item.name + '-rail'"
        :to="item.to"
        class="relative flex size-11 items-center justify-center rounded-md transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        :class="isActive(item.name) ? 'bg-tint text-primary' : 'text-muted-foreground hover:bg-bg-admin hover:text-ink-deep'"
        :aria-current="isActive(item.name) ? 'page' : undefined"
        :title="item.label"
        :aria-label="item.badge > 0 ? `${item.label} (${item.badge} Baru)` : item.label"
      >
        <component
          :is="item.icon"
          class="size-5"
          :stroke-width="1.8"
          aria-hidden="true"
        />
        <span
          v-if="item.badge > 0"
          class="absolute top-1 right-1 size-2 rounded-full bg-warning"
          aria-hidden="true"
        />
      </RouterLink>
      <div class="mt-auto border-t border-line-soft pt-3">
        <button
          type="button"
          class="flex size-11 items-center justify-center rounded-md text-muted-foreground transition-colors duration-150 hover:bg-danger-soft hover:text-danger focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          title="Keluar"
          aria-label="Keluar"
          @click="emit('logout')"
        >
          <LogOut
            class="size-5"
            :stroke-width="1.8"
            aria-hidden="true"
          />
        </button>
      </div>
    </nav>
  </aside>

  <!-- Tablet overlay drawer 260px -->
  <aside
    v-if="mobileOpen && showRail"
    class="fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col border-r border-line-soft bg-surface desktop:hidden"
    aria-label="Navigasi admin"
  >
    <div class="flex h-16 shrink-0 items-center justify-between gap-2 border-b border-line-soft px-4">
      <BrandLogo size="sm" />
      <IconButton
        label="Tutup navigasi"
        variant="ghost"
        @click="emit('closeMobile')"
      >
        <PanelLeftClose />
      </IconButton>
    </div>
    <nav class="flex min-h-0 flex-1 flex-col gap-1 px-3 py-4">
      <p class="px-3 pb-2 type-caption font-semibold tracking-wide text-subtle uppercase">
        Menu
      </p>
      <RouterLink
        v-for="item in navItems"
        :key="item.name + '-drawer'"
        :to="item.to"
        class="flex min-h-11 items-center gap-3 rounded-md px-3 py-2 type-label transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        :class="isActive(item.name) ? 'bg-tint text-primary' : 'text-muted-foreground hover:bg-bg-admin hover:text-ink-deep'"
        :aria-current="isActive(item.name) ? 'page' : undefined"
        @click="emit('closeMobile')"
      >
        <component
          :is="item.icon"
          class="size-5 shrink-0"
          :stroke-width="1.8"
          aria-hidden="true"
        />
        <span class="min-w-0 flex-1">{{ item.label }}</span>
        <span
          v-if="item.badge > 0"
          class="rounded-pill bg-warning-soft px-2 py-0.5 type-badge text-warning"
          :aria-label="`${item.badge} permintaan Baru`"
        >
          {{ item.badge }}
        </span>
      </RouterLink>
      <div class="mt-auto border-t border-line-soft pt-3">
        <button
          type="button"
          class="flex min-h-11 w-full items-center gap-3 rounded-md px-3 py-2 type-label text-muted-foreground transition-colors duration-150 hover:bg-danger-soft hover:text-danger focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          @click="emit('logout'); emit('closeMobile')"
        >
          <LogOut
            class="size-5 shrink-0"
            :stroke-width="1.8"
            aria-hidden="true"
          />
          <span>Keluar</span>
        </button>
      </div>
    </nav>
  </aside>

  <!-- Desktop sidebar 260 / 92 -->
  <aside
    v-if="showDesktopSidebar"
    class="fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line-soft bg-surface transition-[width] duration-200 desktop:flex"
    :style="{ width: collapsed ? '92px' : '260px' }"
    :aria-label="collapsed ? 'Sidebar admin ringkas' : 'Sidebar admin'"
  >
    <div
      class="flex h-16 shrink-0 items-center gap-2 border-b border-line-soft px-4"
      :class="collapsed ? 'justify-center' : 'justify-between'"
    >
      <BrandLogo
        v-if="!collapsed"
        size="sm"
      />
      <span
        v-else
        class="type-badge text-primary"
        aria-label="AReal"
      >AR</span>

      <IconButton
        v-if="!collapsed"
        label="Ciutkan sidebar"
        variant="ghost"
        @click="emit('collapse')"
      >
        <PanelLeftClose />
      </IconButton>
      <IconButton
        v-else
        label="Perluas sidebar"
        variant="ghost"
        @click="emit('expand')"
      >
        <PanelLeftOpen />
      </IconButton>
    </div>

    <nav class="flex min-h-0 flex-1 flex-col gap-1 px-3 py-4">
      <p
        v-if="!collapsed"
        class="px-3 pb-2 type-caption font-semibold tracking-wide text-subtle uppercase"
      >
        Menu
      </p>
      <RouterLink
        v-for="item in navItems"
        :key="item.name + '-desk'"
        :to="item.to"
        class="group relative flex min-h-11 items-center gap-3 rounded-md px-3 py-2 type-label transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        :class="isActive(item.name) ? 'bg-tint text-primary' : 'text-muted-foreground hover:bg-bg-admin hover:text-ink-deep'"
        :aria-current="isActive(item.name) ? 'page' : undefined"
        :title="collapsed ? item.label : undefined"
        :aria-label="collapsed && item.badge > 0 ? `${item.label} (${item.badge} Baru)` : collapsed ? item.label : undefined"
      >
        <component
          :is="item.icon"
          class="size-5 shrink-0"
          :stroke-width="1.8"
          aria-hidden="true"
        />
        <span
          v-if="!collapsed"
          class="min-w-0 flex-1"
        >{{ item.label }}</span>
        <span
          v-if="!collapsed && item.badge > 0"
          class="rounded-pill bg-warning-soft px-2 py-0.5 type-badge text-warning"
          :aria-label="`${item.badge} permintaan Baru`"
        >
          {{ item.badge }}
        </span>
        <span
          v-else-if="collapsed && item.badge > 0"
          class="absolute top-1 right-1 size-2 rounded-full bg-warning"
          aria-hidden="true"
        />
      </RouterLink>

      <div class="mt-auto border-t border-line-soft pt-3">
        <button
          type="button"
          class="flex min-h-11 w-full items-center gap-3 rounded-md px-3 py-2 type-label text-muted-foreground transition-colors duration-150 hover:bg-danger-soft hover:text-danger focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          :class="collapsed ? 'justify-center px-0' : ''"
          :title="collapsed ? 'Keluar' : undefined"
          :aria-label="collapsed ? 'Keluar' : undefined"
          @click="emit('logout')"
        >
          <LogOut
            class="size-5 shrink-0"
            :stroke-width="1.8"
            aria-hidden="true"
          />
          <span v-if="!collapsed">Keluar</span>
        </button>
      </div>
    </nav>
  </aside>
</template>
