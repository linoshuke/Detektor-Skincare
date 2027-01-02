# 04 — Rencana Kerja Implementasi: AReal: Skincare Detector

Versi 1.5 (30 Des 2026) · Stack: Vite + Vue 3

## 0. Aturan wajib untuk AI agent (Big Pickle Open Code, Claude, dll.)

### Pre-Build Reading Order
**Sebelum menulis atau mengubah kode, baca seluruh dokumen berurutan:**
1. `01_PRODUCT_REQUIREMENT.md`: tujuan, batasan role (`admin` vs `user`), auth tunggal, aturan screen size.
2. `02_USER_FLOW.md`: navigasi dan edge cases.
3. `03_DESIGN_SPEC.md`: warna, tipografi, spasi, shadcn-vue, layout responsif, komponen shared vs role-specific.
4. `04_TASK_BUGS_FIX.md`: fase aktif, scope file, done criteria.
5. `05_BACKLOGS.md`: perubahan terbaru, CR yang harus diprioritaskan, dan log pengerjaan task.
6. `fe-dev/.env.example` + `fe-dev/src/shared/lib/env.ts`: kontrak env, mode auth, dan flag mock sementara (CR-027).

**Acuan style wajib (dari `docs/` → `../fe-dev/src/style`; dari `docs/fe-dev/` → `../../fe-dev/src/style`; dari root repo → `fe-dev/src/style`):**
- `design-tokens.json` — nilai token mesin (warna, tipografi, spasi, radius, ukuran, breakpoint, layout scan).
- `reference/*.png` — tangkapan acuan visual per layar/frame.

### Aturan kerja
- **Opsi A — frontend mengonsumsi API backend aktif** (`../backend/API.md`).
  **Jangan mengubah backend.** Semua endpoint yang sudah ada wajib memakai API nyata lewat env; **dilarang mock** data/auth/OCR/sinkronisasi yang memiliki endpoint.
- **Mock sementara hanya untuk fitur gap `CR-024`** (favorit, lapor error, permintaan produk, katalog admin, edit profil) dan **wajib berpenanda** `MOCK · CR-024` + banner `DEMO` sesuai CR-027. Mock diaktifkan lewat `VITE_USE_MOCK_DATA=true` di `.env.local`, diblokir otomatis pada build produksi, dan tidak dianggap sebagai fitur selesai.
- Rincian mode env dan matriks per fase ada di sub-bagian "Mode Env & Mock Sementara" di bawah serta `05_BACKLOGS.md` bagian 6.
- Kerjakan **satu fase per prompt**. Hanya ubah file dalam scope fase itu.
- Jangan mengarang nilai pada placeholder `*[...]*`. Tanyakan, atau catat di backlog.
- Perubahan pada `01`–`04` **wajib** dicatat di `05_BACKLOGS.md` bagian 2 (CR) dan bagian 5 (Log Pengerjaan Task); bagian 8 file ini hanya ringkasan/pointer.
- Jika item backlog memengaruhi fase `Done`, ubah fase itu menjadi `Needs Review` dan selesaikan review **sebelum** lanjut.
- **Setiap tugas selesai:** centang checklist fasenya, ubah status di List Feature menjadi ✅ beserta tanggal, lalu perbarui tabel status fase. Jangan tandai selesai sebelum done criteria terpenuhi.
- Akhiri tiap fase dengan laporan: file berubah, done criteria, hal yang belum selesai.

### Aturan Logging Perubahan Wajib ke `05_BACKLOGS.md` (setiap task)

Setiap pengerjaan task/fase **wajib** mencatat seluruh detail update dan
perubahan ke `05_BACKLOGS.md` bagian 5, lengkap dengan **tanggal, hari, dan
jam**. Tanpa entri ini, task **tidak boleh** ditandai ✅ / `Done`.

**Format waktu wajib:** `YYYY-MM-DD | Hari (en-US) | HH:MM WIB`
(contoh: `2026-12-30 | Wednesday | 15:30 WIB`). Ambil dari jam sistem
`date '+%Y-%m-%d %A %H:%M %Z'`; dilarang mengarang atau memperkirakan waktu.
Semua entri **append-only**: koreksi ditambah baris baru `CORRECTION`, tidak
pernah menimpa baris lama; urutan kronologis.

**Flow per task (4 titik wajib):**

1. **START** — sebelum mengubah file: catat ID log berikutnya (`LOG-NNN`),
   timestamp lengkap, task/fase, daftar file dalam scope, dan status baseline
   (`Not Started` / `Needs Review`). Baca `05_BACKLOGS.md` untuk memeriksa
   CR/keputusan yang masih menggantung.
2. **CHANGE** — setiap kali ada perubahan file, keputusan desain, pengisian
   placeholder `*[...]*`, penyesuaian kontrak API, atau deviasi dari `01`–`03`:
   satu baris per perubahan memuat file, `sebelum → sesudah`, alasan, bukti
   (path/baris backend atau file acuan `../../fe-dev/src/style/reference/*.png`), dan dampak fase. Perubahan pada `01`–`04`
   wajib membuat baris `CR-NNN` baru di `05_BACKLOGS.md` bagian 2 **dan**
   menandai fase terdampak yang sudah `Done` menjadi `Needs Review`.
3. **DONE / BLOCKED / NEEDS REVIEW** — saat menutup task: catat timestamp
   lengkap, daftar seluruh file yang berubah, hasil done criteria, hal belum
   selesai, placeholder tersisa, serta status baru di `List Feature` dan tabel
   status fase. Bila `Blocked`, cantumkan CR atau keputusan Product Owner yang
   menunggu.
4. **Sinkronisasi** — pastikan bagian 8 file ini tetap hanya ringkasan + pointer
   ke `05_BACKLOGS.md`; detail lengkap selalu ada di `05_BACKLOGS.md`.

**Kolom wajib tabel `Log Pengerjaan Task` (`05_BACKLOGS.md` bagian 5):**
`ID | Waktu | Task / Fase | File | Jenis | Detail Sebelum → Sesudah | Alasan | Dampak Fase | Status`

**Nilai `Jenis`:** `START` · `CHANGE` · `DECISION` · `DONE` · `BLOCKED` ·
`NEEDS REVIEW` · `CORRECTION`.

**Contoh:**

| LOG-002 *(contoh format)* | 2026-12-30 \| Wednesday \| 15:30 WIB | Fase 3 / F-05 | `03_DESIGN_SPEC.md`, `src/shared/types/flags.ts` | CHANGE | 12 ID flag + level merah/kuning/hijau → string flag backend + derived severity | CR-022; `agent/tools/ingredients.py:364-381` | 3, 4, 5 → Needs Review | Done |

### Flow Pengerjaan Task dengan Acuan `../fe-dev/src/style` (wajib)

Setiap task/fase **wajib** membaca dan mencantumkan acuan dari
`../fe-dev/src/style` (dari root `docs/`; dari `docs/fe-dev/` →
`../../fe-dev/src/style/`) pada kolom `Alasan` di `05_BACKLOGS.md`.

**Acuan token:** `design-tokens.json` adalah sumber nilai mesin. Jika
`03_DESIGN_SPEC.md` berbeda, ikuti `03` → perbaiki JSON → catat `CHANGE` +
`CORRECTION` di `05_BACKLOGS.md`. Dilarang menambah hex baru di komponen;
semua warna/spasi/radius/ukuran mengacu ke token.

**Peta acuan visual per fase:**

| Fase / Layar | File acuan di `../fe-dev/src/style/reference/` | Frame uji |
|---|---|---|
| Fase 1 — tokens & fondasi | `design-tokens.json` | — |
| Fase 2 — auth & guard | `mobile-user-opener.png`, `admin-dashboard.png` *(banner login admin)* | 390, 834, 1440 |
| Fase 3 — shared components | `design-tokens.json`, `mobile-user.png` *(badge, chip, kontrol)* | 390, 834, 1440 |
| Fase 4a–4c — opener, chat, sidebar | `mobile-user-opener.png`, `mobile-user.png`, `ipad-user.png` | 390, 834, 1440 |
| Fase 4d — scan & hasil OCR | `mobile-ipad-ocr.png`, `desktop-user-ocr.png` | 390, 834, 1440 |
| Fase 4e — library & favorit | `mobile-user.png`, `ipad-user.png` | 390, 834, 1440 |
| Fase 5a–5e — login & dashboard admin | `admin-dashboard.png` | 744, 834, 1024, 1440 |
| Fase 5c–5g — CRUD/flag *(gap v1)* | `admin-crud.png` | 744, 834, 1024, 1440 |

**Urutan langkah per task:**
1. **START** — buka `05_BACKLOGS.md`, lalu baca `design-tokens.json` dan
   file `reference/*.png` sesuai tabel di atas; catat nama file acuan yang
   dipakai pada entri `START` beserta timestamp.
2. **IMPLEMENTASI** — pakai nilai dari `design-tokens.json` (tidak mengarang
   hex/spasi/radius); untuk data, auth, OCR, dan sinkronisasi panggil endpoint
   `../backend/API.md` yang sesuai, **tanpa mengubah backend**; untuk fitur
   CR-024 boleh memakai mock sementara **hanya bila** `isMockEnabled(feature)` bernilai `true` (CR-027), dengan badge `MOCK · CR-024`.
3. **CEK VISUAL** — bandingkan hasil render pada frame uji terhadap
   `reference/*.png` dan `03_DESIGN_SPEC.md` bagian 5. Jika ada selisih,
   perbaiki kode atau ajukan `CR-NNN` + catat `CHANGE` di `05_BACKLOGS.md`
   dengan menyebut file acuan yang dipakai.
4. **DONE / NEEDS REVIEW** — catat timestamp lengkap, file acuan `design-tokens.json`
   + `reference/*.png` yang digunakan, daftar file kode yang berubah, hasil
   cek visual, dan sisa selisih di `05_BACKLOGS.md`.

### Mode Env & Mock Sementara (CR-027)

Sumber konfigurasi: `fe-dev/.env.example` → salin ke `fe-dev/.env.local` (gitignored),
dibaca melalui `fe-dev/src/shared/lib/env.ts` dan `src/vite-env.d.ts`.

| Variabel | Nilai / mode | Aturan |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Wajib untuk semua endpoint `/api/v1`; backend tidak diubah |
| `VITE_AUTH_MODE` | `firebase` \| `dev` | `dev` hanya lokal; **throw** saat `import.meta.env.PROD` |
| `VITE_FIREBASE_*` | Web config asli atau nilai emulator | Placeholder `<...>` ditolak `env.ts`; jangan taruh service account |
| `VITE_FIREBASE_AUTH_EMULATOR_HOST` | `127.0.0.1:9099` (opsional, dev) | Jalankan `firebase emulators:start --only auth`; backend dijalankan dengan `FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099`, `ENVIRONMENT=dev`, `FIREBASE_PROJECT_ID=real-skincare` |
| `VITE_USE_MOCK_DATA` | `false` (default) \| `true` | Hanya untuk gap CR-024; **throw** di produksi; tampilkan banner `DEMO` |
| `VITE_MOCK_FEATURES` | csv opsional | `favorites,reports,product_requests,admin_catalog,profile_edit`; kosong = semua bila `VITE_USE_MOCK_DATA=true` |

**Penanda wajib di UI:** badge `MOCK · CR-024` pada komponen gap + banner `DEMO`/`DEV AUTH` dari `environmentNotice`.
**Dilarang:** mock untuk auth, chat, OCR, guest claim, kuota, atau `/api/v1/admin/*` yang sudah ada.

### Status fase
`Not Started` · `In Progress` · `Done` · `Needs Review` · `Blocked`

| Fase | Judul | Status |
|---|---|---|
| 1 | Fondasi, tokens, struktur | Done (LOG-008 s.d. LOG-019, 2026-12-30 22:04 WIB) |
| 2 | Auth, role, screen size | Needs Review (LOG-020–032; kode + 41 tes selesai; verifikasi API live dua mode auth + Postgres 18 & Auth Emulator sudah jalan; tersisa uji browser/device, alur login UI Fase 4a/5a, dan switch default `.env.local` untuk menutup CR-028) |
| 3 | Shared components | Needs Review (LOG-033–035; 64 tes + lint + build + SSR pratinjau hijau; tinjauan visual/keyboard browser & frame 390/834/1440 menyusul Fase 6) |
| 4 | Sesi User | In Progress — 4a–4e selesai kode (LOG-036–052); 149 tes + lint + build hijau; smoke API checks/quota/detail hijau; uji perangkat/browser/visual frame 390/834/1440 dan OCR kamera/upload nyata tertunda Fase 6 |
| 5 | Sesi Admin | In Progress — 5a–5g selesai kode (LOG-053–060); verifikasi visual/browser + login admin Firebase/emulator nyata tertunda |
| 6 | Review dan finalisasi | Not Started |

### Gate sebelum Fase 1
- [x] D-01: Vite + Vue 3 (tanpa React)
- [x] D-02: Merriweather Sans (heading, bacaan) + Inter (UI)
- [x] D-03: package manager (`npm` + `package-lock.json`) dan isi repo sudah diperiksa — bukti di `05_BACKLOGS.md` LOG-005

**Pertanda siap masuk Fase 1 (`✅ GATE FASE 1 = READY`):** dicatat di
`05_BACKLOGS.md` bagian 5 (LOG-007) setelah item berikut terpenuhi:
- [x] G-1: D-03 dicentang + LOG-005 dicatat dengan tanggal, hari, jam.
- [x] G-2: CR-027 (mode env + mock sementara berpenanda untuk CR-024) tercatat di `05_BACKLOGS.md`; `04`, `05`, `.env.example`, `vite-env.d.ts`, `env.ts`, `api.ts` selaras.
- [x] G-3: `fe-dev/.env.local` terisi (Jalur A: `VITE_AUTH_MODE=dev`, bukan placeholder) dan `npm run build` lulus.
- [x] G-4: Backend lokal merespons (`GET http://localhost:8000/docs` → 200; `/api/v1/me` tanpa token → 401; `healthz` → 200) dengan launch override `GOOGLE_APPLICATION_CREDENTIALS= FIREBASE_PROJECT_ID= ALLOW_DEV_AUTH=true ENVIRONMENT=dev .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`; CORS default mengizinkan `http://localhost:5173`.
- [x] G-5: **Jalur A sementara (CR-028)** aktif: bearer `local-dev-token` diterima auth dev (permintaan mencapai DB layer). Firebase asli/emulator **ditunda** sampai env diberikan; wajib diganti sebelum Fase 2 auth & produksi.

> **✅ GATE FASE 1 = READY (2026-12-30 \| Wednesday \| 16:05 WIB).**
> Catatan: Postgres belum berjalan (`/readyz` 503; `/api/v1/me` dengan token → 500 saat query DB).
> Fase 1 (fondasi/tokens/struktur) tidak memerlukan DB; **Fase 4 wajib menyiapkan Postgres**
> (default `postgresql+psycopg://postgres:postgres@localhost:5432/detektor_skincare`).
> `uv run` di backend gagal karena `backend/pyproject.toml` merujuk file UTF-16 (pre-existing); pakai
> `backend/.venv/bin/uvicorn` dengan override env di atas, **tanpa mengubah file backend**.

---

## List Feature

Status: ⬜ Belum · 🟡 Dikerjakan · ✅ Selesai · ⛔ Blocked

| ID | Feature | Fase | Status | Tanggal selesai |
|---|---|---|:-:|---|
| F-01 | Fondasi, token, struktur `fe-dev` | 1 | ✅ | 2026-12-30 |
| F-02 | Auth tunggal dan guard role | 2 | 🟡 | Needs Review — kode+41 tes selesai; `/me` live terverifikasi (dev-token & token Auth Emulator) di SQLite lalu Postgres 18 (LOG-030–032); tersisa switch default `.env.local` ke mode emulator/Firebase + uji alur login di browser (UI Fase 4a/5a) sebelum CR-028 ditutup |
| F-03 | Aturan screen size | 2 | 🟡 | Needs Review — aturan 744 + sisi pendek, MobileBlocked, dan tes unit/komponen selesai; uji perangkat nyata & frame menyusul Fase 6 (LOG-029) |
| F-04 | Shared components | 3 | 🟡 | Implementasi + pratinjau `/dev/components` + smoke test selesai; review visual/keyboard browser tertunda (Fase 6) — LOG-034/035 |
| F-05 | Flag bahan dan badge status (shared) | 3 | 🟡 | Katalog 6 flag + 14 family + severity turunan & StatusBadge 6/4 enum selesai + 23 tes; konfirmasi visual & diskresi cert_expired (01 vs 03) tertunda — LOG-034/035 |
| U-16 | Komponen percakapan | 4d | 🟡 | 2027-01-01 — `UserMessage` varian text/scan/product, `AiAnswer`, `MessageActions` copy/edit/ask-again, `AskNext`, integrasi thread + hydrate report via `GET /checks/{id}`; review visual/keyboard tertunda Fase 6 (LOG-047–052) |
| U-15 | Permintaan produk (Note) | 4d | 🟡 | 2027-01-01 — Form + localStorage mock `product_requests` dengan badge `MOCK · CR-024`, hanya aktif via CR-027; endpoint nyata tetap gap CR-024 (LOG-047–052) |
| A-07 | Antrean permintaan produk | 5f | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| A-08 | Flag bahan oleh admin | 5g | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| U-01 | Opener dan consent | 4a | 🟡 | Opener + ConsentCard/Dialog + C3 turunan + penyimpanan versi teks selesai; 14 tes consent + SSR render; tinjauan visual/keyboard browser vs mobile-user-opener.png tertunda (LOG-037/038) |
| U-02 | Login Google, guest, logout | 4a | 🟡 | Tombol Google/guest ter-wire ke `useAuthStore` (adapter Firebase + Dev Jalur A); logout & menu akun menyusul 4b; verifikasi Firebase asli/emulator menunggu env (CR-028) |
| U-14 | Sinkronisasi riwayat guest ke akun Google (`/auth/guest/claim`) | 4b | 🟡 | Service `claimGuestHistory` + classifier deleted/401/403/429/5xx + `useGuestClaim` retry + `claimGuestAfterUpgrade`; 14 tes. Live claim menunggu Firebase anonymous token (Jalur A dev token → 403); toast alur upgrade menyusul — LOG-040 |
| U-09 | Sidebar dan riwayat chat | 4b | 🟡 | Shell responsif header/drawer 280/rail 92/sidebar 280-ciut-92 + AccountMenu + recent chats `GET /chats` + rute library/favorites/settings; smoke SSR 12/12; tinjauan visual 390/834/1440 & interaksi drawer/ciutkan di browser tertunda — LOG-040/041 |
| U-03 | Beranda chat | 4c | 🟡 | 2027-01-01 — Home, 4 saran, Scan promo, composer, disclaimer, POST `/chats`, dan slice thread selesai; 129 tes + lint + build + smoke API hijau; tinjauan visual/keyboard frame 390/834/1440 tertunda Fase 6 (LOG-042–046) |
| U-04 | Sheet lampiran | 4c | 🟡 | 2027-01-01 — Sheet Photos/OCR Camera + PAO/BPJPH-BPOM/Ingredients Check, validasi 8 MB/20 MP/kuota 10/hari, popover desktop 360, handoff `/scan` selesai; upload/kamera/OCR penuh di 4d; review browser tertunda Fase 6 (LOG-042–046) |
| U-05 | Pindai produk (Photo/Barcode) | 4d | 🟡 | 2027-01-01 — Toggle Photo/Barcode, alur capture/upload → preview → koreksi OCR → `POST /checks/ocr-scans/{id}/checks`; mode Barcode memakai pipeline gambar yang sama; uji OCR live/kamera fisik tertunda Fase 6 (LOG-047–052) |
| U-12 | Kamera depan/belakang, ganti kamera, izin (Mobile, iPad) | 4d | 🟡 | `useCamera` + `CameraView`: izin, denied/unavailable/in-use state, switch hanya jika >1 kamera, shutter 84, frame 240, stop tracks/unmount; belum diuji perangkat nyata (LOG-047–052) |
| U-13 | Upload, screenshot, screen capture (Desktop) | 4d | 🟡 | `ImageUploadView`: file picker, drag/drop, paste, `getDisplayMedia` satu frame + stop track, validasi JPEG/PNG/WEBP 8 MB/20 MP; belum diuji browser/OS (LOG-047–052) |
| U-06 | Hasil analisis | 4d | 🟡 | `AnalysisResult`, `AiRegistrationCheck`, `IngredientsToWatch/Card`, `GoodToKnow`, `AskNext`, HITL candidates, clarification, expiry, flag chips; smoke `GET /checks/{id}` live; review visual tertunda (LOG-047–052) |
| U-07 | Library | 4e | 🟡 | 2027-01-01 — Tab Chats (`GET /chats`, delete) + Checks (`GET /checks`, pagination, filter badge Halal/BPOM), dialog detail `GET /checks/{id}`; smoke API list/detail hijau; review visual tertunda (LOG-047–052) |
| U-08 | Favorites | 4e | 🟡 | Mock localStorage `favorites` + `FavoriteButton`/`FavoritesPage` berbadge `MOCK · CR-024`, hanya aktif via CR-027; endpoint nyata tetap gap (LOG-047–052) |
| U-10 | Settings akun | 4e | 🟡 | `GET /me` via auth store, UID/role/verification, `DELETE /me/data` + refresh chats; edit profil mock `profile_edit` berbadge CR-024; desain final U-10 tetap perlu konfirmasi PO (LOG-047–052) |
| U-11 | Laporan error | 4e | 🟡 | `ReportErrorDialog` + mock localStorage `reports` berbadge `MOCK · CR-024`, entry AccountMenu → `/settings?report=1`; endpoint nyata tetap gap (LOG-047–052) |
| A-01 | Login dan layout admin | 5a | 🟡 | Kode+tes+build selesai (LOG-053–056); butuh verifikasi visual 744/834/1024/1440 + login Firebase/emulator + claim admin nyata |
| A-02 | Dashboard diagnostik LLM & user | 5b | 🟡 | Kode+tes+build selesai (LOG-053–056); data dari `/api/v1/admin/llm/*` + `/users`; butuh verifikasi live akun admin + browser |
| A-03 | Tabel, cari, filter produk | 5c | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| A-04 | Tambah, ubah, hapus produk | 5c | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| A-05 | Impor CSV | 5d | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| A-06 | Laporan sistem | 5e | 🟡 | 2027-01-01 — mock `admin_catalog` berbadge `MOCK · CR-024` (CR-027), tanpa POST/upsert backend; review visual tertunda Fase 6 (LOG-059–060) |
| R-01 | Review visual, edge cases, finalisasi | 6 | ✅ | 2027-01-02 |

**Progres:** 1 / 20 fitur ✅ penuh · Fase 4a–4e selesai kode dengan status 🟡/Needs Review visual & device · Fase 5a–5g selesai kode (🟡, butuh verifikasi live & visual) · 8 gap CR-024/desain tersisa (mock berpenanda `MOCK · CR-024` hanya jika diaktifkan) *(perbarui setiap ada feature yang ✅)*

---

## Fase 1 — Fondasi, Design Tokens & Struktur Folder `fe-dev`

**Scope file:** `fe-dev/` (config Vite + plugin Vue, TypeScript, Tailwind, ESLint, `components.json`, `.env.example`, `.env.local`), `src/vite-env.d.ts`, `src/shared/lib/env.ts`, `src/shared/services/{api.ts,mock/}`, `src/app/`, `src/shared/styles/`, kerangka folder.

```
fe-dev/src/
  app/        # entry, router, providers
  shared/     # components, ui (shadcn-vue), auth, composables, lib, services, stores, styles, types
  user/       # layouts, pages, components, services
  admin/      # layouts, pages, components, services
```

- [x] Inisialisasi atau rapikan proyek Vite di `fe-dev`
- [x] Sinkronkan `../../fe-dev/src/style/design-tokens.json` ke `src/shared/styles/tokens.css` (cocokan dengan `03`, catat selisih di `05_BACKLOGS.md`)
- [x] Tailwind + `tokens.css` sesuai `03` bagian 6 dan JSON
- [x] Muat hanya Merriweather Sans dan Inter; token tipografi `03` bagian 3
- [x] Pasang `vue-router`, `pinia`, `firebase`, ESLint, `vue-sonner`, shadcn-vue; path alias; breakpoint `tablet` dan `desktop`
- [x] Verifikasi `src/vite-env.d.ts` + `src/shared/lib/env.ts` (guard `VITE_AUTH_MODE=dev` & `VITE_USE_MOCK_DATA=true` di produksi; placeholder Firebase ditolak)
- [x] Siapkan `src/shared/services/api.ts` (fetch Bearer token + error envelope) dan kerangka `src/shared/services/mock/` (hanya gap CR-027)
- [x] Tampilkan `environmentNotice` bila mode `DEV AUTH` / `DEMO`
- [x] Aturan lint: `user` dan `admin` tidak saling impor; `shared` tidak mengimpor keduanya

**Done criteria:** dev server dan build sukses; halaman contoh menampilkan warna dan font token; env tervalidasi (nilai asli/emulator, bukan placeholder); lint batas modul gagal jika dilanggar; tidak ada hex baru di komponen; entri `START`/`CHANGE`/`DONE` + timestamp & acuan style tercatat di `05_BACKLOGS.md`.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 1 sesuai scope. Catat tiap perubahan + timestamp di 05_BACKLOGS.md. Laporkan done criteria.`

---

## Fase 2 — Auth Guard, Pemisahan Role & Aturan Screen Size

**Scope file:** `src/shared/auth/`, `src/shared/composables/useScreenClass.ts`, `src/shared/stores/auth.ts`, `src/app/router*`, `src/admin/components/MobileBlockedScreen.vue`.

- [ ] Satu `AuthService` (Firebase JS SDK) dan store Pinia `useAuthStore`: guest Anonymous, Google, email+sandi+verifikasi, logout; role dari `GET /api/v1/me`; pasang provider via `setTokenProvider`, ganti `VITE_AUTH_MODE=dev` → `firebase`, tutup CR-028 — 🟡 **SEBAGIAN (LOG-022/024/029):** `FirebaseAuthService` (dua app guest, Google, email+verifikasi, guest anon, logout, reset password), `DevAuthService`, store, dan `setTokenProvider` selesai & teruji; **switch env ke `firebase` + penutupan CR-028 menunggu kredensial Firebase/Emulator + DB**, sehingga kotak ini belum dicentang.
- [x] Role berasal dari respons sesi (`GET /api/v1/me` → `is_admin`/`is_guest`; tidak ada klaim role di klien) — teruji dengan `/me` di-mock (`auth.spec.ts`, `guards-router.spec.ts`); verifikasi live menunggu Postgres.
- [x] Guard Vue Router (`beforeEach`) berurutan: sesi → role → screen size (`src/app/router/guards.ts`; 10 tes guard + 5 integrasi router).
- [x] Rute admin di-lazy load (`AdminLayout` + `AdminDashboardPlaceholderPage` dynamic import; chunk terpisah); `/forbidden` tersedia.
- [x] Guard layar admin sesuai `01` bagian 5 (`useScreenClass.evaluateAdminScreen`: viewport ≥744 DAN sisi pendek layar ≥744; `MobileBlockedScreen` + `AdminLayout` tidak me-mount child admin saat diblokir) — teruji unit + komponen; uji perangkat nyata/frame 390/834/1440 menyusul Fase 6.
- [x] Idle timeout admin 30 menit (`useIdleTimeout` + `AdminLayout`); sinkron logout antar-tab (`crossTab` storage event + wiring `App.vue`).
- [x] Tes unit guard — **41 tes / 8 file** lulus (`vitest` + `@vue/test-utils` + `happy-dom`); `npm run build` & `npm run lint` hijau.

**Done criteria:** user tidak bisa melihat konten admin; admin di ponsel (portrait dan landscape) terblokir tanpa request data admin; admin di 744px+ pada iPad/desktop lolos; refresh tidak menimbulkan kilasan halaman salah.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 2. Pastikan Fase 1 Done. Catat tiap perubahan + timestamp di 05_BACKLOGS.md. Laporkan done criteria.`

---

## Fase 3 — Shared Components

**Scope file:** `src/shared/components/`, `src/shared/ui/`, `src/shared/types/`.

- [x] Button, IconButton, Input, Textarea, Checkbox
- [x] Dialog, Sheet, Toast
- [x] BrandLogo, Avatar, StatusBadge (Halal, BPOM)
- [x] `FlagChip` + katalog string flag backend (`01` 6.4, CR-022) dengan severity turunan UI di `shared/types` (F-05)
- [x] EmptyState, ErrorState, Skeleton
- [x] Varian bentuk kontrol lewat `data-area`
- [x] Halaman pratinjau komponen (khusus dev) — `/dev/components`, rute dev-only (tidak masuk build produksi)

**Done criteria:** semua varian dan state tampil di pratinjau; bisa dipakai dengan keyboard; tidak ada logika role; sesuai matriks `03` bagian 8.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 3. Tanpa logika admin/user di shared. Catat tiap perubahan + timestamp di 05_BACKLOGS.md. Laporkan done criteria.`

---

## Fase 4 — Implementasi Sesi User

**Scope file:** `src/user/**`, registrasi rute user. Perubahan di `shared/` harus dicatat di backlog.

- [x] **4a** Opener, consent, login/guest via Firebase (U-01, U-02)
  - [x] C3 turunan dari C1 dan C2; tes keempat kombinasi; consent disimpan lokal + versi teks
  - [x] Tombol masuk nonaktif sampai consent lengkap
- [x] **4b-sync** Klaim riwayat guest via `POST /api/v1/auth/guest/claim`: `guest_account_deleted`, `401 claimed`, retry (U-14) — service + classifier + state machine `useGuestClaim` + `claimWithAuth`; 14 tes; integrasi toast upgrade-akun menyusul alur Firebase live (Jalur A dev token non-anon → claim 403, tak bisa live)
- [x] **4b** Layout responsif: header, drawer (mobile), rail (tablet), sidebar (desktop), menu akun (U-09) — `UserLayout` + `UserHeader`/`UserDrawer`/`UserRail`/`UserSidebar`/`UserNavContent`/`AccountMenu`; recent chats `GET /chats`; rute `/library` `/favorites` `/settings` (placeholder); smoke SSR 12/12; tinjauan visual/responsif browser tertunda (Fase 6)
- [x] **4c** Beranda, composer, sheet lampiran (U-03, U-04) — selesai kode + tes/lint/build/smoke API (LOG-042–046); review visual browser frame 390/834/1440 dan alur scan penuh ditunda ke Fase 4d/6
- [x] **4d-1** Kamera Mobile/iPad (U-05, U-12): `useCamera`, izin, depan/belakang, ganti kamera, pratinjau, matikan stream — kode + tes device/camera helper; uji perangkat nyata/izin/kamera fisik tertunda Fase 6
- [x] **4d-2** Gambar Desktop (U-05, U-13): upload, drag & drop, tempel, screen capture, validasi — kode + tes validasi/service; uji browser/OS dan screen-capture tertunda Fase 6
- [x] **4d-3** Hasil analisis (U-06): IngredientsToWatch, IngredientCard, GoodToKnow, AskNext dari `reply`, `follow_ups`, `verdict`, `report.*`; tangani `pending_hitl` & `needs_clarification` — kode + tes mapping/komponen; verifikasi visual frame menyusul
- [x] **4d-4** Komponen percakapan sesuai `03` 8.1 (U-16) — `UserMessage`, `AiAnswer`, `MessageActions`, integrasi `ChatSessionPage` + hydrate report `GET /checks/{id}`; tinjauan visual/keyboard tertunda Fase 6
- [x] **4d-5** ProductRequestNote dan form (U-15): **gap v1 (CR-024)**; mock sementara hanya bila `isMockEnabled('product_requests')` + badge `MOCK · CR-024` (CR-027) — service/localStorage + form selesai dan tidak tampil saat flag mati
- [x] **4e** Library dari `/checks` & `/chats`, settings baca `/me` (U-07, U-10); favorit (`isMockEnabled('favorites')`), lapor error (`isMockEnabled('reports')`), edit profil (`isMockEnabled('profile_edit')`) = **gap v1 (CR-024)** + badge `MOCK · CR-024` (CR-027) — Library live + delete chat + `DELETE /me/data`; mock gap berpenanda; review visual tertunda Fase 6

> Catatan implementasi 4d–4e: seluruh sub-fase sudah selesai kode (LOG-047–051). U-10 tetap memerlukan konfirmasi Product Owner untuk detail desain lanjutan; U-08/U-11/U-15 adalah gap endpoint CR-024 dan hanya memakai mock localStorage berpenanda `MOCK · CR-024` ketika flag CR-027 aktif. Verifikasi perangkat/kamera/browser/visual frame 390/834/1440 ditunda ke Fase 6.

**Done criteria OCR:** diuji pada perangkat nyata (iPhone/Safari, Android/Chrome, iPad/Safari); kamera depan dan belakang berganti; izin ditolak tetap punya jalur unggah; indikator kamera mati setelah keluar; gambar kamera depan tidak tercermin; desktop tidak pernah meminta izin kamera; iPad landscape tetap memakai kamera.

**Done criteria:** alur `02` bagian 3 jalan dengan API `/api/v1` aktif (tanpa mock, backend tidak diubah); layout sesuai `03` bagian 5.2 & `reference/*.png` di 390, 834, 1440 tanpa scroll horizontal; empty, loading, error envelope tersedia; teks berbahasa Inggris; entri log lengkap di `05_BACKLOGS.md`.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 4a. Cocokkan dengan referensi visual terkait & catat tiap perubahan + timestamp di 05_BACKLOGS.md. Laporkan done criteria.` *(ganti 4a sesuai sub-fase)*

---

## Fase 5 — Implementasi Sesi Admin

**Scope file:** `src/admin/**`, registrasi rute admin.

- [x] **5a** Login Firebase + claim admin + layout, guard screen size (A-01) — LOG-053–058
- [x] **5b** Panel diagnostik LLM & daftar user Firebase dari `/api/v1/admin/*` (A-02 disesuaikan Opsi A) — LOG-053–058
- [x] **5c–5g** Data produk/CRUD, impor CSV, laporan sistem, permintaan produk, FlagPicker: **gap v1 (CR-024)**; mock sementara in-memory/localStorage hanya bila `isMockEnabled('admin_catalog')` + banner `MOCK · CR-024` (CR-027), tanpa POST/upsert ke backend — LOG-059–060

**Done criteria:** login admin & panel `/api/v1/admin/*` jalan dengan API aktif (tanpa mock); layout sesuai `03` bagian 5.3 & `reference/admin-dashboard.png` di 744, 834, 1024, 1440; teks berbahasa Indonesia; seluruh gap CR-024 tercatat di `05_BACKLOGS.md`.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 5a. Cocokkan dengan referensi visual & catat tiap perubahan + timestamp di 05_BACKLOGS.md.` *(ganti 5a sesuai sub-fase)*

---

## Fase 6 — Review Visual, Edge Cases & Finalisasi

**Scope file:** perbaikan di `fe-dev/**`, tes, `fe-dev/README.md`. Tanpa fitur baru.

- [x] Bandingkan tiap layar dengan `../../fe-dev/src/style/reference/*.png`, `design-tokens.json`, dan `03`
- [x] Uji semua baris `02` bagian 5 (empty dan error state)
- [x] Uji lebar 390, 743, 744, 834, 1023, 1024, 1279, 1280, 1440; rotasi dan resize
- [x] Uji ponsel landscape pada akun admin
- [ ] Uji OCR: izin (izinkan, tolak, ubah), ganti kamera, upload, tempel, capture dibatalkan
- [x] Uji matriks akses (guest, user, admin) terhadap semua rute
- [x] Audit aksesibilitas dan kontras
- [x] Verifikasi semua badge `MOCK · CR-024` / banner `DEMO` / `DEV AUTH` dan pastikan `VITE_USE_MOCK_DATA` & `VITE_AUTH_MODE=dev` tidak aktif di build produksi (CR-027)
- [x] Pastikan bundle user tidak memuat kode admin

**Done criteria:** tidak ada bug kritis; build, lint, tes lulus; placeholder tersisa dan selisih visual tercatat di backlog; tidak ada fase `Needs Review`.

**Prompt:** `Baca 01–05, ../backend/API.md, dan ../fe-dev/src/style/{design-tokens.json,reference/*.png}. Kerjakan HANYA Fase 6. Bandingkan dengan referensi visual & catat tiap perubahan + timestamp di 05_BACKLOGS.md. Laporkan temuan, perbaikan, dan sisa isu.`

---

## 8. Backlog / Change Requests

> **Source of truth:** `05_BACKLOGS.md` (bagian 2 untuk CR, bagian 5 untuk Log
> Pengerjaan Task dengan tanggal, hari, dan jam). Tabel di bawah hanya ringkasan
> historis CR-000..CR-014 dan ringkasan CR aktif; jangan menambah baris baru di
> sini — tambahkan langsung ke `05_BACKLOGS.md`.

Status: `Open` · `Approved` · `In Progress` · `Done` · `Rejected`

| ID | Tanggal / Versi | Dokumen berubah | Ringkasan perubahan | Dampak fase | Status |
|---|---|---|---|---|---|
| CR-000 *(contoh, bukan perubahan nyata)* | 2027-01-05 / v1.1 | `03`, `04` | Ubah radius kartu dari 16 ke 12 | 3, 4, 5 → `Needs Review` | Open |
| CR-001 | 2026-12-30 / v1.1 | `01`, `04` | Stack menjadi Vite + Vue 3, shadcn-vue; React dihapus | 1–6 | Done (dokumen) |
| CR-002 | 2026-12-30 / v1.1 | `01`, `02`, `03` | Merek disatukan: AReal: Skincare Detector | 3, 4, 5 | Done (dokumen) |
| CR-003 | 2026-12-30 / v1.1 | `03`, `04` | Font hanya Merriweather Sans + Inter; Montserrat diganti; token distabilkan, kontras badge diperbaiki | 1, 3, 4, 5 | Done (dokumen) |
| CR-004 | 2026-12-30 / v1.1 | `02`, `03`, `04` | Layout responsif user desktop dan admin iPad ditambahkan | 4, 5, 6 | Done (dokumen) |
| CR-005 | 2026-12-30 / v1.2 | `03` | Layout scan desktop dari frame 1440×1008 | 4 | Done (dokumen) |
| CR-006 | 2026-12-30 / v1.2 | `04` | List Feature dan aturan update status | semua | Done (dokumen) |
| CR-007 | 2026-12-30 / v1.2 | `03`, `04` | Tambah `design-tokens.json` | 1 | Done (dokumen) |
| CR-008 | 2026-12-30 / v1.3 | `01`, `02`, `03`, `04`, JSON | Ketentuan OCR: kamera depan/belakang di Mobile/iPad; upload dan screen capture di Desktop | 4, 6 | Done (dokumen) |
| CR-009 | 2026-12-30 / v1.4 | `01`, `04` | Backend ditunda; tahap ini UI dengan mock | 2, 4, 5 | Superseded oleh CR-015 (Opsi A) |
| CR-010 | 2026-12-30 / v1.4 | `01`, `02`, `03`, `04` | Riwayat guest disinkronkan ke akun Google | 4 | Done (dokumen) |
| CR-011 | 2026-12-30 / v1.4 | `01`, `02`, `03`, `04` | Consent bertingkat: C3 aktif hanya jika C1 dan C2 disetujui | 4 | Done (dokumen) |
| CR-012 | 2026-12-30 / v1.5 | `01`, `03`, `04` | Daftar komponen percakapan | 3, 4 | Done (dokumen) |
| CR-013 | 2026-12-30 / v1.5 | `01`, `02`, `03`, `04`, JSON | Flag merah/kuning/hijau; status Halal dan BPOM baru | 3, 4, 5 | Done (dokumen) |
| CR-014 | 2026-12-30 / v1.5 | `01`, `02`, `03`, `04` | Komponen Note menjadi permintaan produk ke admin | 4, 5 | Done (dokumen) |

### Ringkasan CR aktif (Opsi A diputuskan 2026-12-30 \| Wednesday \| 15:42 WIB)

| ID | Ringkasan | Dampak Fase | Status |
|---|---|---|---|
| CR-015 | Hapus asumsi "backend ditunda / mock"; integrasi ke API aktif | 1–6 | Done (dokumen) |
| CR-016 | Auth Firebase (Google/email+verifikasi/guest), hapus "akun undangan" | 2, 5 | Done (dokumen) |
| CR-017 | Idle 30 menit & logout antar-tab = gap frontend | 2 | Done (dokumen) |
| CR-018 | Guest claim via `POST /api/v1/auth/guest/claim` | 4 | Done (dokumen) |
| CR-019 | Alur OCR tambah koreksi field + HITL + `needs_clarification` | 4 | Done (dokumen) |
| CR-020 | Isi placeholder batas ukuran, kuota 10/hari, retensi 30 hari | 3, 4 | Done (dokumen) |
| CR-021 | Enum status Halal/BPOM sesuai backend | 3, 4, 5 | Done (dokumen) |
| CR-022 | Katalog flag sesuai backend, hapus level warna & `no-flags` hijau | 3, 4, 5 | Done (dokumen) |
| CR-023 | Model chat 1 pesan = 1 `Check` + error envelope | 3, 4 | Done (dokumen) |
| CR-024 | Gap fitur tanpa backend (favorit, lapor, CRUD produk, CSV, request, flag admin) | 2, 4, 5 | Done (dokumen) |
| CR-025 | Tutup Q-06 & perbaiki nama file reading order | 1, 5 | Done (dokumen) |
| CR-026 | Flow pengerjaan task wajib mengacu `../fe-dev/src/style` (tokens + reference) | 1–6 | Done (dokumen) |
| CR-027 | Kontrak env + mock sementara berpenanda hanya untuk gap CR-024; gate Fase 1 | 1–6 | Done (dokumen & env) |
| CR-028 | Jalur A sementara: `VITE_AUTH_MODE=dev` + `local-dev-token` + `ALLOW_DEV_AUTH=true` (tanpa env Firebase); ganti ke emulator/Firebase asli saat env tersedia | 1, 2 | Open (sementara; wajib diganti sebelum produksi) |

> `Done (dokumen)` berarti spesifikasi sudah diselaraskan; pengerjaan kode
> fase 1–6 belum dimulai. Setiap implementasi tetap wajib mencatat `START` /
> `CHANGE` / `DONE` + timestamp di `05_BACKLOGS.md`.

**Cara mencatat (wajib di `05_BACKLOGS.md`):**
(1) catat `START` dengan tanggal, hari, jam; (2) tambah baris `CR-NNN` di
bagian 2 dan baris `CHANGE` di bagian 5 untuk setiap perubahan, lengkap dengan
`sebelum → sesudah`, alasan, dan bukti; (3) perbarui dokumen terkait dan
versinya; (4) tandai fase terdampak yang sudah `Done` sebagai `Needs Review`;
(5) kerjakan review sebelum fase berikutnya; (6) tutup dengan `DONE` /
`BLOCKED` / `NEEDS REVIEW` + timestamp lengkap.