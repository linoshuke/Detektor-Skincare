import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/**
 * Helper standar shadcn-vue untuk menggabungkan kelas Tailwind secara kondisional
 * dan mendeduplikasi kelas yang konflik.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}
