<script setup lang="ts">
import { computed } from 'vue'
import { BadgeCheck, ShieldCheck } from 'lucide-vue-next'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import FavoriteButton from './FavoriteButton.vue'
import { bpomOf, halalOf, productOf } from '../lib/analysis'
import type { AgentReport } from '../types/analysis'

const props = defineProps<{ report: AgentReport }>()

const product = computed(() => productOf(props.report))
const halal = computed(() => halalOf(props.report))
const bpom = computed(() => bpomOf(props.report))

const productName = computed(
  () => product.value?.name ?? product.value?.product_name ?? 'Product check',
)
const brand = computed(() => product.value?.brand ?? '')
const halalNumber = computed(() => halal.value?.certificate_no ?? null)
const bpomNumber = computed(() => bpom.value?.notification_no ?? null)
</script>

<template>
  <section
    class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-4"
    aria-label="Registration and certification status"
  >
    <header class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 flex-col gap-0.5">
        <h3 class="type-h3 text-ink-deep">
          {{ productName }}
        </h3>
        <p
          v-if="brand"
          class="type-body text-muted-foreground"
        >
          {{ brand }}
        </p>
      </div>
      <FavoriteButton
        :name="productName"
        :brand="brand"
        :barcode="product?.barcode"
        :halal-status="halal?.status"
        :bpom-status="bpom?.status"
      />
    </header>

    <div class="grid grid-cols-1 gap-3">
      <div class="flex items-start justify-between gap-3 rounded-md bg-bg px-3 py-2">
        <div class="flex min-w-0 items-start gap-2">
          <ShieldCheck
            class="mt-0.5 size-4 shrink-0 text-primary"
            aria-hidden="true"
          />
          <div class="min-w-0">
            <p class="type-label text-ink-deep">
              BPJPH Halal
            </p>
            <p class="truncate type-caption text-muted-foreground nums-tabular">
              {{ halalNumber || 'Certificate number not provided' }}
            </p>
          </div>
        </div>
        <StatusBadge
          v-if="halal?.status"
          kind="halal"
          :status="halal.status"
        />
        <span
          v-else
          class="rounded-pill bg-neutral-soft px-2.5 py-1 type-badge text-neutral"
        >
          Not checked
        </span>
      </div>

      <div class="flex items-start justify-between gap-3 rounded-md bg-bg px-3 py-2">
        <div class="flex min-w-0 items-start gap-2">
          <BadgeCheck
            class="mt-0.5 size-4 shrink-0 text-primary"
            aria-hidden="true"
          />
          <div class="min-w-0">
            <p class="type-label text-ink-deep">
              BPOM
            </p>
            <p class="truncate type-caption text-muted-foreground nums-tabular">
              {{ bpomNumber || 'Notification number not provided' }}
            </p>
          </div>
        </div>
        <StatusBadge
          v-if="bpom?.status"
          kind="bpom"
          :status="bpom.status"
        />
        <span
          v-else
          class="rounded-pill bg-neutral-soft px-2.5 py-1 type-badge text-neutral"
        >
          Not checked
        </span>
      </div>
    </div>
  </section>
</template>
