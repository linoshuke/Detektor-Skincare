<script setup lang="ts">
/** Layar boot singkat saat sesi dipulihkan — mencegah kilasan halaman salah (02 §2). */
import { LoaderCircle } from 'lucide-vue-next'
import logoUrl from '@/assets/Logo.svg'
</script>

<template>
  <div
    class="flex min-h-dvh flex-col items-center justify-center gap-5 bg-bg px-6 text-center"
    role="status"
    aria-live="polite"
  >
    <img
      :src="logoUrl"
      alt="AReal: Skincare Detector"
      class="h-12 w-auto"
    >
    <LoaderCircle
      :size="28"
      class="animate-spin text-primary"
      aria-hidden="true"
    />
    <p class="type-body text-muted-foreground">
      Memuat sesi…
    </p>
  </div>
</template>
