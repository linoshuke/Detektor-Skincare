# Vue 3 + TypeScript + Vite

This template should help get you started developing with Vue 3 and TypeScript in Vite. The template uses Vue 3 `<script setup>` SFCs, check out the [script setup docs](https://v3.vuejs.org/api/sfc-script-setup.html#sfc-script-setup) to learn more.

Learn more about the recommended Project Setup and IDE Support in the [Vue Docs TypeScript Guide](https://vuejs.org/guide/typescript/overview.html#project-setup).

---

# AReal: Skincare Detector — Frontend (fe-dev)

## Deskripsi Singkat
Frontend AReal: Skincare Detector — aplikasi pemeriksa produk skincare (bahan, status BPOM, status Halal, masa pakai/PAO) dengan chat dan scan label. Dibangun dengan **Vite + Vue 3 + TypeScript + Tailwind + Pinia + Firebase**. Mengonsumsi API backend yang sudah ada (`../backend/API.md`, Opsi A: backend tidak diubah).

## Struktur Folder
```
fe-dev/src/
  app/          # entry, router, providers, pages (FoundationPreview, Forbidden, Placeholder, BootScreen)
  shared/       # components, ui (shadcn-vue/reka-ui), auth, composables, lib, services, stores, styles, types
  user/         # layouts, pages, components, services (Opener, ChatHome, Scan, Library, Settings, …)
  admin/        # layouts, pages, components, services (AdminLogin, AdminDashboard, AdminProducts, …)
  style/        # design-tokens.json + reference/*.png (acuan visual)
```

## Skrip yang Tersedia (`package.json`)

| Skrip | Fungsi |
|---|---|
| `npm run dev` | Jalankan dev server di `http://localhost:5173` (Jalur A: `VITE_AUTH_MODE=dev`) |
| `npm run dev:emu` | Jalankan dev server di `http://localhost:5174` dengan mode Firebase Auth Emulator (memakai `fe-dev/.env.firebase-emulator`) |
| `npm run build` | Build produksi (`vue-tsc -b && vite build`) — mock **diblokir otomatis** di produksi |
| `npm run preview` | Preview hasil build |
| `npm run lint` | Jalankan ESLint |
| `npm run lint:fix` | Jalankan ESLint dengan auto-fix |
| `npm run test` | Jalankan Vitest (happy-dom) |
| `npm run test:watch` | Jalankan Vitest dalam mode watch |

## Konfigurasi Environment (`.env.local`)

Salin `fe-dev/.env.example` ke `fe-dev/.env.local` (file ini gitignored). Contoh isi untuk **Jalur A (dev auth)**:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_AUTH_MODE=dev
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_APP_ID=
VITE_FIREBASE_AUTH_EMULATOR_HOST=
VITE_USE_MOCK_DATA=false
VITE_MOCK_FEATURES=
```

- **Jalur A (dev):** `VITE_AUTH_MODE=dev`, backend pakai `ALLOW_DEV_AUTH=true`. Bearer `local-dev-token` diterima. Firebase belum dikonfigurasi.
- **Jalur B (emulator):** `VITE_AUTH_MODE=firebase`, isi `VITE_FIREBASE_*` dengan nilai emulator, jalankan `firebase emulators:start --only auth` di port `9099`, pakai `npm run dev:emu`.
- **Jalur C (Firebase asli):** `VITE_AUTH_MODE=firebase`, isi `VITE_FIREBASE_*` dengan nilai asli dari Firebase Console, aktifkan kredensial di `../backend/.env`, dan set `ALLOW_DEV_AUTH=false` di backend.
- **Mock (CR-024):** `VITE_USE_MOCK_DATA=true` hanya untuk fitur gap (favorit, lapor error, permintaan produk, katalog admin, edit profil). Diblokir otomatis pada build produksi; UI menampilkan badge `MOCK · CR-024`.

## Endpoint Firebase yang Digunakan

File `.env.local` menyimpan **konfigurasi Firebase** (apiKey, authDomain, projectId, appId), bukan endpoint langsung. Endpoint sebenarnya dipanggil oleh Firebase JS SDK (`fe-dev/src/shared/auth/firebaseAuth.ts`):

- Login Google: `signInWithPopup` → Identity Toolkit `signInWithIdp`
- Login email+sandi: `signInWithEmailAndPassword` → `signInWithPassword`
- Register: `createUserWithEmailAndPassword` → `signUp` (+ verifikasi email)
- Reset password: `sendPasswordResetEmail` → `sendOobCode`
- Guest/anonymous: `signInAnonymously` → `signUp` (anonymous)

Backend **tidak memiliki** endpoint login/register/reset password. Autentikasi dilakukan di sisi klien via Firebase, lalu ID token dikirim ke `GET /api/v1/me` untuk mendapatkan role.

## Favorit vs Library (Riwayat Foto)

| Aspek | Favorit (`favoritesMock`) | Library / Riwayat (`checks`) |
|---|---|---|
| Penyimpanan | `localStorage` browser (`areal:mock:favorites:v1`) | Backend API nyata (`GET /api/v1/checks`) |
| Sifat | Gap v1 (CR-024), tidak ada endpoint backend | Real API, terkait akun user login |
| Hilang saat clear browser data? | **Ya** (localStorage dihapus) | Tidak (data di server) |
| Foto OCR disimpan? | — | Tidak disajikan ulang API (dihapus server setelah 30 hari) |
| Sinkron saat login Google? | **Belum ada** (belum ada endpoint favorit) | Terkait otomatis dengan akun yang login |
| Schema | `{ id, name, brand?, barcode?, halalStatus?, bpomStatus?, savedAt }` | `{ id, session_id, status, source, query, verdict, reply, created_at, … }` |

## Catatan Penting
- Backend **tidak diubah** (Opsi A). Semua perubahan hanya di `fe-dev/`.
- Fitur tanpa endpoint backend (favorit, lapor error, permintaan produk, katalog admin, CSV, flag admin) dicatat sebagai gap CR-024, tidak diimplementasikan dengan mock di v1.
- Acuan visual wajib: `fe-dev/src/style/design-tokens.json` + `fe-dev/src/style/reference/*.png`.
- Dokumen spesifikasi: `docs/fe-dev/01`–`05_PRODUCT_REQUIREMENT.md`, `02_USER_FLOW.md`, `03_DESIGN_SPEC.md`, `04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md`.

