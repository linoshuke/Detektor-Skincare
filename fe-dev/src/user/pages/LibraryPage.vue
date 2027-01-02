<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  CalendarDays,
  MessageSquareText,
  ScanLine,
  Trash2,
} from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import ErrorState from '@/shared/components/ErrorState.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import Button from '@/shared/ui/button/Button.vue'
import { toast } from '@/shared/components/toast'
import LibraryCheckDialog from '../components/LibraryCheckDialog.vue'
import { useChatSessions } from '../composables/useChatSessions'
import { deleteChatSession } from '../services/chats'
import {
  listChecks,
  type CheckSummary,
} from '../services/checks'
import { formatDateTime } from '../lib/analysis'
import { isBpomStatus, isHalalStatus } from '@/shared/types/status'
import { ApiError } from '@/shared/services/api'

const route = useRoute()
const chats = useChatSessions()

const tab = ref<'chats' | 'checks'>(route.query.tab === 'checks' ? 'checks' : 'chats')

const checks = ref<CheckSummary[]>([])
const checksLoading = ref(false)
const checksError = ref<string | null>(null)
const checksRequestId = ref<string | null>(null)
const nextOffset = ref<number | null>(0)
const selectedCheckId = ref<string | null>(null)
const detailOpen = ref(false)

function halalStatus(check: CheckSummary): string | null {
  const value = check.verdict?.halal
  return typeof value === 'string' && isHalalStatus(value) ? value : null
}

function bpomStatus(check: CheckSummary): string | null {
  const value = check.verdict?.bpom
  return typeof value === 'string' && isBpomStatus(value) ? value : null
}

async function loadChecks(reset = false): Promise<void> {
  if (checksLoading.value) return
  checksLoading.value = true
  checksError.value = null
  checksRequestId.value = null
  const offset = reset ? 0 : checks.value.length

  try {
    const response = await listChecks({ limit: 20, offset })
    const known = new Set(checks.value.map((item) => item.id))
    const incoming = response.items.filter((item) => !known.has(item.id))
    checks.value = reset ? response.items : [...checks.value, ...incoming]
    nextOffset.value = response.next_offset
  } catch (error) {
    if (error instanceof ApiError) {
      checksError.value = error.message
      checksRequestId.value = error.requestId
    } else {
      checksError.value = error instanceof Error ? error.message : 'Could not load checks.'
    }
  } finally {
    checksLoading.value = false
  }
}

function openCheck(check: CheckSummary): void {
  selectedCheckId.value = check.id
  detailOpen.value = true
}

async function removeChat(id: string, title: string): Promise<void> {
  const confirmed = window.confirm(`Delete chat “${title || 'Untitled chat'}”? This cannot be undone.`)
  if (!confirmed) return
  try {
    await deleteChatSession(id)
    await chats.load(true)
    toast.success('Chat deleted')
  } catch (error) {
    toast.error('Could not delete chat', {
      description: error instanceof Error ? error.message : undefined,
    })
  }
}

onMounted(() => {
  void chats.load(true)
  void loadChecks(true)
})
</script>

<template>
  <div class="mx-auto flex w-full max-w-6xl flex-col gap-6">
    <header class="flex flex-col gap-1">
      <h1 class="type-h1 text-ink-deep">
        Library
      </h1>
      <p class="type-body text-muted-foreground">
        Your chats, scanned labels, and ingredient checks.
      </p>
    </header>

    <div
      class="inline-flex w-fit max-w-full items-center gap-1 rounded-pill border border-line bg-surface p-1"
      role="tablist"
      aria-label="Library sections"
    >
      <button
        type="button"
        role="tab"
        :aria-selected="tab === 'chats'"
        class="min-h-11 rounded-pill px-5 type-button transition-colors"
        :class="tab === 'chats' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
        @click="tab = 'chats'"
      >
        Chats
      </button>
      <button
        type="button"
        role="tab"
        :aria-selected="tab === 'checks'"
        class="min-h-11 rounded-pill px-5 type-button transition-colors"
        :class="tab === 'checks' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
        @click="tab = 'checks'"
      >
        Checks
      </button>
    </div>

    <section
      v-if="tab === 'chats'"
      class="flex flex-col gap-3"
      aria-label="Chat history"
    >
      <div
        v-if="chats.loading.value && !chats.items.value.length"
        class="flex flex-col gap-3"
      >
        <div
          v-for="n in 4"
          :key="n"
          class="h-20 animate-pulse rounded-lg border border-line-soft bg-surface"
        />
      </div>

      <EmptyState
        v-else-if="!chats.items.value.length"
        :icon="MessageSquareText"
        title="No chats yet"
        description="Start a question from the home composer to build your chat history."
      />

      <template v-else>
        <article
          v-for="chat in chats.items.value"
          :key="chat.id"
          class="flex items-center gap-2 rounded-lg border border-line-soft bg-surface p-4 transition-colors hover:border-primary/40"
        >
          <RouterLink
            :to="`/chat/${chat.id}`"
            class="min-w-0 flex-1 rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            <h2 class="truncate type-title text-ink-deep">
              {{ chat.title || 'Untitled chat' }}
            </h2>
            <p class="mt-1 line-clamp-2 type-caption leading-5 text-muted-foreground">
              {{ chat.last_turn?.reply || chat.last_turn?.query || 'Open conversation' }}
            </p>
            <p class="mt-2 flex items-center gap-1.5 type-caption text-subtle">
              <CalendarDays
                class="size-3.5"
                aria-hidden="true"
              />
              {{ formatDateTime(chat.updated_at) }}
            </p>
          </RouterLink>
          <IconButton
            label="Delete chat"
            variant="ghost"
            class="shrink-0 text-danger hover:bg-danger-soft"
            @click="removeChat(chat.id, chat.title)"
          >
            <Trash2 class="size-4" />
          </IconButton>
        </article>
      </template>
    </section>

    <section
      v-else
      class="flex flex-col gap-4"
      aria-label="Check history"
    >
      <ErrorState
        v-if="checksError"
        :message="checksError"
        :request-id="checksRequestId"
        @retry="loadChecks(true)"
      />

      <div
        v-else-if="checksLoading && !checks.length"
        class="grid grid-cols-1 gap-3 tablet:grid-cols-2 desktop:grid-cols-3"
      >
        <div
          v-for="n in 6"
          :key="n"
          class="h-44 animate-pulse rounded-lg border border-line-soft bg-surface"
        />
      </div>

      <EmptyState
        v-else-if="!checks.length"
        :icon="ScanLine"
        title="No checks yet"
        description="Ask about an ingredient or scan a product label to see analysis history here."
      />

      <div
        v-else
        class="grid grid-cols-1 gap-3 tablet:grid-cols-2 desktop:grid-cols-3"
      >
        <button
          v-for="check in checks"
          :key="check.id"
          type="button"
          class="flex min-h-[176px] flex-col gap-3 rounded-lg border border-line-soft bg-surface p-4 text-left transition-colors hover:border-primary/50 hover:bg-tint/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          @click="openCheck(check)"
        >
          <div class="flex items-start justify-between gap-2">
            <span
              class="flex size-10 shrink-0 items-center justify-center rounded-pill bg-tint text-primary [&_svg]:size-5"
              aria-hidden="true"
            >
              <ScanLine v-if="check.source === 'scanned'" />
              <MessageSquareText v-else />
            </span>
            <span class="type-caption text-subtle nums-tabular">
              {{ formatDateTime(check.created_at) }}
            </span>
          </div>

          <h2 class="line-clamp-2 type-title text-ink-deep">
            {{ check.query }}
          </h2>
          <p class="line-clamp-3 flex-1 type-caption leading-5 text-muted-foreground">
            {{ check.reply || 'Analysis available.' }}
          </p>

          <div class="flex flex-wrap gap-2">
            <StatusBadge
              v-if="halalStatus(check)"
              kind="halal"
              :status="halalStatus(check)!"
            />
            <StatusBadge
              v-if="bpomStatus(check)"
              kind="bpom"
              :status="bpomStatus(check)!"
            />
            <span
              v-if="check.source === 'scanned'"
              class="rounded-pill bg-neutral-soft px-2.5 py-1 type-badge text-neutral"
            >
              Scanned
            </span>
          </div>
        </button>
      </div>

      <div class="flex justify-center">
        <Button
          v-if="nextOffset !== null && !checksLoading"
          variant="outline"
          @click="loadChecks(false)"
        >
          Load more
        </Button>
        <p
          v-else-if="checksLoading"
          class="type-caption text-muted-foreground"
          aria-live="polite"
        >
          Loading more checks…
        </p>
      </div>
    </section>

    <LibraryCheckDialog
      v-model:open="detailOpen"
      :check-id="selectedCheckId"
    />
  </div>
</template>
