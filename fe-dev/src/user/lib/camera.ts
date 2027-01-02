/** Klasifikasi error getUserMedia agar UI menampilkan aksi yang tepat. */
export type CameraErrorKind = 'denied' | 'unavailable' | 'in-use' | 'unknown'

export interface CameraErrorState {
  kind: CameraErrorKind
  message: string
}

export function classifyCameraError(error: unknown): CameraErrorState {
  const name = error instanceof DOMException ? error.name : ''
  const message = error instanceof Error ? error.message : ''

  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return {
      kind: 'denied',
      message: 'Camera access is blocked. Enable it in your browser settings, or upload an image.',
    }
  }

  if (name === 'NotFoundError' || name === 'OverconstrainedError') {
    return {
      kind: 'unavailable',
      message: 'No compatible camera was found. You can upload a clear label image instead.',
    }
  }

  if (name === 'NotReadableError' || name === 'AbortError') {
    return {
      kind: 'in-use',
      message: 'The camera is busy or unavailable. Close other camera apps and try again.',
    }
  }

  return {
    kind: 'unknown',
    message: message || 'Camera is unavailable. You can upload a label image instead.',
  }
}

export function captureVideoFrame(
  video: HTMLVideoElement,
  type: 'image/jpeg' | 'image/png' | 'image/webp' = 'image/jpeg',
  quality = 0.92,
): Promise<File> {
  return new Promise((resolve, reject) => {
    const width = video.videoWidth
    const height = video.videoHeight
    if (!width || !height) {
      reject(new Error('Camera preview is not ready.'))
      return
    }

    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const context = canvas.getContext('2d')
    if (!context) {
      reject(new Error('Image capture is not supported in this browser.'))
      return
    }

    // Jangan membalik gambar: mirror hanya boleh di CSS preview kamera depan.
    context.drawImage(video, 0, 0, width, height)
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error('Could not capture the photo.'))
          return
        }
        const extension = type === 'image/png' ? 'png' : type === 'image/webp' ? 'webp' : 'jpg'
        resolve(new File([blob], `camera-label-${Date.now()}.${extension}`, { type }))
      },
      type,
      quality,
    )
  })
}
