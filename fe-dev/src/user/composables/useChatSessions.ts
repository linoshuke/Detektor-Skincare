import { ref } from 'vue'
import { listChatSessions, type ChatSessionSummary } from '../services/chats'

// State bersama agar recent chats di sidebar/drawer ikut diperbarui setelah
// home/chat membuat sesi baru tanpa perlu me-refresh halaman.
const items = ref<ChatSessionSummary[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const loaded = ref(false)
let pending: Promise<void> | null = null

/** Daftar recent chats untuk sidebar/drawer; gagal → daftar kosong (sidebar tidak error). */
export function useChatSessions() {
  async function load(force = false): Promise<void> {
    if (loading.value && pending) return pending
    if (loaded.value && !force) return

    loading.value = true
    error.value = null
    pending = (async () => {
      try {
        const response = await listChatSessions(20, 0)
        items.value = response.items ?? []
        loaded.value = true
      } catch (caught) {
        // Sidebar bersifat sekunder: tampilkan state kosong, jangan lempar ke ErrorState halaman.
        items.value = []
        error.value = caught instanceof Error ? caught.message : 'Failed to load chats'
      } finally {
        loading.value = false
        pending = null
      }
    })()

    return pending
  }

  return { items, loading, error, loaded, load }
}
