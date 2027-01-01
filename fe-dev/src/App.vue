<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { RouterView, useRouter } from 'vue-router'
import EnvironmentNotice from '@/shared/components/EnvironmentNotice.vue'
import BootScreen from '@/app/components/BootScreen.vue'
import { Sonner } from '@/shared/ui/sonner'
import { useAuthStore } from '@/shared/stores/auth'
import { onRemoteLogout } from '@/shared/auth/crossTab'

const auth = useAuthStore()
const router = useRouter()

let stopRemoteLogout: (() => void) | null = null

onMounted(() => {
  // Inisialisasi idempoten; guard juga menunggu promise yang sama.
  void auth.initialize()

  // CR-017: logout di tab lain meluruhkan sesi tab ini dan mengarah ke login area.
  stopRemoteLogout = onRemoteLogout(() => {
    auth.handleRemoteLogout()
    const current = router.currentRoute.value
    if (current.meta.area === 'admin') {
      void router.replace({ name: 'admin-login' })
    } else if (current.meta.area === 'user' && current.meta.public !== true) {
      void router.replace({ name: 'welcome' })
    }
  })
})

onBeforeUnmount(() => {
  stopRemoteLogout?.()
  stopRemoteLogout = null
})
</script>

<template>
  <div class="flex h-dvh flex-col overflow-y-auto">
    <!-- Banner DEV AUTH / DEMO (CR-027); tidak boleh dihapus sampai mode produksi normal. -->
    <EnvironmentNotice class="shrink-0" />

    <!-- Tahan render rute sampai sesi selesai dipulihkan (cegah kilasan halaman salah). -->
    <BootScreen v-if="auth.initializing" />
    <RouterView v-else />
  </div>

  <!-- Toast global bertoken (Fase 3). -->
  <Sonner position="top-center" />
</template>
