<script setup lang="ts">
import { computed } from 'vue'
import {
  ADMIN_CATALOG_MOCK_BADGE,
  isAdminCatalogMockEnabled,
} from '../services/adminCatalogMock'

const enabled = computed(() => isAdminCatalogMockEnabled())
</script>

<template>
  <span
    class="inline-flex shrink-0 items-center rounded-pill px-3 py-1 type-badge"
    :class="enabled ? 'bg-warning-soft text-warning' : 'bg-neutral-soft text-neutral'"
    :data-mock="enabled ? 'true' : 'false'"
  >
    {{ enabled ? ADMIN_CATALOG_MOCK_BADGE : 'Gap · CR-024' }}
  </span>
</template>
