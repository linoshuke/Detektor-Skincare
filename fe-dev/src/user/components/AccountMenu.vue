<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from 'reka-ui'
import { Flag, LogOut, Settings, UserRound } from 'lucide-vue-next'
import Avatar from '@/shared/components/Avatar.vue'
import { useAuthStore } from '@/shared/stores/auth'
import { toast } from '@/shared/components/toast'

const auth = useAuthStore()
const router = useRouter()

const displayName = computed(() => auth.userEmail ?? (auth.isGuest ? 'Guest' : 'Account'))
const initial = computed(() => auth.userEmail ?? 'Guest')

async function onLogout(): Promise<void> {
  await auth.logout()
  toast.success('Logged out')
  await router.replace('/welcome')
}

function reportError(): void {
  toast.info('Report system error', {
    description: 'Fitur lapor error adalah gap CR-024 dan dijadwalkan pada Fase 4e.',
  })
}
</script>

<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger
      class="inline-flex items-center gap-2 rounded-pill p-0.5 transition-colors hover:bg-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      :aria-label="`Account menu for ${displayName}`"
    >
      <Avatar
        :name="initial"
        size="sm"
      />
    </DropdownMenuTrigger>

    <DropdownMenuPortal>
      <DropdownMenuContent
        align="end"
        :side-offset="8"
        class="z-50 w-60 rounded-lg border border-line-soft bg-surface p-1.5 shadow-overlay focus-visible:outline-none"
      >
        <DropdownMenuLabel class="flex items-center gap-2 px-2.5 py-2">
          <UserRound
            class="size-4 shrink-0 text-primary"
            aria-hidden="true"
          />
          <span class="truncate type-label text-ink-deep">{{ displayName }}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator class="my-1 h-px bg-line-soft" />

        <DropdownMenuItem
          as-child
          class="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 type-body text-ink outline-none transition-colors hover:bg-tint focus:bg-tint"
        >
          <RouterLink to="/settings">
            <Settings
              class="size-4 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            Settings
          </RouterLink>
        </DropdownMenuItem>

        <DropdownMenuItem
          class="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 type-body text-ink outline-none transition-colors hover:bg-tint focus:bg-tint"
          @select="reportError"
        >
          <Flag
            class="size-4 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
          Report system error
          <span class="ml-auto rounded-pill bg-warning-soft px-1.5 py-0.5 type-badge text-warning">Soon</span>
        </DropdownMenuItem>

        <DropdownMenuSeparator class="my-1 h-px bg-line-soft" />

        <DropdownMenuItem
          v-if="auth.isAuthenticated"
          class="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 type-body text-danger outline-none transition-colors hover:bg-danger-soft focus:bg-danger-soft"
          @select="onLogout"
        >
          <LogOut
            class="size-4 shrink-0"
            aria-hidden="true"
          />
          Log out
        </DropdownMenuItem>
        <DropdownMenuItem
          v-else
          as-child
          class="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 type-body text-primary outline-none transition-colors hover:bg-tint focus:bg-tint"
        >
          <RouterLink to="/welcome">
            <UserRound
              class="size-4 shrink-0"
              aria-hidden="true"
            />
            Log in / Register
          </RouterLink>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
