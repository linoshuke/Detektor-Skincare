import { captureVideoFrame } from './camera'
import { isScreenCaptureAvailable } from './device'

/**
 * Satu frame screen capture; bukan perekaman (01 §6.1, 02 §3.2.2).
 * Selalu menghentikan semua track begitu frame diambil atau dibatalkan.
 */
export async function captureScreenFrame(): Promise<File> {
  if (!isScreenCaptureAvailable()) {
    throw new Error('Screen capture is not supported in this browser.')
  }

  const stream = await navigator.mediaDevices.getDisplayMedia({
    video: { frameRate: 1 },
    audio: false,
  })

  try {
    const video = document.createElement('video')
    video.srcObject = stream
    video.muted = true
    await new Promise<void>((resolve, reject) => {
      video.onloadedmetadata = () => {
        video
          .play()
          .then(() => resolve())
          .catch(reject)
      }
      video.onerror = () => reject(new Error('Could not read the captured screen.'))
    })

    // Beberapa browser belum melaporkan dimensi pada loadedmetadata.
    if (!video.videoWidth) {
      await new Promise((resolve) => window.setTimeout(resolve, 120))
    }
    return await captureVideoFrame(video, 'image/png')
  } finally {
    stream.getTracks().forEach((track) => track.stop())
  }
}
