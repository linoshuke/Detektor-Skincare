<script setup lang="ts">
import { Heart, Trash2 } from 'lucide-vue-next'
import EmptyState from '@/shared/components/EmptyState.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import {
  FAVORITES_MOCK_BADGE,
  isFavoritesMockEnabled,
  useFavoritesMock,
} from '../services/favoritesMock'

const enabled = isFavoritesMockEnabled()
const { favorites, removeFavorite } = useFavoritesMock()
</script>

<template>
  <div class="mx-auto flex w-full max-w-5xl flex-col gap-6">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-col gap-1">
        <h1 class="type-h1 text-ink-deep">
          Favorites
        </h1>
        <p class="type-body text-muted-foreground">
          Products you marked for quick review.
        </p>
      </div>
      <span
        v-if="enabled"
        class="rounded-pill bg-warning-soft px-3 py-1 type-badge text-warning"
      >
        {{ FAVORITES_MOCK_BADGE }}
      </span>
      <span
        v-else
        class="rounded-pill bg-neutral-soft px-3 py-1 type-badge text-neutral"
      >
        Gap · CR-024
      </span>
    </header>

    <EmptyState
      v-if="!enabled"
      :icon="Heart"
      title="Favorites are not available yet"
      description="The active backend has no favorites endpoint. A marked local mock can be enabled with VITE_USE_MOCK_DATA=true and VITE_MOCK_FEATURES=favorites."
    />

    <EmptyState
      v-else-if="!favorites.length"
      :icon="Heart"
      title="No favorite products yet"
      description="Use the star on a verified product card to save it in this local mock list."
    />

    <section
      v-else
      class="grid grid-cols-1 gap-3 tablet:grid-cols-2 desktop:grid-cols-3"
      aria-label="Favorite products"
    >
      <article
        v-for="item in favorites"
        :key="item.id"
        class="flex flex-col gap-3 rounded-lg border border-line-soft bg-surface p-4"
      >
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <h2 class="truncate type-title text-ink-deep">
              {{ item.name }}
            </h2>
            <p class="truncate type-caption text-muted-foreground">
              {{ [item.brand, item.barcode].filter(Boolean).join(' · ') || 'Saved product' }}
            </p>
          </div>
          <IconButton
            label="Remove favorite"
            variant="ghost"
            class="size-11 text-danger hover:bg-danger-soft"
            @click="removeFavorite(item.id)"
          >
            <Trash2 class="size-4" />
          </IconButton>
        </div>

        <div class="flex flex-wrap gap-2">
          <StatusBadge
            v-if="item.halalStatus"
            kind="halal"
            :status="item.halalStatus"
          />
          <StatusBadge
            v-if="item.bpomStatus"
            kind="bpom"
            :status="item.bpomStatus"
          />
        </div>
      </article>
    </section>
  </div>
</template>
