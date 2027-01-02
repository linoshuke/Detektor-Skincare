<script setup lang="ts">
/**
 * ComponentPreviewPage — pratinjau dev Fase 3 (F-04/F-05).
 * Menampilkan seluruh varian & state shared/ui + shared/components.
 * Rute: /dev/components (hanya terdaftar saat import.meta.env.DEV).
 *
 * Pengubah "Area" memasang data-area pada <body> agar kontrol DAN konten
 * Dialog/Sheet yang di-teleport ke body mewarisi radius-control
 * (pill user / md admin) — sesuai 03_DESIGN_SPEC.md §6.
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Camera,
  ChevronRight,
  Download,
  FileText,
  Heart,
  Image as ImageIcon,
  Lock,
  Mail,
  Pencil,
  Plus,
  Search,
  Settings,
  Trash2,
} from 'lucide-vue-next'

import Button from '@/shared/ui/button/Button.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import Input from '@/shared/ui/input/Input.vue'
import Textarea from '@/shared/ui/textarea/Textarea.vue'
import Checkbox from '@/shared/ui/checkbox/Checkbox.vue'
import Skeleton from '@/shared/ui/skeleton/Skeleton.vue'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/shared/ui/dialog'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/shared/ui/sheet'

import BrandLogo from '@/shared/components/BrandLogo.vue'
import Avatar from '@/shared/components/Avatar.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import FlagChip from '@/shared/components/FlagChip.vue'
import EmptyState from '@/shared/components/EmptyState.vue'
import ErrorState from '@/shared/components/ErrorState.vue'
import { toast } from '@/shared/components/toast'

import { CLASSIFIER_FLAGS, FLAG_FAMILIES } from '@/shared/types/flags'
import { BPOM_STATUS_META, HALAL_STATUS_META } from '@/shared/types/status'
import avatarSample from '@/assets/favicon_io/android-chrome-192x192.png'

type Area = 'user' | 'admin'
const area = ref<Area>('user')

onMounted(() => {
  document.body.dataset.area = area.value
})
watch(area, (value) => {
  document.body.dataset.area = value
})
onBeforeUnmount(() => {
  delete document.body.dataset.area
})

// Form controls
const query = ref('')
const email = ref('')
const password = ref('')
const about = ref('')
const agree = ref(false)
const notify = ref(true)
const hearted = ref(false)

// Overlays
const dialogOpen = ref(false)
const sheetBottom = ref(false)
const sheetRight = ref(false)
const saving = ref(false)

// Error state demo
const showError = ref(true)
const retrying = ref(false)

const halalStatuses = Object.keys(HALAL_STATUS_META)
const bpomStatuses = Object.keys(BPOM_STATUS_META)
const flagCatalog = [...CLASSIFIER_FLAGS, 'comedogenic_3/5', ...FLAG_FAMILIES]

function saveDialog(): void {
  saving.value = true
  window.setTimeout(() => {
    saving.value = false
    dialogOpen.value = false
    toast.success('Changes saved', { description: 'Pratinjau Fase 3 — tidak ada request.' })
  }, 700)
}

function retryError(): void {
  retrying.value = true
  window.setTimeout(() => {
    retrying.value = false
    showError.value = false
    toast.success('Retried successfully')
  }, 800)
}
</script>

<template>
  <main class="page-container flex flex-col gap-10 py-10">
    <!-- Header -->
    <header class="flex flex-col gap-4">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div class="flex flex-col gap-2">
          <BrandLogo size="lg" />
          <h1 class="type-display text-ink-deep">
            Component Library
          </h1>
          <p class="max-w-2xl type-body text-muted-foreground">
            Fase 3 — <code>shared/ui</code> (primitif) + <code>shared/components</code> (produk).
            Semua warna, radius, spasi, dan tipografi memakai token; tidak ada logika role di shared.
          </p>
        </div>

        <div
          class="inline-flex items-center gap-1 rounded-pill border border-line bg-surface p-1"
          role="group"
          aria-label="Pratinjau bentuk kontrol per area"
        >
          <button
            type="button"
            class="h-10 rounded-pill px-4 type-label transition-colors"
            :class="area === 'user' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
            :aria-pressed="area === 'user'"
            @click="area = 'user'"
          >
            Area user
          </button>
          <button
            type="button"
            class="h-10 rounded-pill px-4 type-label transition-colors"
            :class="area === 'admin' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-tint'"
            :aria-pressed="area === 'admin'"
            @click="area = 'admin'"
          >
            Area admin
          </button>
        </div>
      </div>
      <p class="type-caption text-subtle">
        Pengubah area memasang <code>data-area</code> pada <code>&lt;body&gt;</code>; kontrol dan
        Dialog/Sheet yang di-teleport mewarisi radius <code>rounded-control</code> (pill ↔ md).
      </p>
    </header>

    <!-- Buttons -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        Button
      </h2>
      <div class="flex flex-wrap items-center gap-3 rounded-lg border border-line-soft bg-surface p-6">
        <Button variant="primary">
          <Plus /> New chat
        </Button>
        <Button variant="outline">
          <Download /> Export
        </Button>
        <Button variant="ghost">
          Ghost
        </Button>
        <Button variant="danger">
          <Trash2 /> Delete
        </Button>
        <Button variant="outline-danger">
          Cancel action
        </Button>
        <Button
          variant="primary"
          size="lg"
        >
          Primary CTA 48
        </Button>
        <Button
          variant="primary"
          loading
        >
          Saving…
        </Button>
        <Button
          variant="primary"
          disabled
        >
          Disabled
        </Button>
      </div>
    </section>

    <!-- Icon buttons -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        IconButton
      </h2>
      <div class="flex flex-wrap items-center gap-3 rounded-lg border border-line-soft bg-surface p-6">
        <IconButton label="Edit">
          <Pencil />
        </IconButton>
        <IconButton
          label="Favorite"
          variant="tint"
          @click="hearted = !hearted"
        >
          <Heart :class="hearted ? 'fill-coral text-coral' : ''" />
        </IconButton>
        <IconButton
          label="Settings"
          variant="outline"
        >
          <Settings />
        </IconButton>
        <IconButton
          label="Delete"
          variant="outline"
        >
          <Trash2 />
        </IconButton>
        <IconButton
          label="Search"
          variant="primary"
        >
          <Search />
        </IconButton>
        <span class="type-caption text-muted-foreground">Semua 44×44 dengan aria-label.</span>
      </div>
    </section>

    <!-- Form controls -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        Input, Textarea, Checkbox
      </h2>
      <div class="grid grid-cols-1 gap-5 rounded-lg border border-line-soft bg-surface p-6 tablet:grid-cols-2">
        <div class="flex flex-col gap-2">
          <label
            for="pv-search"
            class="type-label text-ink-deep"
          >Search</label>
          <div class="relative">
            <Search
              class="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-subtle"
              aria-hidden="true"
            />
            <Input
              id="pv-search"
              v-model="query"
              placeholder="Search ingredients…"
              class="pl-11"
            />
          </div>
        </div>

        <div class="flex flex-col gap-2">
          <label
            for="pv-email"
            class="type-label text-ink-deep"
          >Email</label>
          <div class="relative">
            <Mail
              class="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-subtle"
              aria-hidden="true"
            />
            <Input
              id="pv-email"
              v-model="email"
              type="email"
              placeholder="you@example.test"
              class="pl-11"
            />
          </div>
        </div>

        <div class="flex flex-col gap-2">
          <label
            for="pv-pass"
            class="type-label text-ink-deep"
          >Password</label>
          <div class="relative">
            <Lock
              class="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-subtle"
              aria-hidden="true"
            />
            <Input
              id="pv-pass"
              v-model="password"
              type="password"
              placeholder="••••••••"
              class="pl-11"
            />
          </div>
        </div>

        <div class="flex flex-col gap-2">
          <label
            for="pv-invalid"
            class="type-label text-ink-deep"
          >Invalid state</label>
          <Input
            id="pv-invalid"
            model-value="bukan-email"
            invalid
            placeholder="Email"
          />
          <p class="type-caption text-danger">
            Format email tidak valid.
          </p>
        </div>

        <div class="flex flex-col gap-2 tablet:col-span-2">
          <label
            for="pv-about"
            class="type-label text-ink-deep"
          >Textarea</label>
          <Textarea
            id="pv-about"
            v-model="about"
            placeholder="Catatan atau daftar bahan…"
            :rows="3"
          />
        </div>

        <div class="flex flex-col gap-3 tablet:col-span-2">
          <div class="flex min-h-11 items-center gap-3">
            <Checkbox
              id="pv-agree"
              v-model="agree"
            />
            <label
              for="pv-agree"
              class="type-body text-ink"
            >I understand this is not medical advice.</label>
          </div>
          <div class="flex min-h-11 items-center gap-3">
            <Checkbox
              id="pv-notify"
              v-model="notify"
            />
            <label
              for="pv-notify"
              class="type-body text-ink"
            >Send me scan reminders</label>
          </div>
          <div class="flex min-h-11 items-center gap-3">
            <Checkbox
              id="pv-disabled"
              disabled
            />
            <label
              for="pv-disabled"
              class="type-body text-subtle"
            >Disabled checkbox</label>
          </div>
          <p class="type-caption text-muted-foreground">
            Checkbox: agree={{ agree ? 'true' : 'false' }}, notify={{ notify ? 'true' : 'false' }}.
          </p>
        </div>
      </div>
    </section>

    <!-- Status badges -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        StatusBadge — Halal &amp; BPOM (CR-021)
      </h2>
      <div class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-6">
        <div class="flex flex-col gap-2">
          <p class="type-label text-muted-foreground">
            Halal · English (badge)
          </p>
          <div class="flex flex-wrap gap-2">
            <StatusBadge
              v-for="s in halalStatuses"
              :key="`he-${s}`"
              kind="halal"
              :status="s"
              locale="en"
            />
          </div>
        </div>
        <div class="flex flex-col gap-2">
          <p class="type-label text-muted-foreground">
            Halal · Indonesia
          </p>
          <div class="flex flex-wrap gap-2">
            <StatusBadge
              v-for="s in halalStatuses"
              :key="`hi-${s}`"
              kind="halal"
              :status="s"
              locale="id"
            />
          </div>
        </div>
        <div class="flex flex-col gap-2">
          <p class="type-label text-muted-foreground">
            BPOM · English + detailed
          </p>
          <div class="flex flex-wrap gap-2">
            <StatusBadge
              v-for="s in bpomStatuses"
              :key="`be-${s}`"
              kind="bpom"
              :status="s"
              locale="en"
            />
            <StatusBadge
              kind="bpom"
              status="verified"
              locale="id"
              detailed
            />
          </div>
        </div>
        <p class="type-caption text-subtle">
          Enum lama (haram/revoked/registered) tidak dipakai; status tak dikenal jatuh ke netral.
        </p>
      </div>
    </section>

    <!-- Flag chips -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        FlagChip — katalog backend + severity turunan UI (CR-022)
      </h2>
      <div class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-6">
        <div class="flex flex-wrap gap-2">
          <FlagChip
            v-for="flag in flagCatalog"
            :key="flag"
            :flag="flag"
          />
          <FlagChip flag="future_unknown_flag" />
        </div>
        <p class="type-caption text-muted-foreground">
          Merah = kelas konservatif (formaldehyde/paraben/MI-MCI), kuning = flag/family dikenal
          (termasuk kondisional), netral = string tak dikenal. <code>families=[]</code> +
          <code>family_source=unknown</code> adalah abstain — tidak dirender sebagai chip hijau “aman”.
        </p>
      </div>
    </section>

    <!-- Brand & avatar -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        BrandLogo &amp; Avatar
      </h2>
      <div class="flex flex-wrap items-center gap-8 rounded-lg border border-line-soft bg-surface p-6">
        <div class="flex items-end gap-4">
          <BrandLogo size="sm" />
          <BrandLogo size="md" />
          <BrandLogo size="lg" />
        </div>
        <div class="flex items-center gap-3">
          <Avatar
            name="Nadia Putri"
            size="sm"
          />
          <Avatar
            name="Nadia Putri"
            size="md"
          />
          <Avatar
            name="AReal Admin"
            size="lg"
          />
          <Avatar
            :src="avatarSample"
            alt="Sample"
            size="md"
          />
        </div>
      </div>
    </section>

    <!-- States -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        EmptyState, ErrorState &amp; Skeleton
      </h2>
      <div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
        <div class="rounded-lg border border-line-soft bg-surface">
          <EmptyState
            :icon="FileText"
            title="No library items yet"
            description="Hasil scan dan riwayat chat akan muncul di sini setelah Anda memeriksa produk pertama."
          >
            <template #action>
              <Button
                variant="outline"
                @click="toast.info('Library akan terhubung ke GET /checks (Fase 4e)')"
              >
                Learn more
              </Button>
            </template>
          </EmptyState>
        </div>

        <ErrorState
          v-if="showError"
          message="Kami tidak dapat memuat riwayat. Silakan coba lagi."
          request-id="8f2c91ab-demo-request"
          :retrying="retrying"
          @retry="retryError"
        />
        <div
          v-else
          class="flex flex-col items-center justify-center gap-3 rounded-lg border border-success/30 bg-success-soft p-6 text-center"
        >
          <p class="type-body font-semibold text-success">
            Retry berhasil (demo).
          </p>
          <Button
            variant="ghost"
            @click="showError = true"
          >
            Reset error demo
          </Button>
        </div>

        <div class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-6 tablet:col-span-2">
          <p class="type-label text-ink-deep">
            Skeleton
          </p>
          <div class="flex items-center gap-3">
            <Skeleton class="size-10 rounded-pill" />
            <div class="flex flex-1 flex-col gap-2">
              <Skeleton class="h-3.5 w-1/3" />
              <Skeleton class="h-3 w-2/3" />
            </div>
          </div>
          <Skeleton class="h-20 w-full" />
        </div>
      </div>
    </section>

    <!-- Overlays & toast -->
    <section class="flex flex-col gap-4">
      <h2 class="type-h2 text-ink-deep">
        Dialog, Sheet &amp; Toast
      </h2>
      <div class="flex flex-wrap items-center gap-3 rounded-lg border border-line-soft bg-surface p-6">
        <Dialog v-model:open="dialogOpen">
          <DialogTrigger as-child>
            <Button>Open Dialog</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Save product note?</DialogTitle>
              <DialogDescription>
                Pratinjau Dialog berbasis reka-ui dengan fokus-trap, Esc, dan overlay token.
              </DialogDescription>
            </DialogHeader>
            <div class="flex flex-col gap-3">
              <Input model-value="Wardah Sunscreen SPF 50" />
              <Textarea
                :rows="3"
                placeholder="Catatan…"
              />
              <div class="flex min-h-11 items-center gap-3">
                <Checkbox
                  id="dlg-confirm"
                  v-model="agree"
                />
                <label
                  for="dlg-confirm"
                  class="type-body text-ink"
                >Tandai untuk ditinjau</label>
              </div>
            </div>
            <DialogFooter>
              <DialogClose as-child>
                <Button variant="ghost">
                  Cancel
                </Button>
              </DialogClose>
              <Button
                :loading="saving"
                @click="saveDialog"
              >
                Save
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Sheet v-model:open="sheetBottom">
          <SheetTrigger as-child>
            <Button variant="outline">
              Bottom Sheet
            </Button>
          </SheetTrigger>
          <SheetContent side="bottom">
            <SheetHeader>
              <SheetTitle>Attach to chat</SheetTitle>
              <SheetDescription>Pilih sumber lampiran (pratinjau Fase 3).</SheetDescription>
            </SheetHeader>
            <div class="flex flex-col gap-2">
              <button
                type="button"
                class="flex min-h-11 w-full items-center gap-3 rounded-md border border-line px-4 text-left transition-colors hover:bg-tint"
                @click="sheetBottom = false; toast.success('Photos dipilih (demo)')"
              >
                <ImageIcon
                  class="size-5 text-primary"
                  aria-hidden="true"
                />
                <span class="type-body text-ink">Photos</span>
                <ChevronRight
                  class="ml-auto size-4 text-subtle"
                  aria-hidden="true"
                />
              </button>
              <button
                type="button"
                class="flex min-h-11 w-full items-center gap-3 rounded-md border border-line px-4 text-left transition-colors hover:bg-tint"
                @click="sheetBottom = false; toast.success('OCR Camera dipilih (demo)')"
              >
                <Camera
                  class="size-5 text-primary"
                  aria-hidden="true"
                />
                <span class="type-body text-ink">OCR Camera</span>
                <ChevronRight
                  class="ml-auto size-4 text-subtle"
                  aria-hidden="true"
                />
              </button>
            </div>
          </SheetContent>
        </Sheet>

        <Sheet v-model:open="sheetRight">
          <SheetTrigger as-child>
            <Button variant="outline">
              Right Sheet
            </Button>
          </SheetTrigger>
          <SheetContent side="right">
            <SheetHeader>
              <SheetTitle>Report detail</SheetTitle>
              <SheetDescription>Panel kanan untuk detail admin (pola 03 §5.3).</SheetDescription>
            </SheetHeader>
            <div class="flex flex-col gap-3">
              <div class="rounded-md bg-tint p-4">
                <p class="type-label text-ink-deep">
                  RPT-2041 · Terbuka
                </p>
                <p class="mt-1 type-body text-muted-foreground">
                  Hasil pindai berhenti di 80%.
                </p>
              </div>
              <Button
                variant="outline"
                @click="toast.info('Edit laporan (Fase 5e)')"
              >
                <Pencil /> Edit report
              </Button>
            </div>
          </SheetContent>
        </Sheet>

        <Button
          variant="ghost"
          @click="toast.success('History synced', { description: 'Guest claim selesai (demo).' })"
        >
          Toast success
        </Button>
        <Button
          variant="outline-danger"
          @click="toast.error('Sync failed', { description: 'Request ID demo-5678' })"
        >
          Toast error
        </Button>
        <Button
          variant="outline"
          @click="toast.info('Heads up')"
        >
          Toast info
        </Button>
      </div>
    </section>
  </main>
</template>
