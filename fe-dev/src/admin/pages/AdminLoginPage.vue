<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlertCircle, LogIn, Mail } from 'lucide-vue-next'

import BrandLogo from '@/shared/components/BrandLogo.vue'
import Button from '@/shared/ui/button/Button.vue'
import Input from '@/shared/ui/input/Input.vue'
import { toast } from '@/shared/components/toast'
import { loadAuthService } from '@/shared/auth'
import { useAuthStore } from '@/shared/stores/auth'
import { ROUTE_NAMES } from '@/app/router/guards'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const email = ref('')
const password = ref('')
const rememberDevice = ref(false)
const loading = ref(false)
const resetLoading = ref(false)
const formError = ref<string | null>(null)

const idleNotice = computed(() => route.query.reason === 'idle')
const redirectTarget = computed(() => {
  const candidate = route.query.redirect
  if (typeof candidate === 'string' && candidate.startsWith('/admin') && !candidate.startsWith('//')) {
    return candidate
  }
  return { name: ROUTE_NAMES.adminDashboard }
})

async function onSubmit(): Promise<void> {
  if (loading.value) return
  formError.value = null
  const normalizedEmail = email.value.trim()
  if (!normalizedEmail || !password.value) {
    formError.value = 'Email dan kata sandi wajib diisi.'
    return
  }

  loading.value = true
  try {
    const me = await auth.loginWithEmail(normalizedEmail, password.value)
    if (!me) {
      formError.value = auth.error ?? 'Gagal masuk. Periksa email dan kata sandi Anda.'
      return
    }
    // Simpan preferensi "ingat perangkat ini" secara lokal (UI-only; sesi tetap dikelola Firebase).
    try {
      window.localStorage.setItem('areal:admin-remember-device', rememberDevice.value ? '1' : '0')
    } catch {
      // Abaikan kegagalan storage; tidak memblokir login.
    }

    if (!auth.isAdmin) {
      formError.value =
        'Akun ini tidak memiliki akses admin. Gunakan akun dengan klaim admin.'
      await auth.logout()
      return
    }

    toast.success('Berhasil masuk ke Admin Console')
    await router.replace(redirectTarget.value)
  } catch (error) {
    formError.value = error instanceof Error ? error.message : 'Gagal masuk.'
  } finally {
    loading.value = false
  }
}

async function onForgotPassword(): Promise<void> {
  formError.value = null
  const normalizedEmail = email.value.trim()
  if (!normalizedEmail) {
    formError.value = 'Masukkan email terlebih dahulu untuk reset kata sandi.'
    return
  }
  resetLoading.value = true
  try {
    const service = await loadAuthService()
    await service.sendPasswordResetEmail(normalizedEmail)
    toast.success('Email reset kata sandi dikirim', {
      description: 'Periksa kotak masuk email Anda.',
    })
  } catch (error) {
    formError.value =
      error instanceof Error ? error.message : 'Gagal mengirim email reset kata sandi.'
  } finally {
    resetLoading.value = false
  }
}

try {
  rememberDevice.value = window.localStorage.getItem('areal:admin-remember-device') === '1'
} catch {
  rememberDevice.value = false
}
</script>

<template>
  <div
    data-area="admin"
    class="min-h-dvh bg-bg-admin"
  >
    <div class="grid min-h-dvh desktop:grid-cols-[minmax(0,640px)_1fr]">
      <!-- Panel brand -->
      <section
        class="relative hidden overflow-hidden px-10 py-12 text-surface desktop:flex desktop:flex-col desktop:justify-between"
        :style="{ backgroundImage: 'var(--grad-admin)' }"
      >
        <div class="flex flex-col gap-8">
          <BrandLogo
            size="md"
            tone="light"
          />
          <div class="max-w-md">
            <p class="type-badge text-surface/80">
              ADMIN CONSOLE
            </p>
            <h1 class="mt-3 type-display text-surface">
              AReal: Skincare Detector
            </h1>
            <p class="mt-4 type-reading text-surface/85">
              Kelola diagnostik sistem dan pantau pengguna dengan akses admin yang aman.
            </p>
          </div>
        </div>

        <div class="max-w-md rounded-lg border border-surface/15 bg-surface/10 p-5 backdrop-blur-sm">
          <p class="type-label text-surface/90">
            Akses terbatas
          </p>
          <p class="mt-2 type-body text-surface/80">
            Panel ini hanya untuk admin terverifikasi. Sesi admin berakhir otomatis setelah 30 menit tidak aktif.
          </p>
        </div>
      </section>

      <!-- Form -->
      <section class="flex items-center justify-center px-4 py-8 tablet:px-8 desktop:px-12">
        <div class="w-full max-w-[480px]">
          <div class="mb-8 flex flex-col gap-4 desktop:hidden">
            <BrandLogo
              size="md"
              class="self-start"
            />
            <div
              class="rounded-lg px-5 py-5 text-surface"
              :style="{ backgroundImage: 'var(--grad-admin)' }"
            >
              <p class="type-badge text-surface/80">
                ADMIN CONSOLE
              </p>
              <h1 class="mt-2 type-h1 text-surface">
                AReal: Skincare Detector
              </h1>
              <p class="mt-2 type-body text-surface/85">
                Masuk untuk mengelola panel admin.
              </p>
            </div>
          </div>

          <div class="rounded-lg border border-line-soft bg-surface p-6 tablet:p-8">
            <div class="flex flex-col gap-2">
              <p class="type-badge text-primary">
                MASUK ADMIN
              </p>
              <h2 class="type-h1 text-ink-deep">
                Selamat datang kembali
              </h2>
              <p class="type-body text-muted-foreground">
                Gunakan email dan kata sandi akun admin Anda.
              </p>
            </div>

            <div
              v-if="idleNotice"
              class="mt-5 flex items-start gap-3 rounded-md border border-warning/20 bg-warning-soft px-4 py-3 text-warning"
              role="status"
            >
              <AlertCircle
                class="mt-0.5 size-4 shrink-0"
                aria-hidden="true"
              />
              <p class="type-label">
                Sesi Anda berakhir karena tidak ada aktivitas selama 30 menit. Silakan masuk kembali.
              </p>
            </div>

            <div
              v-if="formError"
              class="mt-5 flex items-start gap-3 rounded-md border border-danger/20 bg-danger-soft px-4 py-3 text-danger"
              role="alert"
            >
              <AlertCircle
                class="mt-0.5 size-4 shrink-0"
                aria-hidden="true"
              />
              <p class="type-label">
                {{ formError }}
              </p>
            </div>

            <form
              class="mt-6 flex flex-col gap-4"
              @submit.prevent="onSubmit"
            >
              <div class="flex flex-col gap-2">
                <label
                  for="admin-email"
                  class="type-label text-ink-deep"
                >Email</label>
                <Input
                  id="admin-email"
                  v-model="email"
                  type="email"
                  name="email"
                  autocomplete="username"
                  placeholder="nama@perusahaan.com"
                  :disabled="loading"
                />
              </div>

              <div class="flex flex-col gap-2">
                <label
                  for="admin-password"
                  class="type-label text-ink-deep"
                >Kata sandi</label>
                <Input
                  id="admin-password"
                  v-model="password"
                  type="password"
                  name="password"
                  autocomplete="current-password"
                  placeholder="Masukkan kata sandi"
                  :disabled="loading"
                />
              </div>

              <div class="flex flex-wrap items-center justify-between gap-3">
                <label class="inline-flex min-h-11 cursor-pointer items-center gap-2 type-body text-ink">
                  <input
                    v-model="rememberDevice"
                    type="checkbox"
                    class="size-5 rounded-sm border-line text-primary accent-[var(--primary)]"
                    :disabled="loading"
                  >
                  <span>Ingat perangkat ini</span>
                </label>

                <button
                  type="button"
                  class="inline-flex min-h-11 items-center rounded-md px-1 type-label text-primary underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50"
                  :disabled="resetLoading || loading"
                  @click="onForgotPassword"
                >
                  <Mail
                    class="mr-1.5 size-4"
                    aria-hidden="true"
                  />
                  {{ resetLoading ? 'Mengirim...' : 'Lupa kata sandi?' }}
                </button>
              </div>

              <Button
                type="submit"
                size="lg"
                block
                :loading="loading"
                :disabled="loading || resetLoading"
              >
                <LogIn
                  v-if="!loading"
                  class="size-[18px]"
                  aria-hidden="true"
                />
                Masuk
              </Button>
            </form>

            <p class="mt-6 type-caption leading-5 text-muted-foreground">
              Dengan masuk, Anda mengonfirmasi bahwa Anda adalah admin yang berwenang. Aktivitas dapat dicatat untuk keamanan.
            </p>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
