<script setup lang="ts">
import Button from '@/shared/ui/button/Button.vue'
import Checkbox from '@/shared/ui/checkbox/Checkbox.vue'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/shared/ui/dialog'
import { CONSENT_ITEMS } from '../lib/consent'
import { useConsent } from '../composables/useConsent'

const { modalOpen, draftC1, draftC2, draftComplete, cancel, agree } = useConsent()

function onOpenChange(open: boolean): void {
  // Setiap penutupan (X, Esc, overlay) tanpa Agree membuang draft.
  if (!open) cancel()
}
</script>

<template>
  <Dialog
    :open="modalOpen"
    @update:open="onOpenChange"
  >
    <DialogContent
      :show-close="true"
      class="flex max-h-[90dvh] flex-col gap-0 overflow-hidden p-0"
    >
      <header class="flex flex-col gap-1.5 px-6 pb-4 pr-12 pt-6">
        <DialogTitle>Consent and License</DialogTitle>
        <DialogDescription>
          Please read and accept the notes below before you scan ingredients or check products.
        </DialogDescription>
      </header>

      <div class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-6 pb-4">
        <article
          v-for="item in CONSENT_ITEMS"
          :key="item.id"
          class="flex flex-col gap-2 rounded-lg bg-tint p-4"
        >
          <h3 class="type-label text-primary">
            {{ item.title }}
          </h3>
          <p class="type-caption leading-5 text-muted-foreground">
            {{ item.body }}
          </p>
        </article>

        <div class="flex flex-col gap-3">
          <div class="flex min-h-11 items-start gap-3">
            <Checkbox
              id="consent-c1"
              v-model="draftC1"
              class="mt-0.5"
            />
            <label
              for="consent-c1"
              class="type-body leading-5 text-ink"
            >
              {{ CONSENT_ITEMS[0].agreement }}
            </label>
          </div>
          <div class="flex min-h-11 items-start gap-3">
            <Checkbox
              id="consent-c2"
              v-model="draftC2"
              class="mt-0.5"
            />
            <label
              for="consent-c2"
              class="type-body leading-5 text-ink"
            >
              {{ CONSENT_ITEMS[1].agreement }}
            </label>
          </div>
        </div>
      </div>

      <footer class="border-t border-line-soft bg-surface px-6 py-4">
        <Button
          block
          size="lg"
          :disabled="!draftComplete"
          @click="agree"
        >
          Agree and continue
        </Button>
      </footer>
    </DialogContent>
  </Dialog>
</template>
