<script setup lang="ts">
/**
 * Placeholder sementara untuk rute yang halaman finalnya dibangun Fase 4/5.
 * Judul/isi diambil dari route.meta agar satu komponen bisa dipakai banyak rute.
 */
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { Construction } from 'lucide-vue-next'

const route = useRoute()
const title = computed(
  () => route.meta.placeholderTitle ?? route.meta.title ?? 'Dalam pengembangan',
)
const body = computed(
  () =>
    route.meta.placeholderBody ??
    'Halaman ini adalah placeholder Fase 2; implementasi final menyusul pada fase berikutnya.',
)
const area = computed<'user' | 'admin'>(() =>
  route.meta.area === 'admin' ? 'admin' : 'user',
)
</script>

<template>
  <main
    :data-area="area"
    class="flex min-h-dvh items-center justify-center bg-bg px-4 py-10"
    :class="area === 'admin' ? 'bg-bg-admin' : 'bg-bg'"
  >
    <section
      class="flex w-full max-w-lg flex-col gap-5 rounded-lg border border-line-soft bg-surface p-6 tablet:p-8"
    >
      <span
        class="flex size-12 items-center justify-center rounded-md bg-tint text-primary"
        aria-hidden="true"
      >
        <Construction
          :size="24"
          :stroke-width="1.8"
        />
      </span>

      <div class="flex flex-col gap-2">
        <p class="type-badge text-primary">
          FASE 2 · GUARD AKTIF
        </p>
        <h1 class="type-h2 text-ink-deep">
          {{ title }}
        </h1>
        <p class="type-body text-muted-foreground">
          {{ body }}
        </p>
      </div>

      <div class="flex flex-wrap gap-3">
        <RouterLink
          to="/foundation"
          class="type-button inline-flex h-11 items-center justify-center rounded-control border border-line bg-surface px-5 text-ink-deep transition-colors duration-150 hover:bg-tint focus-visible:outline-primary"
        >
          Lihat token Fase 1
        </RouterLink>
        <RouterLink
          to="/"
          class="type-button inline-flex h-11 items-center justify-center rounded-control bg-primary px-5 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong focus-visible:outline-primary"
        >
          Beranda
        </RouterLink>
      </div>
    </section>
  </main>
</template>
