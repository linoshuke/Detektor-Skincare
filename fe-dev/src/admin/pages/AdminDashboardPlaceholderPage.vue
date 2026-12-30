<script setup lang="ts">
/**
 * Placeholder anak rute /admin — membuktikan layout + guard + lazy route.
 * Dashboard diagnostik LLM/user dan KPI dibangun Fase 5a/5b.
 */
import { useAuthStore } from '@/shared/stores/auth'

const auth = useAuthStore()
</script>

<template>
  <div class="min-h-dvh bg-bg-admin p-4 tablet:p-6 desktop:p-8">
    <div class="mx-auto flex max-w-5xl flex-col gap-4">
      <header class="flex flex-col gap-1">
        <p class="type-badge text-primary">
          ADMIN CONSOLE · FASE 5A/5B
        </p>
        <h1 class="type-h1 text-ink-deep">
          Dashboard Admin
        </h1>
        <p class="type-body text-muted-foreground">
          Shell sidebar/header, KPI, grafik, dan diagnostik LLM &amp; pengguna dibangun
          pada Fase 5. Konten ini hanya placeholder untuk verifikasi guard Fase 2.
        </p>
      </header>

      <section
        class="flex flex-col gap-2 rounded-lg border border-line-soft bg-surface p-6"
      >
        <h2 class="type-title text-ink-deep">
          Sesi admin aktif
        </h2>
        <p class="type-body text-muted-foreground">
          UID: <code class="nums-tabular">{{ auth.userUid ?? '—' }}</code>
        </p>
        <p class="type-body text-muted-foreground">
          Email: <code>{{ auth.userEmail ?? '—' }}</code>
        </p>
        <p class="type-body">
          <span
            class="inline-flex items-center rounded-pill bg-success-soft px-3 py-1 type-badge text-success"
          >
            is_admin = {{ String(auth.isAdmin) }}
          </span>
        </p>
      </section>
    </div>
  </div>
</template>
