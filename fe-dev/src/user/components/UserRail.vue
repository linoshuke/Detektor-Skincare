<script setup lang="ts">
import { useRoute } from 'vue-router'
import { PanelLeftOpen, Settings } from 'lucide-vue-next'
import { toast } from '@/shared/components/toast'
import { isNavActive, settingsNavItem, userNavItems } from '../composables/useUserNavigation'

withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })
const emit = defineEmits<{ expand: [] }>()
const route = useRoute()

function onTheme(): void {
  toast.info('Light mode', { description: 'Light is the only theme available in v1.' })
}
</script>

<template>
  <nav
    :class="[
      embedded
        ? 'flex h-full w-full flex-col items-center gap-2 px-2 py-4'
        : 'fixed inset-y-0 left-0 z-40 hidden w-[92px] flex-col items-center gap-2 border-r border-line-soft bg-surface px-2 py-4 tablet:flex desktop:hidden',
    ]"
    aria-label="User navigation rail"
  >
    <button
      type="button"
      class="mb-1 inline-flex size-11 items-center justify-center rounded-pill text-primary transition-colors hover:bg-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      aria-label="Expand navigation"
      @click="emit('expand')"
    >
      <PanelLeftOpen
        class="size-5"
        aria-hidden="true"
      />
    </button>

    <template
      v-for="item in userNavItems"
      :key="item.key"
    >
      <RouterLink
        v-if="item.to"
        :to="item.to"
        :aria-label="item.label"
        :title="item.label"
        class="inline-flex size-11 items-center justify-center rounded-pill transition-colors"
        :class="
          isNavActive(item.to, route.path)
            ? 'bg-tint text-primary'
            : 'text-muted-foreground hover:bg-tint hover:text-ink'
        "
      >
        <component
          :is="item.icon"
          class="size-5"
          aria-hidden="true"
        />
      </RouterLink>
      <button
        v-else
        type="button"
        :aria-label="item.label"
        :title="item.label"
        class="inline-flex size-11 items-center justify-center rounded-pill text-muted-foreground transition-colors hover:bg-tint hover:text-ink"
        @click="onTheme"
      >
        <component
          :is="item.icon"
          class="size-5"
          aria-hidden="true"
        />
      </button>
    </template>

    <div class="mt-auto">
      <RouterLink
        :to="settingsNavItem.to ?? '/settings'"
        aria-label="Settings"
        title="Settings"
        class="inline-flex size-11 items-center justify-center rounded-pill transition-colors"
        :class="
          isNavActive(settingsNavItem.to, route.path)
            ? 'bg-tint text-primary'
            : 'text-muted-foreground hover:bg-tint hover:text-ink'
        "
      >
        <Settings
          class="size-5"
          aria-hidden="true"
        />
      </RouterLink>
    </div>
  </nav>
</template>
