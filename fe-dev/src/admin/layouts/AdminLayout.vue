<script setup lang="ts">
/**
 * Gerbang area admin (Fase 2):
 * - menandai `data-area="admin"` sehingga radius kontrol memakai md (03 §6);
 * - memblokir layar ponsel secara reaktif TANPA me-mount halaman admin anak
 *   (jadi tidak ada request data admin saat diblokir);
 * - memasang idle timeout 30 menit (CR-017).
 *
 * Sidebar/header/dashboard shell final dibangun Fase 5a; file ini sengaja
 * tipis. Saat Fase 5 menambah form, pertahankan state dengan keep-alive/
 * pemisahan gate agar input tidak hilang saat resize (02 §5).
 */
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import MobileBlockedScreen from '@/admin/components/MobileBlockedScreen.vue'
import { useScreenClass } from '@/shared/composables/useScreenClass'
import { ADMIN_IDLE_TIMEOUT_MS, useIdleTimeout } from '@/shared/composables/useIdleTimeout'
import { useAuthStore } from '@/shared/stores/auth'

const { isAdminScreenAllowed } = useScreenClass()
const auth = useAuthStore()
const router = useRouter()

const blocked = computed(() => !isAdminScreenAllowed.value)

useIdleTimeout(ADMIN_IDLE_TIMEOUT_MS, async () => {
  await auth.logout()
  await router.replace({ name: 'admin-login', query: { reason: 'idle' } })
})

async function exitBlocked(): Promise<void> {
  await auth.logout()
  await router.replace({ name: 'admin-login' })
}
</script>

<template>
  <div
    data-area="admin"
    class="min-h-dvh bg-bg-admin"
  >
    <MobileBlockedScreen
      v-if="blocked"
      @exit="exitBlocked"
    />
    <RouterView v-else />
  </div>
</template>
