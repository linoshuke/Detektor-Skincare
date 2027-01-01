<script setup lang="ts">
import { computed } from 'vue'
import FlagChip from '@/shared/components/FlagChip.vue'
import { ingredientFlagList } from '../lib/analysis'
import type { IngredientAnalysis } from '../types/analysis'

const props = defineProps<{ ingredient: IngredientAnalysis }>()

const flags = computed(() => ingredientFlagList(props.ingredient))
const functions = computed(() => (props.ingredient.functions ?? []).filter(Boolean).join(' · '))
</script>

<template>
  <article class="flex flex-col gap-2 rounded-lg border border-line-soft bg-surface p-4">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <h4 class="type-title text-ink-deep">
        {{ ingredient.name }}
      </h4>
      <span
        v-if="typeof ingredient.confidence === 'number'"
        class="type-badge text-subtle nums-tabular"
      >
        {{ Math.round(ingredient.confidence * 100) }}%
      </span>
    </div>

    <p
      v-if="functions"
      class="type-caption leading-5 text-muted-foreground"
    >
      {{ functions }}
    </p>

    <ul
      v-if="flags.length"
      class="flex flex-wrap gap-2"
      aria-label="Ingredient flags"
    >
      <li
        v-for="flag in flags"
        :key="flag"
      >
        <FlagChip :flag="flag" />
      </li>
    </ul>
    <p
      v-else-if="ingredient.family_source === 'unknown'"
      class="type-caption text-muted-foreground"
    >
      No additional family classification.
    </p>
  </article>
</template>
