<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  Activity,
  AlertCircle,
  Database,
  RefreshCw,
  Server,
  Users,
} from 'lucide-vue-next'

import Button from '@/shared/ui/button/Button.vue'
import Skeleton from '@/shared/ui/skeleton/Skeleton.vue'
import { toast } from '@/shared/components/toast'
import { ApiError } from '@/shared/services/api'
import {
  getAdminUsers,
  getLlmCalls,
  getLlmStatus,
  pingLlm,
  type AdminUserItem,
  type LlmCallItem,
  type LlmStatus,
} from '../services/adminApi'

const props = defineProps<{
  search?: string
}>()

const status = ref<LlmStatus | null>(null)
const calls = ref<LlmCallItem[]>([])
const users = ref<AdminUserItem[]>([])
const usersNextToken = ref<string | null>(null)

const loadingStatus = ref(false)
const loadingCalls = ref(false)
const loadingUsers = ref(false)
const pinging = ref(false)

const statusError = ref<string | null>(null)
const callsError = ref<string | null>(null)
const usersError = ref<string | null>(null)

function formatMs(ms: number | null): string {
  if (ms == null) return '—'
  return `${ms.toLocaleString('id-ID')} ms`
}

function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('id-ID', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

function formatEpochMs(value: number | null): string {
  if (value == null) return '—'
  return formatDate(new Date(value).toISOString())
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    const id = error.requestId ? ` (ID: ${error.requestId})` : ''
    return `${error.message}${id}`
  }
  return error instanceof Error ? error.message : fallback
}

async function loadStatus(): Promise<void> {
  loadingStatus.value = true
  statusError.value = null
  try {
    status.value = await getLlmStatus()
  } catch (error) {
    statusError.value = errorMessage(error, 'Gagal memuat status LLM.')
  } finally {
    loadingStatus.value = false
  }
}

async function loadCalls(): Promise<void> {
  loadingCalls.value = true
  callsError.value = null
  try {
    const result = await getLlmCalls(20)
    calls.value = result.items
  } catch (error) {
    callsError.value = errorMessage(error, 'Gagal memuat riwayat panggilan LLM.')
  } finally {
    loadingCalls.value = false
  }
}

async function loadUsers(reset = false): Promise<void> {
  loadingUsers.value = true
  usersError.value = null
  try {
    const result = await getAdminUsers(20, reset ? undefined : usersNextToken.value ?? undefined)
    users.value = reset ? result.items : [...users.value, ...result.items]
    usersNextToken.value = result.next_page_token
  } catch (error) {
    usersError.value = errorMessage(error, 'Gagal memuat daftar pengguna.')
  } finally {
    loadingUsers.value = false
  }
}

async function onPing(): Promise<void> {
  pinging.value = true
  try {
    const result = await pingLlm()
    if (result.ok) {
      toast.success('Ping LLM berhasil', {
        description: `${result.provider} · ${result.model} · ${result.latency_ms} ms`,
      })
    } else {
      toast.error('Ping LLM gagal', {
        description: result.error ?? 'Model tidak merespons.',
      })
    }
  } catch (error) {
    toast.error('Ping LLM gagal', {
      description: errorMessage(error, 'Tidak dapat menghubungi layanan LLM.'),
    })
  } finally {
    pinging.value = false
  }
}

async function refreshAll(): Promise<void> {
  await Promise.all([loadStatus(), loadCalls(), loadUsers(true)])
}

const filteredCalls = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return calls.value
  return calls.value.filter((item) =>
    [item.id, item.model, item.kind, item.status, item.error ?? '', item.provider]
      .join(' ')
      .toLowerCase()
      .includes(q),
  )
})

const filteredUsers = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return users.value
  return users.value.filter((item) =>
    [item.uid, item.email ?? '', item.method].join(' ').toLowerCase().includes(q),
  )
})

const statusCards = computed(() => {
  const s = status.value
  return [
    {
      label: 'Status LLM',
      value: s ? (s.available ? 'Tersedia' : 'Tidak tersedia') : '—',
      meta: s ? `${s.provider} · ${s.model}` : 'Memuat status layanan',
      tone: s?.available ? 'success' : 'danger',
      icon: Server,
    },
    {
      label: 'Panggilan hari ini',
      value: s ? String(s.daily_used) : '—',
      meta: s ? `Sisa ${s.remaining} dari ${s.daily_limit}` : 'Kuota harian',
      tone: 'neutral',
      icon: Activity,
    },
    {
      label: 'Pengguna terdaftar',
      value: users.value.length ? String(users.value.length) : '—',
      meta: usersNextToken.value ? 'Masih ada halaman berikutnya' : 'Dari Firebase Auth',
      tone: 'neutral',
      icon: Users,
    },
  ] as const
})

onMounted(() => {
  void refreshAll()
})
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1440px] flex-col gap-6">
    <div class="flex flex-col gap-3 tablet:flex-row tablet:items-end tablet:justify-between">
      <div>
        <p class="type-body text-muted-foreground">
          Pantau kesehatan LLM dan daftar pengguna. Data diambil langsung dari API admin.
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          :loading="pinging"
          :disabled="loadingStatus || loadingCalls || loadingUsers"
          @click="onPing"
        >
          <Activity
            v-if="!pinging"
            class="size-[18px]"
            aria-hidden="true"
          />
          Ping LLM
        </Button>
        <Button
          variant="outline"
          :loading="loadingStatus || loadingCalls || loadingUsers"
          @click="refreshAll"
        >
          <RefreshCw
            v-if="!(loadingStatus || loadingCalls || loadingUsers)"
            class="size-[18px]"
            aria-hidden="true"
          />
          Muat ulang
        </Button>
      </div>
    </div>

    <!-- KPI / status cards -->
    <section
      class="grid gap-4"
      style="grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));"
      aria-label="Ringkasan status"
    >
      <template v-if="loadingStatus && !status">
        <Skeleton
          v-for="n in 3"
          :key="n"
          class="h-[120px] rounded-lg"
        />
      </template>
      <article
        v-for="card in statusCards"
        v-else
        :key="card.label"
        class="rounded-lg border border-line-soft bg-surface p-5"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <p class="type-label text-muted-foreground">
              {{ card.label }}
            </p>
            <p
              class="mt-2 type-stat text-ink-deep"
              :class="card.tone === 'success' ? 'text-success' : card.tone === 'danger' ? 'text-danger' : ''"
            >
              {{ card.value }}
            </p>
            <p class="mt-2 type-caption text-muted-strong">
              {{ card.meta }}
            </p>
          </div>
          <span
            class="flex size-11 shrink-0 items-center justify-center rounded-md"
            :class="card.tone === 'success' ? 'bg-success-soft text-success' : card.tone === 'danger' ? 'bg-danger-soft text-danger' : 'bg-tint text-primary'"
            aria-hidden="true"
          >
            <component
              :is="card.icon"
              class="size-5"
              :stroke-width="1.8"
            />
          </span>
        </div>
      </article>
    </section>

    <div
      v-if="statusError"
      class="flex items-start gap-3 rounded-lg border border-danger/20 bg-danger-soft px-4 py-3 text-danger"
      role="alert"
    >
      <AlertCircle
        class="mt-0.5 size-4 shrink-0"
        aria-hidden="true"
      />
      <div>
        <p class="type-label font-semibold">
          Gagal memuat status LLM
        </p>
        <p class="type-body">
          {{ statusError }}
        </p>
      </div>
    </div>

    <!-- LLM detail + calls -->
    <div class="grid gap-6 desktop:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <section class="rounded-lg border border-line-soft bg-surface">
        <div class="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div>
            <h2 class="type-title text-ink-deep">
              Riwayat panggilan LLM
            </h2>
            <p class="type-caption text-muted-foreground">
              20 panggilan terbaru dari sistem.
            </p>
          </div>
          <span class="inline-flex items-center rounded-pill bg-tint px-3 py-1 type-badge text-primary">
            {{ filteredCalls.length }} item
          </span>
        </div>

        <div
          v-if="callsError"
          class="px-5 py-4 type-body text-danger"
          role="alert"
        >
          {{ callsError }}
        </div>

        <div
          v-else
          class="overflow-x-auto"
        >
          <table class="min-w-full border-collapse text-left">
            <thead>
              <tr class="border-b border-line-soft bg-bg-admin/60">
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Waktu
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Model
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Jenis
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Status
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Latensi
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-if="loadingCalls && calls.length === 0"
              >
                <td
                  colspan="5"
                  class="px-4 py-6"
                >
                  <div class="flex flex-col gap-2">
                    <Skeleton class="h-5 w-full" />
                    <Skeleton class="h-5 w-4/5" />
                    <Skeleton class="h-5 w-3/4" />
                  </div>
                </td>
              </tr>
              <tr
                v-else-if="filteredCalls.length === 0"
              >
                <td
                  colspan="5"
                  class="px-4 py-10 text-center type-body text-muted-foreground"
                >
                  Belum ada riwayat panggilan LLM.
                </td>
              </tr>
              <tr
                v-for="item in filteredCalls"
                :key="item.id"
                class="border-b border-line-soft last:border-b-0"
              >
                <td class="px-4 py-3 type-caption text-ink">
                  {{ formatDate(item.created_at) }}
                </td>
                <td class="max-w-[220px] truncate px-4 py-3 type-caption text-ink">
                  {{ item.model }}
                </td>
                <td class="px-4 py-3 type-caption text-muted-foreground">
                  {{ item.kind }}
                </td>
                <td class="px-4 py-3">
                  <span
                    class="inline-flex items-center rounded-pill px-2.5 py-1 type-badge"
                    :class="item.status === 'success' ? 'bg-success-soft text-success' : item.status === 'error' ? 'bg-danger-soft text-danger' : 'bg-warning-soft text-warning'"
                  >
                    {{ item.status }}
                  </span>
                </td>
                <td class="px-4 py-3 type-caption nums-tabular text-muted-foreground">
                  {{ formatMs(item.latency_ms) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="rounded-lg border border-line-soft bg-surface p-5">
        <div class="flex items-center gap-3">
          <span
            class="flex size-11 items-center justify-center rounded-md bg-tint text-primary"
            aria-hidden="true"
          >
            <Database
              class="size-5"
              :stroke-width="1.8"
            />
          </span>
          <div>
            <h2 class="type-title text-ink-deep">
              Detail konfigurasi LLM
            </h2>
            <p class="type-caption text-muted-foreground">
              Informasi runtime dari backend.
            </p>
          </div>
        </div>

        <div
          v-if="loadingStatus && !status"
          class="mt-5 flex flex-col gap-3"
        >
          <Skeleton class="h-4 w-full" />
          <Skeleton class="h-4 w-4/5" />
          <Skeleton class="h-4 w-3/4" />
          <Skeleton class="h-4 w-2/3" />
        </div>

        <dl
          v-else
          class="mt-5 grid gap-3"
        >
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Provider
            </dt>
            <dd class="type-label text-ink-deep text-right">
              {{ status?.provider ?? '—' }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Model
            </dt>
            <dd class="type-label text-ink-deep text-right break-all">
              {{ status?.model ?? '—' }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Kuota harian
            </dt>
            <dd class="type-label text-ink-deep text-right nums-tabular">
              {{ status ? `${status.daily_used} / ${status.daily_limit}` : '—' }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Sisa kuota
            </dt>
            <dd class="type-label text-ink-deep text-right nums-tabular">
              {{ status?.remaining ?? '—' }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Tanggal penggunaan
            </dt>
            <dd class="type-label text-ink-deep text-right">
              {{ status?.usage_date ?? '—' }}
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4 border-b border-line-soft pb-3">
            <dt class="type-caption text-muted-foreground">
              Kunci API
            </dt>
            <dd class="type-label text-ink-deep text-right">
              {{ status?.key_configured ? 'Terkonfigurasi' : 'Belum ada' }}
              <span
                v-if="status?.key_source"
                class="text-muted-foreground"
              >({{ status.key_source }})</span>
            </dd>
          </div>
          <div class="flex items-start justify-between gap-4">
            <dt class="type-caption text-muted-foreground">
              Catatan
            </dt>
            <dd class="type-label text-right text-muted-foreground">
              {{ status?.reason ?? '—' }}
            </dd>
          </div>
        </dl>
      </section>
    </div>

    <!-- Users -->
    <section class="rounded-lg border border-line-soft bg-surface">
      <div class="flex flex-col gap-3 border-b border-line-soft px-5 py-4 tablet:flex-row tablet:items-center tablet:justify-between">
        <div>
          <h2 class="type-title text-ink-deep">
            Pengguna Firebase
          </h2>
          <p class="type-caption text-muted-foreground">
            Daftar akun dari Firebase Auth (endpoint admin).
          </p>
        </div>
        <span class="inline-flex items-center rounded-pill bg-tint px-3 py-1 type-badge text-primary">
          {{ filteredUsers.length }} ditampilkan
        </span>
      </div>

      <div
        v-if="usersError"
        class="px-5 py-4 type-body text-danger"
        role="alert"
      >
        {{ usersError }}
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full border-collapse text-left">
          <thead>
            <tr class="border-b border-line-soft bg-bg-admin/60">
              <th class="px-4 py-3 type-label text-muted-foreground">
                Email
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Metode
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                UID
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Dibuat
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Login terakhir
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loadingUsers && users.length === 0">
              <td
                colspan="5"
                class="px-4 py-6"
              >
                <div class="flex flex-col gap-2">
                  <Skeleton class="h-5 w-full" />
                  <Skeleton class="h-5 w-5/6" />
                  <Skeleton class="h-5 w-2/3" />
                </div>
              </td>
            </tr>
            <tr v-else-if="filteredUsers.length === 0">
              <td
                colspan="5"
                class="px-4 py-10 text-center type-body text-muted-foreground"
              >
                Tidak ada pengguna yang cocok.
              </td>
            </tr>
            <tr
              v-for="item in filteredUsers"
              :key="item.uid"
              class="border-b border-line-soft last:border-b-0"
            >
              <td class="px-4 py-3 type-body text-ink">
                {{ item.email ?? '—' }}
              </td>
              <td class="px-4 py-3">
                <span class="inline-flex rounded-pill bg-neutral-soft px-2.5 py-1 type-badge text-neutral">
                  {{ item.method || '—' }}
                </span>
              </td>
              <td class="max-w-[220px] truncate px-4 py-3 type-caption nums-tabular text-muted-foreground">
                {{ item.uid }}
              </td>
              <td class="px-4 py-3 type-caption text-muted-foreground">
                {{ formatEpochMs(item.created_at_ms) }}
              </td>
              <td class="px-4 py-3 type-caption text-muted-foreground">
                {{ formatEpochMs(item.last_sign_in_at_ms) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div
        v-if="usersNextToken"
        class="flex justify-center border-t border-line-soft px-5 py-4"
      >
        <Button
          variant="secondary"
          :loading="loadingUsers"
          @click="loadUsers(false)"
        >
          Muat lebih banyak
        </Button>
      </div>
    </section>

    <p class="type-caption text-muted-foreground">
      Catatan: Fase 5b menampilkan diagnostik LLM dan daftar pengguna sesuai endpoint backend yang tersedia. Fitur CRUD produk, CSV, laporan, dan permintaan produk adalah gap v1 (CR-024).
    </p>
  </div>
</template>
