<script setup lang="ts">
import { computed, ref } from 'vue'
import { Package, Pencil, Plus } from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import FlagChip from '@/shared/components/FlagChip.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import { toast } from '@/shared/components/toast'
import Button from '@/shared/ui/button/Button.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import MockBadge from '../components/MockBadge.vue'
import ProductFormDialog from '../components/ProductFormDialog.vue'
import {
  deleteProduct,
  isAdminCatalogMockEnabled,
  upsertProduct,
  useAdminCatalogMock,
  type AdminProduct,
  type AdminProductInput,
} from '../services/adminCatalogMock'

const props = defineProps<{ search?: string }>()

const enabled = isAdminCatalogMockEnabled()
const catalog = useAdminCatalogMock()

const dialogOpen = ref(false)
const editingProduct = ref<AdminProduct | null>(null)
const pageError = ref<string | null>(null)

const filteredProducts = computed(() => {
  const q = (props.search ?? '').trim().toLowerCase()
  if (!q) return catalog.value.products
  return catalog.value.products.filter((p) =>
    [p.name, p.brand, p.bpomNumber, p.halalNumber, p.composition.join(' ')]
      .join(' ')
      .toLowerCase()
      .includes(q),
  )
})

function openCreate(): void {
  editingProduct.value = null
  pageError.value = null
  dialogOpen.value = true
}

function openEdit(product: AdminProduct): void {
  editingProduct.value = product
  pageError.value = null
  dialogOpen.value = true
}

function onSave(input: AdminProductInput): void {
  pageError.value = null
  try {
    upsertProduct(input, editingProduct.value?.id)
    toast.success(editingProduct.value ? 'Produk diperbarui' : 'Produk ditambahkan', {
      description: 'Perubahan tersimpan pada mock lokal (CR-024).',
    })
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Gagal menyimpan produk.'
  }
}

function onDelete(id: string): void {
  pageError.value = null
  try {
    deleteProduct(id)
    toast.success('Produk dihapus dari mock lokal')
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : 'Gagal menghapus produk.'
  }
}
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1440px] flex-col gap-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex flex-col gap-1.5">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="type-h1 text-ink-deep">
            Data Produk
          </h1>
          <MockBadge />
        </div>
        <p class="type-body text-muted-foreground">
          Katalog produk dan flag bahan disimpan pada mock lokal karena belum ada endpoint backend.
        </p>
      </div>
      <Button
        v-if="enabled"
        @click="openCreate"
      >
        <Plus
          class="size-[18px]"
          aria-hidden="true"
        />
        Tambah Produk
      </Button>
    </header>

    <div
      v-if="pageError"
      class="rounded-lg border border-danger/20 bg-danger-soft px-4 py-3 type-label text-danger"
      role="alert"
    >
      {{ pageError }}
    </div>

    <EmptyState
      v-if="!enabled"
      :icon="Package"
      title="Data produk belum tersedia"
      description="Backend aktif tidak memiliki tabel products (CR-024). Aktifkan VITE_USE_MOCK_DATA=true dan VITE_MOCK_FEATURES=admin_catalog untuk mencoba mock lokal; UI akan menampilkan badge MOCK · CR-024."
    />

    <section
      v-else
      class="rounded-lg border border-line-soft bg-surface"
      aria-label="Daftar produk"
    >
      <div class="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
        <h2 class="type-title text-ink-deep">
          Daftar produk
        </h2>
        <span class="rounded-pill bg-tint px-3 py-1 type-badge text-primary">
          {{ filteredProducts.length }} produk
        </span>
      </div>

      <div
        v-if="filteredProducts.length === 0"
        class="px-5 py-8"
      >
        <EmptyState
          :icon="Package"
          title="Tidak ada produk yang cocok"
          description="Ubah kata kunci pencarian atau tambahkan produk baru."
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
              <th class="hidden px-4 py-3 type-label text-muted-foreground desktop:table-cell">
                Brand
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Nomor BPOM
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Status
              </th>
              <th class="hidden px-4 py-3 type-label text-muted-foreground min-[1024px]:table-cell">
                Komposisi
              </th>
              <th class="px-4 py-3 type-label text-muted-foreground">
                Flag
              </th>
              <th class="px-4 py-3 text-right type-label text-muted-foreground">
                Aksi
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in filteredProducts"
              :key="item.id"
              class="border-b border-line-soft last:border-b-0"
            >
              <td class="px-4 py-3">
                <p class="type-label text-ink-deep">
                  {{ item.name }}
                </p>
                <p
                  v-if="item.brand"
                  class="type-caption text-muted-foreground desktop:hidden"
                >
                  {{ item.brand }}
                </p>
              </td>
              <td class="hidden px-4 py-3 type-body text-ink desktop:table-cell">
                {{ item.brand || '—' }}
              </td>
              <td class="px-4 py-3 type-caption nums-tabular text-muted-foreground">
                {{ item.bpomNumber || '—' }}
              </td>
              <td class="px-4 py-3">
                <div class="flex flex-wrap gap-1.5">
                  <StatusBadge
                    kind="halal"
                    :status="item.halalStatus"
                    locale="id"
                  />
                  <StatusBadge
                    kind="bpom"
                    :status="item.bpomStatus"
                    locale="id"
                  />
                </div>
              </td>
              <td class="hidden max-w-[220px] truncate px-4 py-3 type-caption text-muted-foreground min-[1024px]:table-cell">
                {{ item.composition.join(', ') || '—' }}
              </td>
              <td class="px-4 py-3">
                <div class="flex flex-wrap gap-1.5">
                  <FlagChip
                    v-for="(flag, index) in item.flags"
                    :key="`${flag.ingredient}-${flag.flag}-${index}`"
                    :flag="flag.flag"
                    :title="`${flag.ingredient} · ${flag.flag}`"
                  />
                  <span
                    v-if="item.flags.length === 0"
                    class="type-caption text-muted-foreground"
                  >—</span>
                </div>
              </td>
              <td class="px-4 py-3 text-right">
                <IconButton
                  :label="`Ubah ${item.name}`"
                  variant="ghost"
                  @click="openEdit(item)"
                >
                  <Pencil class="size-4" />
                </IconButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <ProductFormDialog
      v-model:open="dialogOpen"
      :product="editingProduct"
      :show-delete="Boolean(editingProduct)"
      @save="onSave"
      @delete="onDelete"
    />
  </div>
</template>
