import type { Component } from 'vue'
import { Heart, Library, Plus, Settings, Sun } from 'lucide-vue-next'

export interface UserNavItem {
  key: string
  label: string
  icon: Component
  /** Rute internal; kosong untuk aksi (mis. tema). */
  to?: string
  action?: 'theme'
  /** Fitur gap CR-024: ditandai "Soon", halaman placeholder menjelaskan gap. */
  soon?: boolean
}

/** Item navigasi utama user — urutan mengikuti reference/mobile-user.png drawer. */
export const userNavItems: readonly UserNavItem[] = [
  { key: 'new-chat', label: 'New chat', icon: Plus, to: '/' },
  { key: 'library', label: 'Library', icon: Library, to: '/library' },
  { key: 'favorites', label: 'Favorite', icon: Heart, to: '/favorites', soon: true },
  { key: 'light-mode', label: 'Light Mode', icon: Sun, action: 'theme' },
] as const

export const settingsNavItem: UserNavItem = {
  key: 'settings',
  label: 'Settings',
  icon: Settings,
  to: '/settings',
}

/** Aktifkan item berdasarkan path saat ini (New chat hanya aktif di `/` persis). */
export function isNavActive(to: string | undefined, currentPath: string): boolean {
  if (!to) return false
  if (to === '/') return currentPath === '/'
  return currentPath === to || currentPath.startsWith(`${to}/`)
}
