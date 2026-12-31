<script setup lang="ts">
import { Check } from 'lucide-vue-next'
import { useConsent } from '../composables/useConsent'

const { agreed, openModal } = useConsent()
</script>

<template>
  <section class="flex flex-col gap-4 rounded-lg border border-line-soft bg-surface p-5">
    <h2 class="type-h3 text-ink-deep">
      Consent and License
    </h2>

    <p class="type-caption leading-5 text-muted-foreground">
      Information is for reference only, not medical advice. Product data is checked against BPOM,
      BPJPH and Open Beauty Facts (ODbL).
    </p>

    <button
      type="button"
      class="inline-flex min-h-11 w-fit items-center rounded-md text-left type-label text-primary transition-colors hover:text-primary-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      @click="openModal"
    >
      View full license and attribution
    </button>

    <div
      class="h-px w-full bg-line-soft"
      aria-hidden="true"
    />

    <!-- C3: nilai turunan read-only; seluruh baris membuka modal C1/C2. -->
    <button
      type="button"
      class="flex min-h-11 w-full items-center gap-3 rounded-md text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      :aria-pressed="agreed"
      aria-haspopup="dialog"
      @click="openModal"
    >
      <span
        aria-hidden="true"
        class="flex size-5 shrink-0 items-center justify-center rounded-[5px] border-[1.5px] transition-colors"
        :class="
          agreed
            ? 'border-primary bg-primary text-primary-foreground'
            : 'border-line bg-surface text-transparent'
        "
      >
        <Check
          class="size-3.5"
          :stroke-width="3.5"
        />
      </span>
      <span class="type-body text-ink">I understand and accept all the consent</span>
    </button>
  </section>
</template>
