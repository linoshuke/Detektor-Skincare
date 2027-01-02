<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Info } from 'lucide-vue-next'

import BrandLogo from '@/shared/components/BrandLogo.vue'
import Button from '@/shared/ui/button/Button.vue'
import { toast } from '@/shared/components/toast'
import { useAuthStore } from '@/shared/stores/auth'

import ConsentCard from '../components/ConsentCard.vue'
import ConsentDialog from '../components/ConsentDialog.vue'
import { useConsent } from '../composables/useConsent'
import googleG from '../assets/google-g.svg'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const { agreed, openModal } = useConsent()

const googleLoading = ref(false)
const guestLoading = ref(false)

function safeRedirect(): string {
  const candidate = route.query.redirect
  if (typeof candidate === 'string' && candidate.startsWith('/') && !candidate.startsWith('//')) {
    return candidate
  }
  return '/'
}

async function finishSignIn(): Promise<void> {
  await router.replace(safeRedirect())
}

async function onGoogle(): Promise<void> {
  if (!agreed.value || googleLoading.value) return
  googleLoading.value = true
  try {
    const me = await auth.loginWithGoogle()
    if (me && auth.isAuthenticated) {
      toast.success('Welcome to AReal')
      await finishSignIn()
    } else {
      toast.error('Google sign-in could not be completed', {
        description: auth.error ?? 'Please try again.',
      })
    }
  } catch (error) {
    toast.error('Google sign-in failed', {
      description: error instanceof Error ? error.message : undefined,
    })
  } finally {
    googleLoading.value = false
  }
}

async function onGuest(): Promise<void> {
  if (!agreed.value || guestLoading.value) return
  guestLoading.value = true
  try {
    const me = await auth.loginAsGuest()
    if (me && auth.isAuthenticated) {
      toast.success('Continuing as guest')
      await finishSignIn()
    } else {
      toast.error('Could not start guest session', {
        description: auth.error ?? 'Please try again.',
      })
    }
  } catch (error) {
    toast.error('Guest sign-in failed', {
      description: error instanceof Error ? error.message : undefined,
    })
  } finally {
    guestLoading.value = false
  }
}
</script>

<template>
  <div
    class="min-h-dvh w-full"
    :style="{ backgroundImage: 'var(--grad-soft)' }"
  >
    <div
      class="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-center gap-6 px-6 py-10"
    >
      <BrandLogo
        size="xl"
        class="self-center"
      />

      <header class="flex flex-col gap-3">
        <h1 class="type-display text-ink-deep">
          Know what&rsquo;s in your skincare
        </h1>
        <p class="type-body text-muted-foreground">
          Scan a label to see ingredients, BPOM and Halal status in seconds.
        </p>
      </header>

      <ConsentCard />

      <div class="flex flex-col gap-3">
        <Button
          variant="secondary"
          size="lg"
          block
          :disabled="!agreed"
          :loading="googleLoading"
          @click="onGoogle"
        >
          <img
            v-if="!googleLoading"
            :src="googleG"
            alt=""
            class="size-5"
            aria-hidden="true"
          >
          Continue with Google
        </Button>

        <Button
          variant="primary"
          size="lg"
          block
          :disabled="!agreed"
          :loading="guestLoading"
          @click="onGuest"
        >
          Continue as guest
        </Button>

        <p
          v-if="!agreed"
          class="flex min-h-11 flex-wrap items-center justify-center gap-1.5 text-center type-caption text-muted-foreground"
          aria-live="polite"
        >
          <Info
            class="size-3.5 shrink-0"
            aria-hidden="true"
          />
          <span>Accept both consents to continue.</span>
          <button
            type="button"
            class="rounded-md font-semibold text-primary underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            @click="openModal"
          >
            Review consent
          </button>
        </p>
      </div>

      <p class="text-center type-caption leading-5 text-subtle">
        By continuing you accept the disclaimer and the ODbL data license.
      </p>
    </div>

    <ConsentDialog />
  </div>
</template>
