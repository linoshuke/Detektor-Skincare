import type { FirebaseError } from 'firebase/app'

const messages: Record<string, string> = {
  'auth/email-already-in-use': 'Email sudah terdaftar. Silakan masuk atau gunakan email lain.',
  'auth/invalid-credential': 'Email atau kata sandi salah.',
  'auth/invalid-email': 'Format email tidak valid.',
  'auth/network-request-failed': 'Koneksi bermasalah. Coba lagi.',
  'auth/too-many-requests': 'Terlalu banyak percobaan. Coba lagi beberapa saat.',
  'auth/weak-password': 'Kata sandi terlalu lemah. Gunakan minimal 6 karakter.',
  'auth/user-not-found': 'Akun tidak ditemukan.',
  'auth/wrong-password': 'Email atau kata sandi salah.',
}

export function authErrorMessage(error: unknown) {
  const code = (error as FirebaseError | undefined)?.code
  return (code && messages[code]) || 'Autentikasi gagal. Coba lagi.'
}
