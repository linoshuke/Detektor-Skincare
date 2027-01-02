<script setup lang="ts">
/**
 * /forbidden — pengguna terautentikasi tetapi bukan admin mencoba area admin.
 * Halaman final dapat diperkaya Fase 5; Fase 2 hanya menegakkan guard.
 */
import { RouterLink } from 'vue-router'
import { ShieldCheck } from 'lucide-vue-next'
</script>

<template>
  <main
    class="flex min-h-dvh items-center justify-center bg-bg px-4 py-10"
  >
    <section
      class="flex w-full max-w-md flex-col items-center gap-5 rounded-lg border border-line-soft bg-surface p-6 text-center tablet:p-8"
    >
      <span
        class="flex size-16 items-center justify-center rounded-pill bg-warning-soft text-warning"
        aria-hidden="true"
      >
        <ShieldCheck
          :size="32"
          :stroke-width="1.8"
        />
      </span>

      <div class="flex flex-col gap-2">
        <p class="type-badge text-warning">
          403 · FORBIDDEN
        </p>
        <h1 class="type-h2 text-ink-deep">
          Akses ditolak
        </h1>
        <p class="type-body text-muted-foreground">
          Anda tidak memiliki izin untuk membuka halaman admin. Jika ini kesalahan,
          masuk dengan akun admin yang terdaftar.
        </p>
      </div>

      <div class="flex w-full flex-col gap-3">
        <RouterLink
          to="/"
          class="type-button inline-flex h-12 items-center justify-center rounded-control bg-primary px-6 text-primary-foreground transition-colors duration-150 hover:bg-primary-strong focus-visible:outline-primary"
        >
          Kembali ke beranda
        </RouterLink>
        <RouterLink
          to="/admin/login"
          class="type-button inline-flex h-11 items-center justify-center rounded-control border-[1.5px] border-primary bg-transparent px-6 text-primary transition-colors duration-150 hover:bg-tint focus-visible:outline-primary"
        >
          Ke login admin
        </RouterLink>
      </div>
    </section>
  </main>
</template>
