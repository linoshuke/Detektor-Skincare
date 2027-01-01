<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ClipboardList } from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import { toast } from '@/shared/components/toast'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import Button from '@/shared/ui/button/Button.vue'
import { Sheet, SheetContent } from '@/shared/ui/sheet'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import MockBadge from '../components/MockBadge.vue'
import {
  isAdminCatalogMockEnabled,
  updateSystemReport,
  useAdminCatalogMock,
  type SystemReport,
  type SystemReportStatus,
} from '../services/adminCatalogMock'

const props = defineProps<{ search?: string }>()

const enabled = isAdminCatalogMockEnabled()
const catalog = useAdminCatalogMock()
const { screenClass } = useScreenClass()
const isDesktop = computed(() => screenClass.value === 'desktop')

const selectedId = ref<string | null>(null)
const statusDraft = ref<SystemReportStatus>('Terbuka')
const noteDraft = ref('')
const pageError = ref<string | null>(null)

const STATUS_ORDER: readonly SystemReportStatus[] = ['Terbuka', 'Diproses', 'Selesai']

const filteredReports = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return catalog.value.reports
  return catalog.value.reports.filter((item) =>
    [item.title, item.category, item.productName, item.requesterEmail, item.status]
      .join(' ')
      .toLowerCase()
      .includes(q),
  )
})

const selectedReport = computed<SystemReport | null>(
  () => filteredReports.value.find((item) => item.id === selectedId.value) ?? null,
)

watch(
  () => catalog.value.reports.length,
  (length) => {
    if (!selectedId.value && length > 0) selectedId.value = catalog.value.reports[0]?.id ?? null
  },
  { immediate: true },
)

watch(selectedReport, (report) => {
  if (!report) return
  statusDraft.value = report.status
  noteDraft.value = report.note
})

const statusOptions = computed(() => {
  if (!selectedReport.value) return STATUS_ORDER
  const currentIndex = STATUS_ORDER.indexOf(selectedReport.value.status)
  return STATUS_ORDER.slice(Math.max(0, currentIndex))
})

function statusClass(status: SystemReportStatus): string {
  if (status === 'Selesai') return 'bg-success-soft text-success'
  if (status === 'Diproses') return 'bg-warning-soft text-warning'
  return 'bg-tint text-primary'
}

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('id-ID', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

function onSave(): void {
  if (!selectedReport.value) return
  pageError.value = null
  try {
    updateSystemReport(selectedReport.value.id, statusDraft.value, noteDraft.value)
    toast.success('Laporan diperbarui', {
      description: 'Perubahan tersimpan pada mock lokal (CR-024).',
    })
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Gagal menyimpan laporan.'
  }
}
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1440px] flex-col gap-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex flex-col gap-1.5">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="type-h1 text-ink-deep">
            Laporan Sistem
          </h1>
          <MockBadge />
        </div>
        <p class="type-body text-muted-foreground">
          Status laporan: Terbuka → Diproses → Selesai. Perubahan disimpan pada mock lokal.
        </p>
      </div>
    </header>

    <EmptyState
      v-if="!enabled"
      :icon="ClipboardList"
      title="Laporan sistem belum tersedia"
      description="Backend aktif tidak memiliki tabel/endpoint laporan error (CR-024). Aktifkan mock admin_catalog untuk mencoba alur detail & status."
    />

    <template v-else>
      <div
        v-if="pageError"
        class="rounded-lg border border-danger/20 bg-danger-soft px-4 py-3 type-label text-danger"
        role="alert"
      >
        {{ pageError }}
      </div>

      <div class="grid gap-4 desktop:grid-cols-[min(520px,40%)_minmax(0,1fr)]">
        <section
          class="rounded-lg border border-line-soft bg-surface"
          aria-label="Daftar laporan"
        >
          <div class="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
            <h2 class="type-title text-ink-deep">
              Daftar laporan
            </h2>
            <span class="rounded-pill bg-tint px-3 py-1 type-badge text-primary">
              {{ filteredReports.length }} laporan
            </span>
          </div>

          <div
            v-if="filteredReports.length === 0"
            class="px-5 py-8"
          >
            <EmptyState
              :icon="ClipboardList"
              title="Tidak ada laporan yang cocok"
              description="Ubah kata kunci pencarian pada header."
            />
          </div>

          <ul
            v-else
            class="divide-y divide-line-soft"
          >
            <li
              v-for="item in filteredReports"
              :key="item.id"
            >
              <button
                type="button"
                class="flex min-h-20 w-full flex-col gap-1.5 px-5 py-4 text-left transition-colors hover:bg-bg-admin focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                :class="selectedId === item.id ? 'bg-tint' : ''"
                :aria-current="selectedId === item.id ? 'true' : undefined"
                @click="selectedId = item.id"
              >
                <div class="flex items-start justify-between gap-2">
                  <span class="type-label text-ink-deep">{{ item.title }}</span>
                  <span
                    class="inline-flex shrink-0 rounded-pill px-2.5 py-1 type-badge"
                    :class="statusClass(item.status)"
                  >
                    {{ item.status }}
                  </span>
                </div>
                <span class="type-caption text-muted-foreground">
                  {{ item.category }} · {{ item.productName }}
                </span>
                <span class="type-caption text-subtle">{{ formatDate(item.createdAt) }}</span>
              </button>
            </li>
          </ul>
        </section>

        <!-- Desktop: panel detail sejajar dengan daftar -->
        <section
          v-if="isDesktop"
          class="rounded-lg border border-line-soft bg-surface p-6"
          aria-label="Detail laporan"
        >
          <template v-if="selectedReport">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p class="type-badge text-primary uppercase">
                  {{ selectedReport.category }}
                </p>
                <h2 class="mt-1 type-h2 text-ink-deep">
                  {{ selectedReport.title }}
                </h2>
              </div>
              <span
                class="inline-flex rounded-pill px-3 py-1 type-badge"
                :class="statusClass(selectedReport.status)"
              >
                {{ selectedReport.status }}
              </span>
            </div>

            <dl class="mt-5 grid gap-3 border-y border-line-soft py-4">
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Produk
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedReport.productName }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Pelapor
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedReport.requesterEmail }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Waktu
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ formatDate(selectedReport.createdAt) }}
                </dd>
              </div>
            </dl>

            <div class="mt-5 flex flex-col gap-2">
              <p class="type-label text-ink-deep">
                Deskripsi
              </p>
              <p class="type-body text-muted-foreground">
                {{ selectedReport.description }}
              </p>
            </div>
            <p class="mt-4 type-caption text-muted-foreground">
              {{ selectedReport.evidenceNote }}
            </p>

            <div class="mt-6 flex flex-col gap-3">
              <div class="flex flex-col gap-1.5">
                <label
                  for="report-status"
                  class="type-label text-ink-deep"
                >Status</label>
                <select
                  id="report-status"
                  v-model="statusDraft"
                  class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
                >
                  <option
                    v-for="status in statusOptions"
                    :key="status"
                    :value="status"
                  >
                    {{ status }}
                  </option>
                </select>
              </div>
              <div class="flex flex-col gap-1.5">
                <label
                  for="report-note"
                  class="type-label text-ink-deep"
                >Catatan admin</label>
                <Textarea
                  id="report-note"
                  v-model="noteDraft"
                  :rows="3"
                  placeholder="Tambahkan catatan penanganan"
                />
              </div>
              <div class="flex justify-end">
                <Button @click="onSave">
                  Simpan perubahan
                </Button>
              </div>
            </div>
          </template>
          <EmptyState
            v-else
            title="Pilih laporan"
            description="Pilih satu laporan dari daftar untuk melihat detailnya."
          />
        </section>
      </div>

      <!-- Tablet: detail di sheet kanan; selectedId tetap sama saat melebar -->
      <Sheet
        :open="!isDesktop && Boolean(selectedReport)"
        @update:open="(value: boolean) => { if (!value) selectedId = null }"
      >
        <SheetContent side="right">
          <div
            v-if="selectedReport"
            class="flex flex-col gap-5"
          >
            <div>
              <p class="type-badge text-primary uppercase">
                {{ selectedReport.category }}
              </p>
              <h2 class="mt-1 type-h2 text-ink-deep">
                {{ selectedReport.title }}
              </h2>
              <span
                class="mt-2 inline-flex rounded-pill px-3 py-1 type-badge"
                :class="statusClass(selectedReport.status)"
              >
                {{ selectedReport.status }}
              </span>
            </div>

            <dl class="grid gap-3 border-y border-line-soft py-4">
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Produk
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedReport.productName }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Pelapor
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedReport.requesterEmail }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Waktu
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ formatDate(selectedReport.createdAt) }}
                </dd>
              </div>
            </dl>

            <div class="flex flex-col gap-2">
              <p class="type-label text-ink-deep">
                Deskripsi
              </p>
              <p class="type-body text-muted-foreground">
                {{ selectedReport.description }}
              </p>
            </div>
            <p class="type-caption text-muted-foreground">
              {{ selectedReport.evidenceNote }}
            </p>

            <div class="flex flex-col gap-3">
              <div class="flex flex-col gap-1.5">
                <label
                  for="sheet-report-status"
                  class="type-label text-ink-deep"
                >Status</label>
                <select
                  id="sheet-report-status"
                  v-model="statusDraft"
                  class="h-11 w-full rounded-control border border-line bg-surface px-3 text-base text-ink focus-visible:border-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary tablet:text-sm"
                >
                  <option
                    v-for="status in statusOptions"
                    :key="status"
                    :value="status"
                  >
                    {{ status }}
                  </option>
                </select>
              </div>
              <div class="flex flex-col gap-1.5">
                <label
                  for="sheet-report-note"
                  class="type-label text-ink-deep"
                >Catatan admin</label>
                <Textarea
                  id="sheet-report-note"
                  v-model="noteDraft"
                  :rows="3"
                  placeholder="Tambahkan catatan penanganan"
                />
              </div>
              <div class="flex justify-end">
                <Button @click="onSave">
                  Simpan perubahan
                </Button>
              </div>
            </div>
          </div>
        </SheetContent>
      </Sheet>
    </template>
  </div>
</template>
