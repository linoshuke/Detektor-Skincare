<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import IngredientCard from './IngredientCard.vue'
import type { IngredientAnalysis } from '../types/analysis'

const props = defineProps<{ ingredients: IngredientAnalysis[] }>()

const expanded = ref(false)

const flagged = computed(() =>
  props.ingredients.filter((ingredient) => {
    return (ingredient.flags?.length ?? 0) > 0 || (ingredient.families?.length ?? 0) > 0
  }),
)

const visibleIngredients = computed(() => {
  if (flagged.value.length === 0) return props.ingredients
  return expanded.value ? props.ingredients : flagged.value
})

const title = computed(() =>
  flagged.value.length > 0
    ? `Ingredients to watch · ${flagged.value.length} flagged`
    : `Ingredients · ${props.ingredients.length}`,
)
</script>

<template>
  <section
    class="flex flex-col gap-3"
    aria-label="Ingredient analysis"
  >
    <h3 class="type-h3 text-ink-deep">
      {{ title }}
    </h3>

    <div class="grid grid-cols-1 gap-2">
      <IngredientCard
        v-for="ingredient in visibleIngredients"
        :key="ingredient.name"
        :ingredient="ingredient"
      />
    </div>

    <button
      v-if="flagged.length > 0 && ingredients.length > flagged.length"
      type="button"
      class="inline-flex min-h-11 items-center justify-center gap-1.5 self-start rounded-pill px-3 type-label text-primary transition-colors hover:bg-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      {{ expanded ? 'Show fewer ingredients' : `Show all ${ingredients.length} ingredients` }}
      <ChevronDown
        class="size-4 transition-transform"
        :class="expanded ? 'rotate-180' : ''"
        aria-hidden="true"
      />
    </button>
  </section>
</template>
