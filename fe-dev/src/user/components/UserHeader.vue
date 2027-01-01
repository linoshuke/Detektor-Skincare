<script setup lang="ts">
import { Menu } from 'lucide-vue-next'
import BrandLogo from '@/shared/components/BrandLogo.vue'
import IconButton from '@/shared/ui/icon-button/IconButton.vue'
import AccountMenu from './AccountMenu.vue'

defineEmits<{ menu: [] }>()
</script>

<template>
  <header
    class="sticky top-0 z-30 grid h-14 grid-cols-[44px_1fr_44px] items-center border-b border-line-soft bg-surface/85 px-2 backdrop-blur tablet:h-16 tablet:px-4"
  >
    <IconButton
      label="Open navigation"
      variant="ghost"
      @click="$emit('menu')"
    >
      <Menu />
    </IconButton>

    <BrandLogo
      size="sm"
      class="justify-self-center"
    />

    <div class="justify-self-end">
      <AccountMenu />
    </div>
  </header>
</template>
