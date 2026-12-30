<script setup lang="ts">
import { RouterView } from 'vue-router'
import { Toaster } from 'vue-sonner'
import EnvironmentNotice from '@/shared/components/EnvironmentNotice.vue'
</script>

<template>
  <!-- Banner DEV AUTH / DEMO (CR-027); tidak boleh dihapus sampai mode produksi normal. -->
  <EnvironmentNotice />
  <RouterView />
  <!-- Toast global; styling final mengikuti token pada Fase 3. -->
  <Toaster position="top-center" />
</template>
