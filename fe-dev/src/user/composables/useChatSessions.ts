import { ref } from 'vue'
import { listChatSessions, type ChatSessionSummary } from '../services/chats'

/** Daftar recent chats untuk sidebar/drawer; gagal → daftar kosong (sidebar tidak error). */
export function useChatSessions() {
  const items = ref<ChatSessionSummary[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const loaded = ref(false)

  async function load(force = false): Promise<void> {
    if (loading.value || (loaded.value && !force)) return
    loading.value = true
    error.value = null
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
    }
  }

  return { items, loading, error, loaded, load }
}
