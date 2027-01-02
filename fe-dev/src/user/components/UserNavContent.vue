<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Settings } from 'lucide-vue-next'
import { toast } from '@/shared/components/toast'
import { isNavActive, settingsNavItem, userNavItems } from '../composables/useUserNavigation'
import { useChatSessions } from '../composables/useChatSessions'

const emit = defineEmits<{ navigate: [] }>()
const route = useRoute()
const chats = useChatSessions()

onMounted(() => {
  void chats.load()
})

function onThemeOnly(): void {
  toast.info('Light mode', { description: 'Light is the only theme available in v1.' })
}

function chatActive(id: string): boolean {
  return route.name === 'chat-session' && route.params.id === id
}
</script>

<template>
  <nav
    class="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-3 py-4"
    aria-label="User navigation"
  >
    <ul class="flex flex-col gap-1">
      <li
        v-for="item in userNavItems"
        :key="item.key"
      >
        <RouterLink
          v-if="item.to"
          :to="item.to"
          class="flex min-h-11 w-full items-center gap-3 rounded-pill px-4 py-2 type-body transition-colors"
          :class="
            isNavActive(item.to, route.path)
              ? 'bg-tint font-semibold text-primary'
              : 'text-ink hover:bg-tint'
          "
          @click="emit('navigate')"
        >
          <component
            :is="item.icon"
            class="size-5 shrink-0"
            aria-hidden="true"
          />
          <span class="truncate">{{ item.label }}</span>
          <span
            v-if="item.soon"
            class="ml-auto rounded-pill bg-warning-soft px-1.5 py-0.5 type-badge text-warning"
          >
            Soon
          </span>
        </RouterLink>

        <button
          v-else
          type="button"
          class="flex min-h-11 w-full items-center gap-3 rounded-pill px-4 py-2 text-left type-body text-ink transition-colors hover:bg-tint"
          @click="onThemeOnly"
        >
          <component
            :is="item.icon"
            class="size-5 shrink-0"
            aria-hidden="true"
          />
          <span class="truncate">{{ item.label }}</span>
        </button>
      </li>
    </ul>

    <div class="flex min-h-0 flex-1 flex-col gap-1">
      <p class="px-4 pt-2 type-badge uppercase tracking-wide text-subtle">
        Recent chats
      </p>

      <div
        v-if="chats.loading.value"
        class="flex flex-col gap-2 px-2 py-1"
        aria-hidden="true"
      >
        <span
          v-for="n in 4"
          :key="n"
          class="h-9 animate-pulse rounded-md bg-neutral-soft"
        />
      </div>

      <ul
        v-else-if="chats.items.value.length"
        class="flex min-h-0 flex-col gap-0.5 overflow-y-auto"
      >
        <li
          v-for="chat in chats.items.value"
          :key="chat.id"
        >
          <RouterLink
            :to="`/chat/${chat.id}`"
            class="block truncate rounded-md px-4 py-2 type-caption transition-colors"
            :class="
              chatActive(chat.id)
                ? 'bg-tint font-semibold text-primary'
                : 'text-muted-foreground hover:bg-tint hover:text-ink'
            "
            :title="chat.title"
            @click="emit('navigate')"
          >
            {{ chat.title || 'Untitled chat' }}
          </RouterLink>
        </li>
      </ul>

      <p
        v-else
        class="px-4 py-1 type-caption text-subtle"
      >
        No recent chats yet.
      </p>
    </div>

    <RouterLink
      :to="settingsNavItem.to ?? '/settings'"
      class="flex min-h-11 w-full items-center gap-3 rounded-pill px-4 py-2 type-body text-ink transition-colors hover:bg-tint"
      :class="isNavActive(settingsNavItem.to, route.path) ? 'bg-tint font-semibold text-primary' : ''"
      @click="emit('navigate')"
    >
      <Settings
        class="size-5 shrink-0"
        aria-hidden="true"
      />
      <span class="truncate">{{ settingsNavItem.label }}</span>
    </RouterLink>
  </nav>
</template>
