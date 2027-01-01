<script setup lang="ts">
import { computed } from 'vue'
import { HelpCircle, ListChecks, LoaderCircle, ScanSearch } from 'lucide-vue-next'
import AiRegistrationCheck from './AiRegistrationCheck.vue'
import AskNext from './AskNext.vue'
import GoodToKnow from './GoodToKnow.vue'
import IngredientsToWatch from './IngredientsToWatch.vue'
import ProductRequestNote from './ProductRequestNote.vue'
import FlagChip from '@/shared/components/FlagChip.vue'
import {
  candidatesOf,
  expiryOf,
  followUpsOf,
  ingredientsOf,
  needsClarification,
  noteOf,
  reasonsOf,
  verdictFlagList,
} from '../lib/analysis'
import { candidateBarcode, candidateName } from '../services/checks'
import type { ChatTurn } from '../services/chats'
import type { AgentReport } from '../types/analysis'
import { isProductRequestMockEnabled } from '../services/productRequestMock'

const props = defineProps<{
  turn: ChatTurn
  selecting?: boolean
}>()

const emit = defineEmits<{
  ask: [question: string]
  'select-candidate': [barcode: string]
}>()

const report = computed<AgentReport | null>(() => props.turn.report ?? null)
const ingredients = computed(() => ingredientsOf(report.value))
const reasons = computed(() => reasonsOf(report.value))
const note = computed(() => noteOf(report.value))
const followUps = computed(() => followUpsOf(props.turn))
const candidates = computed(() => candidatesOf(props.turn))
const clarification = computed(() => {
  const items = report.value?.clarifications
  if (Array.isArray(items) && items.length) return items.map(String)
  return needsClarification(props.turn) ? props.turn.missing_data : []
})
const expiry = computed(() => expiryOf(report.value))
const verdictFlags = computed(() => verdictFlagList(report.value))
const requestEnabled = computed(() => isProductRequestMockEnabled())
const requestable = computed(() => {
  if (!requestEnabled.value || !report.value) return false
  const verdict = report.value.verdict
  const risk = String(verdict?.overall_risk ?? '')
  const halal = String(verdict?.halal ?? report.value.halal?.status ?? '')
  const bpom = String(verdict?.bpom ?? report.value.bpom?.status ?? '')
  return (
    ['unknown', 'insufficient_data'].includes(risk) ||
    ['unknown', 'not_found', 'needs_review'].includes(halal) ||
    ['unknown', 'not_found', 'needs_review'].includes(bpom) ||
    !report.value.product
  )
})

function expiryTone(status: unknown): string {
  const value = String(status ?? 'unknown')
  if (value === 'ok') return 'bg-success-soft text-success'
  if (value === 'expired') return 'bg-danger-soft text-danger'
  if (value === 'needs_review') return 'bg-warning-soft text-warning'
  return 'bg-neutral-soft text-neutral'
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <div
      v-if="turn.status === 'pending_hitl' && candidates.length"
      class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-4"
      role="group"
      aria-label="Select matching product"
    >
      <div class="flex items-start gap-2">
        <ScanSearch
          class="mt-0.5 size-5 shrink-0 text-primary"
          aria-hidden="true"
        />
        <div>
          <h3 class="type-h3 text-ink-deep">
            Which product do you mean?
          </h3>
          <p class="type-body text-muted-foreground">
            Select the matching candidate to continue the analysis.
          </p>
        </div>
      </div>
      <div class="grid grid-cols-1 gap-2">
        <button
          v-for="candidate in candidates"
          :key="candidateBarcode(candidate) || candidateName(candidate)"
          type="button"
          class="flex min-h-11 items-center justify-between gap-3 rounded-md border border-line px-3 py-2 text-left transition-colors hover:border-primary hover:bg-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50"
          :disabled="selecting"
          @click="emit('select-candidate', candidateBarcode(candidate))"
        >
          <span class="min-w-0">
            <span class="block truncate type-label text-ink-deep">
              {{ candidateName(candidate) }}
            </span>
            <span
              v-if="candidate.brand"
              class="block truncate type-caption text-muted-foreground"
            >
              {{ candidate.brand }}
            </span>
          </span>
          <span class="flex shrink-0 items-center gap-2">
            <span class="type-caption text-subtle nums-tabular">
              {{ candidateBarcode(candidate) }}
            </span>
            <LoaderCircle
              v-if="selecting"
              class="size-4 animate-spin text-primary"
              aria-hidden="true"
            />
          </span>
        </button>
      </div>
    </div>

    <div
      v-if="clarification.length"
      class="flex flex-col gap-2 rounded-lg border border-warning/25 bg-warning-soft p-4"
      role="status"
    >
      <div class="flex items-center gap-2">
        <HelpCircle
          class="size-5 text-warning"
          aria-hidden="true"
        />
        <h3 class="type-title text-warning">
          More details needed
        </h3>
      </div>
      <ul class="list-disc pl-5 type-body text-ink">
        <li
          v-for="item in clarification"
          :key="item"
        >
          {{ item }}
        </li>
      </ul>
    </div>

    <AiRegistrationCheck
      v-if="report && (report.product || report.halal || report.bpom)"
      :report="report"
    />

    <section
      v-if="expiry && (expiry.status || expiry.expiration_date || expiry.period_after_opening)"
      class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line-soft bg-surface p-4"
    >
      <div>
        <h3 class="type-title text-ink-deep">
          Expiry &amp; PAO
        </h3>
        <p class="type-caption text-muted-foreground nums-tabular">
          {{ expiry.expiration_date || 'Expiry date not found' }}
          <template v-if="expiry.period_after_opening">
            · PAO {{ expiry.period_after_opening }}
          </template>
        </p>
      </div>
      <span
        v-if="expiry.status"
        class="rounded-pill px-2.5 py-1 type-badge"
        :class="expiryTone(expiry.status)"
      >
        {{ String(expiry.status).replaceAll('_', ' ') }}
      </span>
    </section>

    <IngredientsToWatch
      v-if="ingredients.length"
      :ingredients="ingredients"
    />

    <section
      v-if="verdictFlags.length"
      class="flex flex-col gap-2"
      aria-label="Verdict ingredient flags"
    >
      <h3 class="flex items-center gap-2 type-title text-ink-deep">
        <ListChecks
          class="size-4 text-primary"
          aria-hidden="true"
        />
        Verdict flags
      </h3>
      <div class="flex flex-wrap gap-2">
        <FlagChip
          v-for="flag in verdictFlags"
          :key="flag"
          :flag="flag"
        />
      </div>
    </section>

    <GoodToKnow
      v-if="reasons.length || note"
      :reasons="reasons"
      :note="note"
    />

    <ProductRequestNote
      v-if="requestable"
      :product-name="report?.product?.name ?? report?.product?.product_name"
      :brand="report?.product?.brand"
      :bpom-number="report?.bpom?.notification_no"
    />

    <AskNext
      :suggestions="followUps"
      :disabled="selecting"
      @ask="emit('ask', $event)"
    />
  </div>
</template>
