<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  BadgeCheck,
  Flag,
  ShieldAlert,
  Trash2,
  UserRound,
} from 'lucide-vue-next'
import Avatar from '@/shared/components/Avatar.vue'
import Button from '@/shared/ui/button/Button.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/shared/ui/dialog'
import { toast } from '@/shared/components/toast'
import ReportErrorDialog from '../components/ReportErrorDialog.vue'
import { useAuthStore } from '@/shared/stores/auth'
import { useChatSessions } from '../composables/useChatSessions'
import { deleteAllMyData } from '../services/account'
import {
  isProfileEditMockEnabled,
  loadMockProfileEdit,
  PROFILE_EDIT_MOCK_BADGE,
  saveMockProfileEdit,
} from '../services/profileEditMock'

const route = useRoute()
const auth = useAuthStore()
const chatSessions = useChatSessions()

const reportOpen = ref(false)
const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref<string | null>(null)

const profileMockEnabled = isProfileEditMockEnabled()
const profileForm = reactive(loadMockProfileEdit())

onMounted(() => {
  if (route.query.report === '1') reportOpen.value = true
})

watch(
  () => route.query.report,
  (value) => {
    if (value === '1') reportOpen.value = true
  },
)

function saveProfile(): void {
  saveMockProfileEdit({ ...profileForm })
  toast.success('Profile saved in local mock storage', {
    description: 'MOCK · CR-024 — profile edit has no backend endpoint.',
  })
}

async function confirmDeleteAllData(): Promise<void> {
  deleting.value = true
  deleteError.value = null
  try {
    const result = await deleteAllMyData()
    deleteOpen.value = false
    toast.success('All your data was deleted', {
      description: `Checks: ${result.deleted.checks}, chats: ${result.deleted.chat_sessions}, OCR files: ${result.deleted.ocr_files}.`,
    })
    await chatSessions.load(true)
  } catch (error) {
    deleteError.value = error instanceof Error ? error.message : 'Could not delete data.'
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="mx-auto flex w-full max-w-3xl flex-col gap-6">
    <header class="flex flex-col gap-1">
      <h1 class="type-h1 text-ink-deep">
        Settings
      </h1>
      <p class="type-body text-muted-foreground">
        Account information, local preferences, and data controls.
      </p>
    </header>

    <section class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-5">
      <div class="flex items-center gap-3">
        <Avatar
          :name="auth.userEmail ?? auth.userUid ?? 'Guest'"
          size="lg"
        />
        <div class="min-w-0">
          <h2 class="flex items-center gap-2 type-h3 text-ink-deep">
            <UserRound
              class="size-5 text-primary"
              aria-hidden="true"
            />
            Account
          </h2>
          <p class="truncate type-body text-muted-foreground">
            {{ auth.userEmail ?? (auth.isGuest ? 'Guest account' : 'Signed-in user') }}
          </p>
        </div>
      </div>

      <dl class="grid grid-cols-1 gap-3 border-t border-line-soft pt-4 tablet:grid-cols-2">
        <div>
          <dt class="type-badge uppercase tracking-wide text-subtle">
            User ID
          </dt>
          <dd class="mt-1 break-all type-caption text-ink nums-tabular">
            {{ auth.userUid ?? '—' }}
          </dd>
        </div>
        <div>
          <dt class="type-badge uppercase tracking-wide text-subtle">
            Role
          </dt>
          <dd class="mt-1 flex flex-wrap gap-2">
            <span class="rounded-pill bg-tint px-2.5 py-1 type-badge text-primary">
              {{ auth.isAdmin ? 'Admin' : 'User' }}
            </span>
            <span
              v-if="auth.isGuest"
              class="rounded-pill bg-warning-soft px-2.5 py-1 type-badge text-warning"
            >
              Guest
            </span>
            <span
              v-if="auth.me?.email_verified"
              class="inline-flex items-center gap-1 rounded-pill bg-success-soft px-2.5 py-1 type-badge text-success"
            >
              <BadgeCheck class="size-3" />
              Verified
            </span>
          </dd>
        </div>
      </dl>
    </section>

    <section
      v-if="profileMockEnabled"
      class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-5"
    >
      <div class="flex flex-wrap items-center gap-2">
        <h2 class="type-h3 text-ink-deep">
          Profile details
        </h2>
        <span class="rounded-pill bg-warning-soft px-2 py-0.5 type-badge text-warning">
          {{ PROFILE_EDIT_MOCK_BADGE }}
        </span>
      </div>
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Display name</span>
        <Input
          v-model="profileForm.displayName"
          placeholder="Your name"
        />
      </label>
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Skin type</span>
        <Input
          v-model="profileForm.skinType"
          placeholder="e.g. sensitive, oily, dry"
        />
      </label>
      <label class="flex flex-col gap-1.5">
        <span class="type-label text-ink-deep">Skin concerns</span>
        <Textarea
          v-model="profileForm.concerns"
          :rows="3"
          placeholder="e.g. acne, fragrance sensitivity, pregnancy-safe ingredients"
        />
      </label>
      <Button
        class="self-start"
        @click="saveProfile"
      >
        Save profile
      </Button>
    </section>

    <section class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-5">
      <h2 class="type-h3 text-ink-deep">
        Reports &amp; data
      </h2>

      <div class="flex flex-col gap-3 tablet:flex-row tablet:items-center tablet:justify-between">
        <div class="flex items-start gap-3">
          <Flag
            class="mt-0.5 size-5 shrink-0 text-primary"
            aria-hidden="true"
          />
          <div>
            <p class="type-label text-ink-deep">
              Report system error
            </p>
            <p class="type-caption text-muted-foreground">
              Gap CR-024; the local mock form is available when mock data is enabled.
            </p>
          </div>
        </div>
        <Button
          variant="outline"
          class="shrink-0"
          @click="reportOpen = true"
        >
          Report error
        </Button>
      </div>

      <div class="flex flex-col gap-3 border-t border-line-soft pt-4 tablet:flex-row tablet:items-center tablet:justify-between">
        <div class="flex items-start gap-3">
          <ShieldAlert
            class="mt-0.5 size-5 shrink-0 text-danger"
            aria-hidden="true"
          />
          <div>
            <p class="type-label text-ink-deep">
              Delete all my data
            </p>
            <p class="type-caption text-muted-foreground">
              Permanently delete chats, checks, OCR scans, and uploaded OCR files from this account.
            </p>
          </div>
        </div>
        <Button
          variant="outline-danger"
          class="shrink-0"
          @click="deleteOpen = true"
        >
          <Trash2 />
          Delete all data
        </Button>
      </div>
    </section>

    <ReportErrorDialog
      v-model:open="reportOpen"
      :context="route.fullPath"
    />

    <Dialog
      :open="deleteOpen"
      @update:open="deleteOpen = $event"
    >
      <DialogContent class="max-w-md">
        <DialogTitle>Delete all data?</DialogTitle>
        <DialogDescription>
          This permanently removes all chats, checks, OCR scans, and OCR files. This action cannot be undone.
        </DialogDescription>
        <p
          v-if="deleteError"
          role="alert"
          class="rounded-md bg-danger-soft px-3 py-2 type-caption text-danger"
        >
          {{ deleteError }}
        </p>
        <div class="flex flex-col-reverse gap-3 tablet:flex-row tablet:justify-end">
          <Button
            variant="secondary"
            :disabled="deleting"
            @click="deleteOpen = false"
          >
            Cancel
          </Button>
          <Button
            variant="danger"
            :loading="deleting"
            @click="confirmDeleteAllData"
          >
            Delete everything
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  </div>
</template>
