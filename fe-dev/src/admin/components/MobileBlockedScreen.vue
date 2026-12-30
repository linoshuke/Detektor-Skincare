<script setup lang="ts">
/**
 * Layar blokir admin untuk ponsel (01 §5).
 * Ditampilkan AdminLayout secara reaktif ketika viewport < 744 ATAU sisi
 * terpendek layar perangkat < 744 (ponsel landscape tetap diblokir).
 * Komponen ini tidak mengambil data admin; hanya menawarkan jalan keluar.
 */
import { Monitor } from 'lucide-vue-next'

defineEmits<{
  exit: []
}>()
</script>

<template>
  <section
    data-admin-blocked
    role="alert"
    aria-live="assertive"
    class="flex min-h-dvh items-center justify-center bg-bg-admin px-4 py-8"
  >
    <div
      class="flex w-full max-w-md flex-col items-center gap-5 rounded-lg border border-line-soft bg-surface p-6 text-center tablet:p-8"
    >
      <span
        class="flex size-16 items-center justify-center rounded-pill bg-tint text-primary"
        aria-hidden="true"
      >
        <Monitor
          :size="32"
          :stroke-width="1.8"
        />
      </span>

      <div class="flex flex-col gap-2">
        <h1 class="type-h2 text-ink-deep">
          Panel Admin hanya tersedia di iPad dan Desktop
        </h1>
        <p class="type-body text-muted-foreground">
          Tampilan admin membutuhkan layar dengan lebar minimal 744px. Buka di iPad,
          tablet, atau komputer untuk melanjutkan.
        </p>
      </div>

      <button
        type="button"
        class="type-button inline-flex h-12 w-full items-center justify-center rounded-control bg-primary px-8 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong focus-visible:outline-primary"
        @click="$emit('exit')"
      >
        Keluar
      </button>
    </div>
  </section>
</template>
