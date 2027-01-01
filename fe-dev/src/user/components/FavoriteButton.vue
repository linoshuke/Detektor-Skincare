<script setup lang="ts">
import { computed } from 'vue'
import { Star } from 'lucide-vue-next'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import {
  isFavoritesMockEnabled,
  useFavoritesMock,
} from '../services/favoritesMock'

const props = defineProps<{
  name: string
  brand?: string | null
  barcode?: string | null
  halalStatus?: string | null
  bpomStatus?: string | null
}>()

const enabled = computed(() => isFavoritesMockEnabled())
const { favorites, isFavorite, toggleFavorite } = useFavoritesMock()
const active = computed(() => {
  // Membaca favorites.value agar computed ikut reaktif.
  void favorites.value.length
  return isFavorite({ name: props.name, barcode: props.barcode })
})

function toggle(): void {
  toggleFavorite({
    name: props.name,
    brand: props.brand ?? undefined,
    barcode: props.barcode ?? undefined,
    halalStatus: props.halalStatus ?? undefined,
    bpomStatus: props.bpomStatus ?? undefined,
  })
}
</script>

<template>
  <IconButton
    v-if="enabled"
    :label="active ? 'Remove from favorites' : 'Add to favorites'"
    variant="tint"
    class="size-11"
    :aria-pressed="active"
    @click="toggle"
  >
    <Star
      class="size-5"
      :class="active ? 'fill-current' : ''"
      aria-hidden="true"
    />
  </IconButton>
</template>
