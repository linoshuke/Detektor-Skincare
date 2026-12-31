/**
 * State consent untuk Opener + ConsentDialog (02 §3.1).
 *
 * Dua lapis state:
 * - `agreed` / `c3`: persetujuan YANG SUDAH DISIMPAN (sumber kebenaran untuk
 *   mengaktifkan tombol masuk). C3 = c1 && c2 dari record tersimpan.
 * - `draftC1` / `draftC2`: pilihan di dalam modal. Hanya `agree()` yang
 *   menulis ke localStorage; `cancel()`/tutup modal membuang draft.
 *
 * Singleton module-level agar OpenerCard, Dialog, dan OpenerPage memakai
 * satu sumber state tanpa prop drilling.
 */
import { computed, ref } from 'vue'
import {
  deriveC3,
  loadConsent,
  saveConsent,
  type ConsentRecord,
} from '../lib/consent'

const stored = ref<ConsentRecord | null>(loadConsent())
const modalOpen = ref(false)
const draftC1 = ref(stored.value?.c1 ?? false)
const draftC2 = ref(stored.value?.c2 ?? false)

/** C3 dari persetujuan tersimpan. */
const agreed = computed(() =>
  stored.value ? deriveC3(stored.value.c1, stored.value.c2) : false,
)

/** C3 dari draft modal (untuk men-disable tombol Agree). */
const draftComplete = computed(() => deriveC3(draftC1.value, draftC2.value))

function openModal(): void {
  // Selalu mulai dari persetujuan tersimpan (bila ada), bukan draft lama.
  draftC1.value = stored.value?.c1 ?? false
  draftC2.value = stored.value?.c2 ?? false
  modalOpen.value = true
}

/** Tutup tanpa menyimpan (X, Esc, overlay, atau Cancel). */
function cancel(): void {
  modalOpen.value = false
  draftC1.value = stored.value?.c1 ?? false
  draftC2.value = stored.value?.c2 ?? false
}

/** Simpan hanya bila draft lengkap; mengembalikan true bila berhasil. */
function agree(): boolean {
  if (!draftComplete.value) return false
  stored.value = saveConsent(draftC1.value, draftC2.value)
  modalOpen.value = false
  return true
}

export function useConsent() {
  return {
    modalOpen,
    draftC1,
    draftC2,
    agreed,
    draftComplete,
    openModal,
    cancel,
    agree,
  }
}
