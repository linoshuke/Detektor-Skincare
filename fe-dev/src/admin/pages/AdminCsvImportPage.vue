<script setup lang="ts">
import { computed, ref } from 'vue'
import { FileSpreadsheet, Upload } from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import { toast } from '@/shared/components/toast'
import Button from '@/shared/ui/button/Button.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import MockBadge from '../components/MockBadge.vue'
import {
  importCsvRows,
  isAdminCatalogMockEnabled,
  parseCsvText,
  useAdminCatalogMock,
} from '../services/adminCatalogMock'

const props = defineProps<{ search?: string }>()

const MAX_FILE_BYTES = 2 * 1024 * 1024
const enabled = isAdminCatalogMockEnabled()
const catalog = useAdminCatalogMock()

const fileName = ref('')
const csvText = ref('')
const fileError = ref<string | null>(null)
const importing = ref(false)

const parsed = computed(() => parseCsvText(csvText.value))
const hasInput = computed(() => csvText.value.trim().length > 0)
const filteredImports = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return catalog.value.imports
  return catalog.value.imports.filter((item) => item.fileName.toLowerCase().includes(q))
})

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('id-ID', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

async function onFileChange(event: Event): Promise<void> {
  fileError.value = null
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  if (!file.name.toLowerCase().endsWith('.csv') && file.type !== 'text/csv') {
    fileError.value = 'Format berkas harus .csv.'
    return
  }
  if (file.size > MAX_FILE_BYTES) {
    fileError.value = 'Ukuran berkas maksimal 2 MB.'
    return
  }
  try {
    csvText.value = await file.text()
    fileName.value = file.name
  } catch {
    fileError.value = 'Gagal membaca berkas CSV.'
  }
}

function onImport(): void {
  if (!enabled || !hasInput.value || parsed.value.valid.length === 0) return
  importing.value = true
  fileError.value = null
  try {
    const record = importCsvRows(
      fileName.value || 'tempelan-manual.csv',
      parsed.value.valid,
      parsed.value.invalid.length,
    )
    toast.success('Impor CSV selesai', {
      description: `${record.validRows} baris valid ditambahkan ke mock lokal (CR-024).`,
    })
    csvText.value = ''
    fileName.value = ''
  } catch (error) {
    fileError.value = error instanceof Error ? error.message : 'Gagal mengimpor CSV.'
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1440px] flex-col gap-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex flex-col gap-1.5">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="type-h1 text-ink-deep">
            Impor CSV
          </h1>
          <MockBadge />
        </div>
        <p class="type-body text-muted-foreground">
          Validasi berkas CSV berformat <span class="nums-tabular">nama,brand,nomor_bpom</span> per baris; hasil impor tersimpan pada mock lokal.
        </p>
      </div>
    </header>

    <EmptyState
      v-if="!enabled"
      :icon="FileSpreadsheet"
      title="Impor CSV belum tersedia"
      description="Backend aktif tidak menyediakan endpoint impor katalog (CR-024). Aktifkan mock admin_catalog untuk mencoba alur validasi & impor lokal."
    />

    <template v-else>
      <section class="rounded-lg border border-line-soft bg-surface p-5">
        <div class="flex flex-col gap-4">
          <label
            for="csv-file"
            class="flex min-h-28 cursor-pointer flex-col items-center justify-center gap-2 rounded-md border border-dashed border-line bg-bg-admin px-4 py-5 text-center transition-colors hover:border-primary focus-within:border-primary focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary"
          >
            <Upload
              class="size-6 text-primary"
              aria-hidden="true"
            />
            <span class="type-label text-ink-deep">
              {{ fileName || 'Pilih berkas .csv (maks. 2 MB)' }}
            </span>
            <span class="type-caption text-muted-foreground">
              Atau tempel teks CSV di kolom di bawah.
            </span>
            <input
              id="csv-file"
              type="file"
              accept=".csv,text/csv"
              class="sr-only"
              @change="onFileChange"
            >
          </label>

          <div class="flex flex-col gap-1.5">
            <label
              for="csv-text"
              class="type-label text-ink-deep"
            >Isi CSV</label>
            <Textarea
              id="csv-text"
              v-model="csvText"
              :rows="5"
              placeholder="Hydrating Cleanser,AReal Lab,NA18231200001"
            />
          </div>

          <p
            v-if="fileError"
            class="type-label text-danger"
            role="alert"
          >
            {{ fileError }}
          </p>

          <div
            v-if="hasInput"
            class="flex flex-wrap items-center gap-3 rounded-md border border-line-soft bg-bg-admin px-4 py-3"
          >
            <span class="type-label text-ink-deep">Hasil validasi:</span>
            <span class="type-label text-muted-foreground">Total {{ parsed.valid.length + parsed.invalid.length }}</span>
            <span class="type-label text-success">Valid {{ parsed.valid.length }}</span>
            <span class="type-label text-warning">Perlu diperbaiki {{ parsed.invalid.length }}</span>
            <Button
              class="tablet:ml-auto"
              :loading="importing"
              :disabled="parsed.valid.length === 0"
              @click="onImport"
            >
              Impor baris valid
            </Button>
          </div>

          <div
            v-if="parsed.invalid.length > 0"
            class="overflow-x-auto rounded-md border border-warning/20"
          >
            <table class="min-w-full border-collapse text-left">
              <thead>
                <tr class="bg-warning-soft">
                  <th class="px-4 py-3 type-label text-warning">
                    Baris
                  </th>
                  <th class="px-4 py-3 type-label text-warning">
                    Isi
                  </th>
                  <th class="px-4 py-3 type-label text-warning">
                    Masalah
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="item in parsed.invalid"
                  :key="item.rowNumber"
                  class="border-t border-line-soft"
                >
                  <td class="px-4 py-3 type-caption nums-tabular text-ink">
                    {{ item.rowNumber }}
                  </td>
                  <td class="max-w-[280px] truncate px-4 py-3 type-caption text-muted-foreground">
                    {{ item.raw }}
                  </td>
                  <td class="px-4 py-3 type-label text-warning">
                    {{ item.reason }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="rounded-lg border border-line-soft bg-surface">
        <div class="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
          <h2 class="type-title text-ink-deep">
            Riwayat impor
          </h2>
          <span class="rounded-pill bg-tint px-3 py-1 type-badge text-primary">
            {{ filteredImports.length }} riwayat
          </span>
        </div>
        <div
          v-if="filteredImports.length === 0"
          class="px-5 py-8 text-center type-body text-muted-foreground"
        >
          Belum ada riwayat impor.
        </div>
        <div
          v-else
          class="overflow-x-auto"
        >
          <table class="min-w-full border-collapse text-left">
            <thead>
              <tr class="border-b border-line-soft bg-bg-admin/60">
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Berkas
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Total
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Valid
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Perlu diperbaiki
                </th>
                <th class="px-4 py-3 type-label text-muted-foreground">
                  Waktu
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in filteredImports"
                :key="item.id"
                class="border-b border-line-soft last:border-b-0"
              >
                <td class="px-4 py-3 type-label text-ink-deep">
                  {{ item.fileName }}
                </td>
                <td class="px-4 py-3 type-caption nums-tabular text-muted-foreground">
                  {{ item.totalRows }}
                </td>
                <td class="px-4 py-3 type-caption nums-tabular text-success">
                  {{ item.validRows }}
                </td>
                <td class="px-4 py-3 type-caption nums-tabular text-warning">
                  {{ item.invalidRows }}
                </td>
                <td class="px-4 py-3 type-caption text-muted-foreground">
                  {{ formatDate(item.importedAt) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>
