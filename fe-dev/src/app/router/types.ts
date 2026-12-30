import 'vue-router'

/** Meta rute yang dipakai guard Fase 2. */
declare module 'vue-router' {
  interface RouteMeta {
    /** Rute publik (tidak butuh sesi), mis. /welcome, /forbidden, /admin/login. */
    public?: boolean
    /** Rute yang hanya boleh dilihat tamu; yang sudah login dialihkan. */
    guestOnly?: boolean
    /** Area aplikasi untuk pemisahan role. */
    area?: 'user' | 'admin'
    /** Menandai rute panel admin (role admin + guard layar). */
    requiresAdmin?: boolean
    title?: string
    /** Teks placeholder sementara (halaman final Fase 4/5). */
    placeholderTitle?: string
    placeholderBody?: string
  }
}

export {}
