/**
 * MOCK · CR-024 — Edit profil. Backend hanya menyediakan GET /me (baca).
 * Penyimpanan lokal ini hanya aktif dengan flag mock profile_edit.
 */
import { isMockEnabled, MOCK_BADGE_TEXT } from '@/shared/lib/env'

export const PROFILE_EDIT_MOCK_BADGE = MOCK_BADGE_TEXT
const STORAGE_KEY = 'areal:mock:profile-edit:v1'

export interface ProfileEditDraft {
  displayName: string
  skinType?: string
  concerns?: string
}

export function isProfileEditMockEnabled(): boolean {
  return isMockEnabled('profile_edit')
}

export function loadMockProfileEdit(): ProfileEditDraft {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : {}
    return {
      displayName: typeof parsed.displayName === 'string' ? parsed.displayName : '',
      skinType: typeof parsed.skinType === 'string' ? parsed.skinType : '',
      concerns: typeof parsed.concerns === 'string' ? parsed.concerns : '',
    }
  } catch {
    return { displayName: '', skinType: '', concerns: '' }
  }
}

export function saveMockProfileEdit(draft: ProfileEditDraft): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(draft))
}
