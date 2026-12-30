<script setup lang="ts">
/**
 * FoundationPreviewPage — halaman contoh Fase 1 (F-01).
 *
 * Menampilkan seluruh token (warna, tipografi, spasi, radius, shadow,
 * breakpoint, ukuran layout) dan status env + konektivitas API.
 * Halaman ini SEMENTARA: rute `/` akan dipakai beranda chat pada Fase 4c.
 * Seluruh warna di halaman ini memakai token (var(--...) / utility token);
 * tidak ada nilai hex yang ditulis di komponen.
 */
import { ref } from 'vue'
import {
  Palette,
  Type,
  Ruler,
  Layers,
  ShieldCheck,
  Smartphone,
  Tablet,
  Monitor,
  LoaderCircle,
  Check,
  TriangleAlert,
} from 'lucide-vue-next'
import logoUrl from '@/assets/Logo.svg'
import {
  apiBaseUrl,
  authMode,
  environmentNotice,
  firebaseConfig,
  useMockData,
} from '@/shared/lib/env'
import { ApiError, apiFetch } from '@/shared/services/api'

interface ColorToken {
  token: string
  name: string
  utility: string
}

const brandColors: ColorToken[] = [
  { token: '--primary', name: 'primary', utility: 'bg-primary' },
  { token: '--primary-strong', name: 'primary-strong', utility: 'bg-primary-strong' },
  { token: '--brand-accent', name: 'brand-accent', utility: 'bg-brand-accent' },
  { token: '--coral', name: 'coral', utility: 'bg-coral' },
  { token: '--ink', name: 'ink', utility: 'bg-ink' },
  { token: '--ink-deep', name: 'ink-deep', utility: 'bg-ink-deep' },
  { token: '--text-muted', name: 'text-muted', utility: 'bg-muted-foreground' },
  { token: '--text-muted-strong', name: 'text-muted-strong', utility: 'bg-muted-strong' },
  { token: '--subtle', name: 'subtle', utility: 'bg-subtle' },
  { token: '--line', name: 'line', utility: 'bg-line' },
  { token: '--line-soft', name: 'line-soft', utility: 'bg-line-soft' },
  { token: '--bg', name: 'bg', utility: 'bg-bg' },
  { token: '--bg-admin', name: 'bg-admin', utility: 'bg-bg-admin' },
  { token: '--surface', name: 'surface', utility: 'bg-surface' },
  { token: '--tint', name: 'tint', utility: 'bg-tint' },
  { token: '--tint-strong', name: 'tint-strong', utility: 'bg-tint-strong' },
]

interface StatusToken {
  name: string
  tokenBg: string
  tokenFg: string
  example: string
}

const statusColors: StatusToken[] = [
  { name: 'success', tokenBg: '--success-bg', tokenFg: '--success-text', example: 'verified · ok' },
  { name: 'danger', tokenBg: '--danger-bg', tokenFg: '--danger-text', example: 'expired · high risk' },
  { name: 'warning', tokenBg: '--warning-bg', tokenFg: '--warning-text', example: 'unknown · needs review' },
  { name: 'neutral', tokenBg: '--neutral-bg', tokenFg: '--neutral-text', example: 'no data · abstain' },
]

const gradients = [
  { name: 'grad-soft', token: '--grad-soft', usage: 'Scan card · opener' },
  { name: 'grad-admin', token: '--grad-admin', usage: 'Admin login panel' },
  { name: 'grad-brand', token: '--grad-brand', usage: 'Brand (menunggu inspeksi node 24-8)' },
]

interface TypeToken {
  cls: string
  name: string
  spec: string
  sample: string
}

const typeScale: TypeToken[] = [
  { cls: 'type-display', name: 'display', spec: '700 · 28/36 → 36/44', sample: 'Skincare, clearly explained' },
  { cls: 'type-h1', name: 'h1', spec: '700 · 24/32 → 28/36', sample: 'Ingredients to watch' },
  { cls: 'type-h2', name: 'h2', spec: '700 · 20/28 → 22/30', sample: 'Hasil analisis produk' },
  { cls: 'type-h3', name: 'h3', spec: '700 · 18/26', sample: 'Fragrance (Parfum)' },
  { cls: 'type-title', name: 'title', spec: '700 · 14/20', sample: 'Judul kartu / modal' },
  { cls: 'type-reading', name: 'reading', spec: '400 · 15/24 → 16/26', sample: 'This product is a cosmetic, not medical advice.' },
  { cls: 'type-body', name: 'body', spec: '400 · 14/20', sample: 'Body text untuk seluruh antarmuka.' },
  { cls: 'type-button', name: 'button', spec: '600 · 14/20', sample: 'Continue' },
  { cls: 'type-label', name: 'label', spec: '600 · 13/18', sample: 'PRODUCT NAME' },
  { cls: 'type-caption', name: 'caption', spec: '400 · 12/16', sample: 'Caption dan metadata kecil.' },
  { cls: 'type-badge', name: 'badge', spec: '700 · 11/14', sample: 'VERIFIED' },
  { cls: 'type-stat', name: 'stat', spec: '700 · 28/36 → 32/40', sample: '10/10' },
]

const spacingScale = [
  { token: '--space-1', px: 4 },
  { token: '--space-2', px: 8 },
  { token: '--space-3', px: 12 },
  { token: '--space-4', px: 16 },
  { token: '--space-6', px: 24 },
  { token: '--space-8', px: 32 },
  { token: '--space-12', px: 48 },
]

const radii = [
  { token: '--radius-sm', name: 'sm · 6' },
  { token: '--radius-md', name: 'md · 12' },
  { token: '--radius-lg', name: 'lg · 16' },
  { token: '--radius-pill', name: 'pill · 9999' },
]

const layoutTokens = [
  '--header-h-mobile',
  '--header-h',
  '--rail-w',
  '--sidebar-user-w',
  '--sidebar-admin-w',
  '--insight-w',
  '--content-tablet',
  '--content-desktop',
  '--modal-w',
  '--flag-chip-h',
  '--control-h',
  '--control-h-lg',
  '--scan-frame-guide',
  '--scan-shutter',
  '--scan-toggle-w',
]

const envRows = [
  { key: 'VITE_AUTH_MODE', value: authMode },
  { key: 'VITE_USE_MOCK_DATA', value: String(useMockData) },
  { key: 'VITE_API_BASE_URL', value: apiBaseUrl },
  {
    key: 'firebaseConfig',
    value: firebaseConfig ? 'configured (nilai asli/emulator)' : 'null — dev auth Jalur A (CR-028)',
  },
  { key: 'environmentNotice', value: environmentNotice ?? '— (mode produksi normal)' },
]

type HealthState = 'idle' | 'loading' | 'ok' | 'error'
const health = ref<{ state: HealthState; detail: string }>({ state: 'idle', detail: '' })

async function checkHealth(): Promise<void> {
  health.value = { state: 'loading', detail: '' }
  try {
    const data = await apiFetch<{ status?: string } | null>('/healthz')
    health.value = {
      state: 'ok',
      detail: data && typeof data === 'object' ? JSON.stringify(data) : '200 OK',
    }
  } catch (error) {
    const detail =
      error instanceof ApiError
        ? `${error.status} ${error.message}`
        : error instanceof Error
          ? error.message
          : String(error)
    health.value = { state: 'error', detail }
  }
}
</script>

<template>
  <main class="page-container flex flex-col gap-8 py-8 tablet:py-12">
    <!-- Hero -->
    <section
      class="flex flex-col gap-6 rounded-lg border border-line-soft p-6 tablet:p-8"
      :style="{ backgroundImage: 'var(--grad-soft)' }"
    >
      <img
        :src="logoUrl"
        alt="AReal: Skincare Detector"
        class="h-10 w-auto tablet:h-12"
      >
      <div class="flex flex-col gap-3">
        <p class="type-badge text-primary">
          FASE 1 · F-01 · FOUNDATION
        </p>
        <h1 class="type-display text-ink-deep">
          Tokens, fondasi &amp; struktur folder
        </h1>
        <p class="type-reading max-w-[var(--content-tablet)] text-muted-strong">
          Halaman contoh ini memverifikasi design tokens, tipografi, breakpoint, env,
          dan koneksi API. Halaman sementara; beranda chat menggantikannya pada Fase 4c.
        </p>
      </div>
      <ul class="flex flex-wrap gap-2">
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          Vue 3 + Vite 8
        </li>
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          Tailwind CSS v4
        </li>
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          vue-router 5
        </li>
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          Pinia 4
        </li>
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          Firebase SDK siap (Fase 2)
        </li>
        <li class="rounded-pill border border-line bg-surface px-3 py-1 type-caption text-ink-deep">
          shadcn-vue siap (Fase 3)
        </li>
      </ul>
    </section>

    <!-- Breakpoint indicator -->
    <section
      aria-label="Indikator breakpoint"
      class="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg border border-line-soft bg-surface p-4"
    >
      <span class="inline-flex items-center gap-2 type-label text-ink-deep tablet:hidden">
        <Smartphone
          :size="18"
          class="text-primary"
          aria-hidden="true"
        />
        mobile &lt; 744px
      </span>
      <span class="hidden items-center gap-2 type-label text-ink-deep tablet:inline-flex desktop:hidden">
        <Tablet
          :size="18"
          class="text-primary"
          aria-hidden="true"
        />
        tablet 744–1279px
      </span>
      <span class="hidden items-center gap-2 type-label text-ink-deep desktop:inline-flex">
        <Monitor
          :size="18"
          class="text-primary"
          aria-hidden="true"
        />
        desktop ≥ 1280px
      </span>
      <span class="type-caption text-muted-foreground">Indikator murni CSS — ubah lebar jendela untuk menguji.</span>
    </section>

    <!-- Environment & API -->
    <section class="flex flex-col gap-4">
      <header class="flex items-center gap-3">
        <ShieldCheck
          :size="24"
          class="shrink-0 text-primary"
          aria-hidden="true"
        />
        <div class="flex flex-col gap-1">
          <h2 class="type-h2 text-ink-deep">
            Environment &amp; API
          </h2>
          <p class="type-caption text-muted-foreground">
            Kontrak CR-027/CR-028; env tervalidasi saat modul dimuat.
          </p>
        </div>
      </header>

      <dl class="grid grid-cols-1 gap-3 tablet:grid-cols-2">
        <div
          v-for="row in envRows"
          :key="row.key"
          class="flex flex-col gap-1 rounded-md bg-neutral-soft p-3"
        >
          <dt class="type-caption text-muted-foreground">
            {{ row.key }}
          </dt>
          <dd class="type-body nums-tabular break-all text-ink-deep">
            {{ row.value }}
          </dd>
        </div>
      </dl>

      <div class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-6">
        <div class="flex flex-wrap items-center gap-3">
          <button
            type="button"
            class="type-button inline-flex items-center justify-center gap-2 rounded-control bg-primary px-6 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
            :style="{ height: 'var(--control-h)' }"
            :disabled="health.state === 'loading'"
            @click="checkHealth"
          >
            <LoaderCircle
              v-if="health.state === 'loading'"
              :size="18"
              class="animate-spin"
              aria-hidden="true"
            />
            <Check
              v-else-if="health.state === 'ok'"
              :size="18"
              aria-hidden="true"
            />
            <TriangleAlert
              v-else-if="health.state === 'error'"
              :size="18"
              aria-hidden="true"
            />
            {{ health.state === 'loading' ? 'Memeriksa…' : 'Uji GET /healthz' }}
          </button>
          <span class="type-caption text-muted-foreground">
            Memakai apiFetch + Bearer dev token (Jalur A). Backend di 127.0.0.1:8000.
          </span>
        </div>
        <p
          v-if="health.state === 'ok'"
          role="status"
          class="type-caption break-all rounded-md bg-success-soft p-3 text-success"
        >
          Backend merespons: {{ health.detail }}
        </p>
        <p
          v-else-if="health.state === 'error'"
          role="alert"
          class="type-caption break-all rounded-md bg-danger-soft p-3 text-danger"
        >
          Gagal terhubung: {{ health.detail }}. Jalankan backend sesuai catatan LOG-007.
        </p>
      </div>
    </section>

    <!-- Colors -->
    <section class="flex flex-col gap-4">
      <header class="flex items-center gap-3">
        <Palette
          :size="24"
          class="shrink-0 text-primary"
          aria-hidden="true"
        />
        <div class="flex flex-col gap-1">
          <h2 class="type-h2 text-ink-deep">
            Warna
          </h2>
          <p class="type-caption text-muted-foreground">
            16 token dasar dari design-tokens.json + 4 pasangan status (03 §2).
          </p>
        </div>
      </header>

      <div class="grid grid-cols-2 gap-4 tablet:grid-cols-4 desktop:grid-cols-8">
        <figure
          v-for="color in brandColors"
          :key="color.token"
          class="flex flex-col gap-2"
        >
          <div
            class="rounded-md border border-line-soft"
            :style="{ height: 'var(--header-h-mobile)', backgroundColor: `var(${color.token})` }"
          />
          <figcaption class="flex flex-col">
            <span class="type-caption text-ink-deep">{{ color.name }}</span>
            <code class="type-badge text-muted-foreground">{{ color.utility }}</code>
          </figcaption>
        </figure>
      </div>

      <div class="grid grid-cols-1 gap-4 tablet:grid-cols-2 desktop:grid-cols-4">
        <div
          v-for="status in statusColors"
          :key="status.name"
          class="flex flex-col gap-1 rounded-md p-4"
          :style="{ backgroundColor: `var(${status.tokenBg})`, color: `var(${status.tokenFg})` }"
        >
          <p class="type-label">
            {{ status.name }}
          </p>
          <p class="type-caption">
            {{ status.example }}
          </p>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 tablet:grid-cols-3">
        <figure
          v-for="gradient in gradients"
          :key="gradient.name"
          class="flex flex-col gap-2"
        >
          <div
            class="h-24 rounded-lg border border-line-soft"
            :style="{ backgroundImage: `var(${gradient.token})` }"
          />
          <figcaption class="flex flex-col">
            <code class="type-caption text-ink-deep">{{ gradient.name }}</code>
            <span class="type-caption text-muted-foreground">{{ gradient.usage }}</span>
          </figcaption>
        </figure>
      </div>
    </section>

    <!-- Typography -->
    <section class="flex flex-col gap-4">
      <header class="flex items-center gap-3">
        <Type
          :size="24"
          class="shrink-0 text-primary"
          aria-hidden="true"
        />
        <div class="flex flex-col gap-1">
          <h2 class="type-h2 text-ink-deep">
            Tipografi
          </h2>
          <p class="type-caption text-muted-foreground">
            Hanya Merriweather Sans (heading/bacaan) dan Inter (UI) — 03 §3.
          </p>
        </div>
      </header>

      <div class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-6">
        <div
          v-for="type in typeScale"
          :key="type.name"
          class="flex flex-col gap-1 border-b border-line-soft pb-4 last:border-b-0 last:pb-0 tablet:flex-row tablet:items-baseline tablet:gap-4"
        >
          <div class="tablet:w-44 tablet:shrink-0">
            <p class="type-label text-ink-deep">
              {{ type.name }}
            </p>
            <p class="type-caption nums-tabular text-muted-foreground">
              {{ type.spec }}
            </p>
          </div>
          <p
            :class="type.cls"
            class="text-ink"
          >
            {{ type.sample }}
          </p>
        </div>
      </div>
    </section>

    <!-- Spacing & layout tokens -->
    <section class="flex flex-col gap-4">
      <header class="flex items-center gap-3">
        <Ruler
          :size="24"
          class="shrink-0 text-primary"
          aria-hidden="true"
        />
        <div class="flex flex-col gap-1">
          <h2 class="type-h2 text-ink-deep">
            Spasi &amp; token layout
          </h2>
          <p class="type-caption text-muted-foreground">
            Tujuh langkah spasi 4/8/12/16/24/32/48; ukuran layout dari JSON.
          </p>
        </div>
      </header>

      <div class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-6">
        <div
          v-for="space in spacingScale"
          :key="space.token"
          class="flex items-center gap-4"
        >
          <code class="type-caption nums-tabular w-28 shrink-0 text-muted-foreground">
            {{ space.px }}px
          </code>
          <div
            class="h-3 rounded-sm bg-primary"
            :style="{ width: `var(${space.token})` }"
          />
          <code class="type-caption text-muted-foreground">{{ space.token }}</code>
        </div>

        <div class="mt-2 flex flex-col gap-2 border-t border-line-soft pt-4">
          <p class="type-label text-ink-deep">
            Ukuran layout &amp; scan
          </p>
          <ul class="flex flex-wrap gap-2">
            <li
              v-for="token in layoutTokens"
              :key="token"
            >
              <code class="rounded-sm bg-neutral-soft px-2 py-1 type-caption text-muted-strong">{{ token }}</code>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <!-- Radius, shape & elevation -->
    <section class="flex flex-col gap-4">
      <header class="flex items-center gap-3">
        <Layers
          :size="24"
          class="shrink-0 text-primary"
          aria-hidden="true"
        />
        <div class="flex flex-col gap-1">
          <h2 class="type-h2 text-ink-deep">
            Radius, bentuk &amp; elevasi
          </h2>
          <p class="type-caption text-muted-foreground">
            sm 6 · md 12 · lg 16 · pill; kontrol user pill, admin md via data-area.
          </p>
        </div>
      </header>

      <div class="grid grid-cols-2 gap-4 tablet:grid-cols-4">
        <div
          v-for="radius in radii"
          :key="radius.token"
          class="flex h-20 items-center justify-center border border-line bg-tint"
          :style="{ borderRadius: `var(${radius.token})` }"
        >
          <span class="type-caption text-muted-strong">{{ radius.name }}</span>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 tablet:grid-cols-2">
        <div class="flex flex-col items-start gap-4 rounded-lg border border-line-soft bg-surface p-6">
          <p class="type-label text-ink-deep">
            Area user — radius-control: pill
          </p>
          <button
            type="button"
            class="type-button rounded-control bg-primary px-6 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong"
            :style="{ height: 'var(--control-h)' }"
          >
            Pill control
          </button>
        </div>

        <div
          data-area="admin"
          class="flex flex-col items-start gap-4 rounded-lg border border-dashed border-line bg-surface p-6"
        >
          <p class="type-label text-ink-deep">
            data-area=&quot;admin&quot; — radius-control: md
          </p>
          <button
            type="button"
            class="type-button rounded-control bg-primary px-6 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong"
            :style="{ height: 'var(--control-h-lg)' }"
          >
            Admin control (48)
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-6 tablet:grid-cols-2">
        <div class="flex flex-col gap-2 rounded-lg bg-surface p-6 shadow-primary">
          <p class="type-label text-ink-deep">
            shadow-primary
          </p>
          <p class="type-caption text-muted-foreground">
            0 8px 24px rgb(15 125 116 / .30)
          </p>
        </div>
        <div class="flex flex-col gap-2 rounded-lg bg-surface p-6 shadow-glow-accent">
          <p class="type-label text-ink-deep">
            shadow-glow-accent
          </p>
          <p class="type-caption text-muted-foreground">
            0 0 12px rgb(92 224 207 / .70)
          </p>
        </div>
      </div>
    </section>

    <footer class="flex flex-col gap-1 border-t border-line-soft pt-6">
      <p class="type-caption text-muted-foreground">
        Sumber token: <code>fe-dev/src/style/design-tokens.json</code> dan
        <code>docs/fe-dev/03_DESIGN_SPEC.md</code> §2–§6 · dicatat di
        <code>05_BACKLOGS.md</code> LOG-008.
      </p>
      <p class="type-caption text-muted-foreground">
        Fase 1 / F-01 — fondasi, tokens, struktur. Tidak ada hex baru yang ditulis di komponen.
      </p>
    </footer>
  </main>
</template>
