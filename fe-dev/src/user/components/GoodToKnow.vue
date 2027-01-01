<script setup lang="ts">
withDefaults(
  defineProps<{
    reasons?: string[]
    note?: string
  }>(),
  { reasons: () => [], note: '' },
)
</script>

<template>
  <aside
    class="rounded-lg border-l-[3px] border-primary bg-tint p-4"
    aria-label="Good to know"
  >
    <h3 class="type-title text-primary-strong">
      Good to know
    </h3>
    <ul
      v-if="reasons.length"
      class="mt-2 flex list-disc flex-col gap-1.5 pl-5 type-reading text-ink"
    >
      <li
        v-for="reason in reasons"
        :key="reason"
      >
        {{ reason }}
      </li>
    </ul>
    <p
      v-else-if="note"
      class="mt-2 type-reading text-ink"
    >
      {{ note }}
    </p>
    <slot />
  </aside>
</template>
