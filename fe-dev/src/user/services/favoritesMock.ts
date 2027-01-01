/**
 * MOCK · CR-024 — Favorites produk.
 * Tidak ada endpoint favorit di backend; store ini hanya aktif dengan
 * VITE_USE_MOCK_DATA=true + VITE_MOCK_FEATURES=favorites (CR-027).
 */
import { ref } from 'vue'
import { isMockEnabled, MOCK_BADGE_TEXT } from '@/shared/lib/env'

export const FAVORITES_MOCK_BADGE = MOCK_BADGE_TEXT
const STORAGE_KEY = 'areal:mock:favorites:v1'

export interface FavoriteProduct {
  id: string
  name: string
  brand?: string
  barcode?: string
  halalStatus?: string
  bpomStatus?: string
  savedAt: string
}

function load(): FavoriteProduct[] {
  if (!isMockEnabled('favorites')) return []
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? (parsed as FavoriteProduct[]) : []
  } catch {
    return []
  }
}

const favorites = ref<FavoriteProduct[]>(load())

function persist(): void {
  if (!isMockEnabled('favorites')) return
  localStorage.setItem(STORAGE_KEY, JSON.stringify(favorites.value))
}

export function isFavoritesMockEnabled(): boolean {
  return isMockEnabled('favorites')
}

export function useFavoritesMock() {
  function isFavorite(identity: { barcode?: string | null; name?: string | null }): boolean {
    const barcode = identity.barcode?.trim()
    const name = identity.name?.trim().toLowerCase()
    return favorites.value.some(
      (item) =>
        (barcode && item.barcode === barcode) ||
        (!barcode && name && item.name.toLowerCase() === name),
    )
  }

  function toggleFavorite(product: Omit<FavoriteProduct, 'id' | 'savedAt'>): void {
    const barcode = product.barcode?.trim()
    const name = product.name.trim()
    const existingIndex = favorites.value.findIndex(
      (item) =>
        (barcode && item.barcode === barcode) ||
        (!barcode && item.name.toLowerCase() === name.toLowerCase()),
    )

    if (existingIndex !== -1) {
      favorites.value.splice(existingIndex, 1)
    } else {
      favorites.value.unshift({
        ...product,
        id: barcode || `fav-${Date.now()}`,
        savedAt: new Date().toISOString(),
      })
    }
    persist()
  }

  function removeFavorite(id: string): void {
    favorites.value = favorites.value.filter((item) => item.id !== id)
    persist()
  }

  return { favorites, isFavorite, toggleFavorite, removeFavorite }
}
