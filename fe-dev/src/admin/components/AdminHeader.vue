<script setup lang="ts">
import { computed } from 'vue'
import { Bell, Menu, Search } from 'lucide-vue-next'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import { useAuthStore } from '@/shared/stores/auth'

const props = defineProps<{
  title: string
  search?: string
}>()

const emit = defineEmits<{
  'update:search': [value: string]
  menu: []
}>()

const auth = useAuthStore()

const initials = computed(() => {
  const email = auth.userEmail ?? auth.userUid ?? 'AD'
  const part = email.split('@')[0] ?? email
  return part.slice(0, 2).toUpperCase()
})

function onSearchInput(event: Event): void {
  emit('update:search', (event.target as HTMLInputElement).value)
}
</script>

<template>
  <header class="sticky top-0 z-20 border-b border-line-soft bg-surface/95 backdrop-blur">
    <div class="flex min-h-16 items-center gap-3 px-4 tablet:px-6">
      <IconButton
        class="tablet:hidden"
        label="Buka navigasi"
        variant="ghost"
        @click="emit('menu')"
      >
        <Menu />
      </IconButton>

      <div class="min-w-0 flex-1">
        <p class="type-caption font-semibold tracking-wide text-subtle uppercase">
          Admin Console
        </p>
        <h1 class="truncate type-h3 text-ink-deep">
          {{ props.title }}
        </h1>
      </div>

      <div class="hidden min-w-0 max-w-md flex-1 tablet:block desktop:max-w-lg">
        <label class="relative block">
          <span class="sr-only">Cari data</span>
          <Search
            class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle"
            aria-hidden="true"
          />
          <input
            :value="props.search ?? ''"
            type="search"
            placeholder="Cari data..."
            class="h-11 w-full rounded-control border border-line bg-bg-admin pr-4 pl-10 text-base text-ink placeholder:text-subtle transition-colors focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
            @input="onSearchInput"
          >
        </label>
      </div>

      <IconButton
        label="Notifikasi"
        variant="ghost"
        class="hidden tablet:inline-flex"
      >
        <Bell />
      </IconButton>

      <div
        class="flex size-10 shrink-0 items-center justify-center rounded-pill bg-tint type-label text-primary"
        :title="auth.userEmail ?? auth.userUid ?? 'Admin'"
        aria-label="Akun admin"
      >
        <span aria-hidden="true">{{ initials }}</span>
      </div>
    </div>

    <!-- Search mobile row (03 5.3: search di baris kedua pada tablet sempit/mobile) -->
    <div class="border-t border-line-soft px-4 py-3 tablet:hidden">
      <label class="relative block">
        <span class="sr-only">Cari data</span>
        <Search
          class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle"
          aria-hidden="true"
        />
        <input
          :value="props.search ?? ''"
          type="search"
          placeholder="Cari data..."
          class="h-11 w-full rounded-control border border-line bg-bg-admin pr-4 pl-10 text-base text-ink placeholder:text-subtle transition-colors focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          @input="onSearchInput"
        >
      </label>
    </div>
  </header>
</template>
