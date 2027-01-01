import { computed, onBeforeUnmount, ref } from 'vue'
import { isCameraApiAvailable } from '../lib/device'
import { classifyCameraError } from '../lib/camera'

export type CameraStatus =
  | 'idle'
  | 'requesting'
  | 'ready'
  | 'denied'
  | 'unavailable'
  | 'error'

export type CameraFacingMode = 'environment' | 'user'

export function useCamera() {
  const videoElement = ref<HTMLVideoElement | null>(null)
  const stream = ref<MediaStream | null>(null)
  const status = ref<CameraStatus>('idle')
  const errorMessage = ref<string | null>(null)
  const facingMode = ref<CameraFacingMode>('environment')
  const videoDevices = ref<MediaDeviceInfo[]>([])
  const switching = ref(false)

  const isReady = computed(() => status.value === 'ready' && stream.value !== null)
  const hasMultipleCameras = computed(
    () => videoDevices.value.filter((device) => device.kind === 'videoinput').length > 1,
  )

  function setVideoElement(element: unknown): void {
    videoElement.value = element instanceof HTMLVideoElement ? element : null
    if (videoElement.value && stream.value) {
      videoElement.value.srcObject = stream.value
      void videoElement.value.play().catch(() => {
        // Beberapa browser butuh interaksi tambahan; status tetap ready.
      })
    }
  }

  async function refreshDevices(): Promise<void> {
    if (!navigator.mediaDevices?.enumerateDevices) return
    try {
      const devices = await navigator.mediaDevices.enumerateDevices()
      videoDevices.value = devices.filter((device) => device.kind === 'videoinput')
    } catch {
      videoDevices.value = []
    }
  }

  function stopStream(): void {
    stream.value?.getTracks().forEach((track) => track.stop())
    stream.value = null
    if (videoElement.value) videoElement.value.srcObject = null
  }

  async function start(mode: CameraFacingMode = facingMode.value): Promise<boolean> {
    if (!isCameraApiAvailable()) {
      status.value = 'unavailable'
      errorMessage.value = 'Camera API is not available in this browser. Upload an image instead.'
      return false
    }

    stopStream()
    status.value = 'requesting'
    errorMessage.value = null
    facingMode.value = mode

    try {
      const nextStream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: mode },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
        audio: false,
      })
      stream.value = nextStream
      status.value = 'ready'
      if (videoElement.value) {
        videoElement.value.srcObject = nextStream
        await videoElement.value.play().catch(() => undefined)
      }
      await refreshDevices()
      return true
    } catch (error) {
      stopStream()
      const classified = classifyCameraError(error)
      status.value = classified.kind === 'denied' ? 'denied' : classified.kind === 'unavailable' ? 'unavailable' : 'error'
      errorMessage.value = classified.message
      return false
    }
  }

  async function switchCamera(): Promise<boolean> {
    if (switching.value) return false
    switching.value = true
    const previous = facingMode.value
    const next: CameraFacingMode = previous === 'environment' ? 'user' : 'environment'
    const ok = await start(next)
    if (!ok) {
      // Kembalikan preferensi sebelumnya; stream lama sudah dihentikan start().
      facingMode.value = previous
    }
    switching.value = false
    return ok
  }

  function stop(): void {
    stopStream()
    status.value = 'idle'
    errorMessage.value = null
  }

  onBeforeUnmount(stop)

  return {
    videoElement,
    stream,
    status,
    errorMessage,
    facingMode,
    videoDevices,
    switching,
    isReady,
    hasMultipleCameras,
    setVideoElement,
    start,
    stop,
    switchCamera,
    refreshDevices,
  }
}
