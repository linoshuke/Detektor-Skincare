<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Inbox } from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import { toast } from '@/shared/components/toast'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import Button from '@/shared/ui/button/Button.vue'
import { Sheet, SheetContent } from '@/shared/ui/sheet'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import MockBadge from '../components/MockBadge.vue'
import ProductFormDialog from '../components/ProductFormDialog.vue'
import {
  isAdminCatalogMockEnabled,
  updateProductRequest,
  upsertProduct,
  useAdminCatalogMock,
  type AdminProductInput,
  type ProductRequest,
  type ProductRequestStatus,
} from '../services/adminCatalogMock'

const props = defineProps<{ search?: string }>()

const enabled = isAdminCatalogMockEnabled()
const catalog = useAdminCatalogMock()
const { screenClass } = useScreenClass()
const isDesktop = computed(() => screenClass.value === 'desktop')

const selectedId = ref<string | null>(null)
const rejectReason = ref('')
const addDialogOpen = ref(false)
const pageError = ref<string | null>(null)

const filteredRequests = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return catalog.value.requests
  return catalog.value.requests.filter((item) =>
    [item.productName, item.brand, item.bpomNumber, item.status]
      .join(' ')
      .toLowerCase()
      .includes(q),
  )
})

const selectedRequest = computed<ProductRequest | null>(
  () => filteredRequests.value.find((item) => item.id === selectedId.value) ?? null,
)

watch(
  () => catalog.value.requests.length,
  (length) => {
    if (!selectedId.value && length > 0) {
      selectedId.value = catalog.value.requests[0]?.id ?? null
    }
  },
  { immediate: true },
)

const newRequestCount = computed(
  () => catalog.value.requests.filter((item) => item.status === 'Baru').length,
)

watch(selectedRequest, (item) => {
  rejectReason.value = item?.decisionReason ?? ''
})

function statusClass(status: ProductRequestStatus): string {
  if (status === 'Ditambahkan') return 'bg-success-soft text-success'
  if (status === 'Ditolak') return 'bg-danger-soft text-danger'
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

function prefillFrom(item: ProductRequest): AdminProductInput {
  return {
    name: item.productName,
    brand: item.brand,
    bpomNumber: item.bpomNumber,
    halalNumber: '',
    halalStatus: 'unknown',
    bpomStatus: 'unknown',
    composition: [],
    flags: [],
  }
}

function onProcess(item: ProductRequest): void {
  pageError.value = null
  try {
    updateProductRequest(item.id, 'Diproses')
    toast.success('Permintaan diproses')
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Gagal mengubah status.'
  }
}

function onReject(item: ProductRequest): void {
  pageError.value = null
  try {
    updateProductRequest(item.id, 'Ditolak', rejectReason.value)
    toast.success('Permintaan ditolak')
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Alasan penolakan wajib diisi.'
  }
}

function onAddProduct(input: AdminProductInput): void {
  const item = selectedRequest.value
  if (!item) return
  pageError.value = null
  try {
    upsertProduct(input)
    updateProductRequest(item.id, 'Ditambahkan')
    toast.success('Produk ditambahkan ke mock lokal', {
      description: 'Permintaan ditandai Ditambahkan (CR-024).',
    })
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Gagal menambahkan produk.'
  }
}
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1440px] flex-col gap-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex flex-col gap-1.5">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="type-h1 text-ink-deep">
            Permintaan Produk
          </h1>
          <MockBadge />
          <span
            v-if="enabled && newRequestCount > 0"
            class="rounded-pill bg-warning-soft px-3 py-1 type-badge text-warning"
          >
            {{ newRequestCount }} Baru
          </span>
        </div>
        <p class="type-body text-muted-foreground">
          Permintaan dari user: Baru → Diproses → Ditambahkan / Ditolak. Data disimpan pada mock lokal.
        </p>
      </div>
    </header>

    <EmptyState
      v-if="!enabled"
      :icon="Inbox"
      title="Permintaan produk belum tersedia"
      description="Backend aktif tidak memiliki tabel/endpoint permintaan produk (CR-024). Aktifkan mock admin_catalog untuk mencoba alur ini."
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
          aria-label="Daftar permintaan produk"
        >
          <div class="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
            <h2 class="type-title text-ink-deep">
              Daftar permintaan
            </h2>
            <span class="rounded-pill bg-tint px-3 py-1 type-badge text-primary">
              {{ filteredRequests.length }} permintaan
            </span>
          </div>

          <div
            v-if="filteredRequests.length === 0"
            class="px-5 py-8"
          >
            <EmptyState
              :icon="Inbox"
              title="Tidak ada permintaan yang cocok"
              description="Ubah kata kunci pencarian pada header."
            />
          </div>

          <div
            v-else
            class="overflow-x-auto"
          >
            <table class="min-w-full border-collapse text-left">
              <thead>
                <tr class="border-b border-line-soft bg-bg-admin/60">
                  <th class="px-4 py-3 type-label text-muted-foreground">
                    Nama
                  </th>
                  <th class="px-4 py-3 type-label text-muted-foreground">
                    Brand
                  </th>
                  <th class="px-4 py-3 type-label text-muted-foreground">
                    Peminta
                  </th>
                  <th class="px-4 py-3 type-label text-muted-foreground">
                    Tanggal
                  </th>
                  <th class="px-4 py-3 type-label text-muted-foreground">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="item in filteredRequests"
                  :key="item.id"
                  class="cursor-pointer border-b border-line-soft last:border-b-0 hover:bg-bg-admin"
                  :class="selectedId === item.id ? 'bg-tint' : ''"
                  @click="selectedId = item.id"
                >
                  <td class="px-4 py-3 type-label text-ink-deep">
                    {{ item.productName }}
                  </td>
                  <td class="px-4 py-3 type-body text-ink">
                    {{ item.brand || '—' }}
                  </td>
                  <td class="px-4 py-3 type-caption nums-tabular text-muted-foreground">
                    {{ item.requesterCount }}
                  </td>
                  <td class="px-4 py-3 type-caption text-muted-foreground">
                    {{ formatDate(item.requestedAt) }}
                  </td>
                  <td class="px-4 py-3">
                    <span
                      class="inline-flex rounded-pill px-2.5 py-1 type-badge"
                      :class="statusClass(item.status)"
                    >
                      {{ item.status }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- Desktop: panel detail sejajar dengan daftar -->
        <section
          v-if="isDesktop"
          class="rounded-lg border border-line-soft bg-surface p-6"
          aria-label="Detail permintaan produk"
        >
          <template v-if="selectedRequest">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p class="type-badge text-primary uppercase">
                  Permintaan produk
                </p>
                <h2 class="mt-1 type-h2 text-ink-deep">
                  {{ selectedRequest.productName }}
                </h2>
              </div>
              <span
                class="inline-flex rounded-pill px-3 py-1 type-badge"
                :class="statusClass(selectedRequest.status)"
              >
                {{ selectedRequest.status }}
              </span>
            </div>

            <dl class="mt-5 grid gap-3 border-y border-line-soft py-4">
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Brand
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedRequest.brand || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Nomor BPOM
                </dt>
                <dd class="type-label nums-tabular text-ink-deep text-right">
                  {{ selectedRequest.bpomNumber || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Jumlah peminta
                </dt>
                <dd class="type-label nums-tabular text-ink-deep text-right">
                  {{ selectedRequest.requesterCount }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Tanggal
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ formatDate(selectedRequest.requestedAt) }}
                </dd>
              </div>
            </dl>

            <div class="mt-5 flex flex-col gap-2">
              <p class="type-label text-ink-deep">
                Catatan user
              </p>
              <p class="type-body text-muted-foreground">
                {{ selectedRequest.note || '—' }}
              </p>
            </div>

            <div class="mt-6 flex flex-col gap-3">
              <div class="flex flex-col gap-1.5">
                <label
                  for="request-reject-reason"
                  class="type-label text-ink-deep"
                >Alasan penolakan (wajib bila ditolak)</label>
                <Textarea
                  id="request-reject-reason"
                  v-model="rejectReason"
                  :rows="2"
                  placeholder="Mis. nomor BPOM tidak dapat diverifikasi"
                />
              </div>
              <div class="flex flex-wrap gap-2">
                <Button
                  v-if="selectedRequest.status !== 'Baru'"
                  @click="addDialogOpen = true"
                >
                  Tambah ke database
                </Button>
                <Button
                  v-if="selectedRequest.status === 'Baru'"
                  variant="secondary"
                  @click="onProcess(selectedRequest)"
                >
                  Diproses
                </Button>
                <Button
                  v-if="selectedRequest.status !== 'Baru'"
                  variant="outline-danger"
                  @click="onReject(selectedRequest)"
                >
                  Tolak
                </Button>
              </div>
              <p
                v-if="selectedRequest.status === 'Baru'"
                class="type-caption text-muted-foreground"
              >
                Proses permintaan terlebih dahulu sebelum menambahkan atau menolak.
              </p>
              <p
                v-if="selectedRequest.decisionReason"
                class="type-caption text-muted-foreground"
              >
                Keputusan: {{ selectedRequest.status }} · {{ selectedRequest.decisionReason }}
              </p>
            </div>
          </template>
          <EmptyState
            v-else
            title="Pilih permintaan"
            description="Pilih satu permintaan dari daftar untuk melihat detailnya."
          />
        </section>
      </div>

      <!-- Tablet: detail di sheet kanan; selectedId tetap sama saat melebar -->
      <Sheet
        :open="!isDesktop && Boolean(selectedRequest)"
        @update:open="(value: boolean) => { if (!value) selectedId = null }"
      >
        <SheetContent side="right">
          <div
            v-if="selectedRequest"
            class="flex flex-col gap-5"
          >
            <div>
              <p class="type-badge text-primary uppercase">
                Permintaan produk
              </p>
              <h2 class="mt-1 type-h2 text-ink-deep">
                {{ selectedRequest.productName }}
              </h2>
              <span
                class="mt-2 inline-flex rounded-pill px-3 py-1 type-badge"
                :class="statusClass(selectedRequest.status)"
              >
                {{ selectedRequest.status }}
              </span>
            </div>

            <dl class="grid gap-3 border-y border-line-soft py-4">
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Brand
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ selectedRequest.brand || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Nomor BPOM
                </dt>
                <dd class="type-label nums-tabular text-ink-deep text-right">
                  {{ selectedRequest.bpomNumber || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Jumlah peminta
                </dt>
                <dd class="type-label nums-tabular text-ink-deep text-right">
                  {{ selectedRequest.requesterCount }}
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="type-caption text-muted-foreground">
                  Tanggal
                </dt>
                <dd class="type-label text-ink-deep text-right">
                  {{ formatDate(selectedRequest.requestedAt) }}
                </dd>
              </div>
            </dl>

            <div class="flex flex-col gap-2">
              <p class="type-label text-ink-deep">
                Catatan user
              </p>
              <p class="type-body text-muted-foreground">
                {{ selectedRequest.note || '—' }}
              </p>
            </div>

            <div class="flex flex-col gap-3">
              <div class="flex flex-col gap-1.5">
                <label
                  for="sheet-request-reject-reason"
                  class="type-label text-ink-deep"
                >Alasan penolakan (wajib bila ditolak)</label>
                <Textarea
                  id="sheet-request-reject-reason"
                  v-model="rejectReason"
                  :rows="2"
                  placeholder="Mis. nomor BPOM tidak dapat diverifikasi"
                />
              </div>
              <div class="flex flex-wrap gap-2">
                <Button
                  v-if="selectedRequest.status !== 'Baru'"
                  @click="addDialogOpen = true"
                >
                  Tambah ke database
                </Button>
                <Button
                  v-if="selectedRequest.status === 'Baru'"
                  variant="secondary"
                  @click="onProcess(selectedRequest)"
                >
                  Diproses
                </Button>
                <Button
                  v-if="selectedRequest.status !== 'Baru'"
                  variant="outline-danger"
                  @click="onReject(selectedRequest)"
                >
                  Tolak
                </Button>
              </div>
              <p
                v-if="selectedRequest.status === 'Baru'"
                class="type-caption text-muted-foreground"
              >
                Proses permintaan terlebih dahulu sebelum menambahkan atau menolak.
              </p>
            </div>
          </div>
        </SheetContent>
      </Sheet>

      <ProductFormDialog
        v-model:open="addDialogOpen"
        :prefill="selectedRequest ? prefillFrom(selectedRequest) : null"
        @save="onAddProduct"
      />
    </template>
  </div>
</template>
