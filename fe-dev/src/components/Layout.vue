<script setup lang="ts">
import Logo from '../assets/Logo.svg'
import { Menu } from 'lucide-vue-next'
</script>

<template>
  <header id="header" class="w-full flex items-center justify-between">
    <button type="button" class="header-nav-burger" aria-label="Buka menu">
      <Menu :size="28" />
      <h2 class="text-md bg-red-500">Trials header</h2>
    </button>

    <div class="header-nav-logo">
      <img :src="Logo" class="h-10 w-auto" alt="webs-logo" />
    </div>
  </header>
</template>
