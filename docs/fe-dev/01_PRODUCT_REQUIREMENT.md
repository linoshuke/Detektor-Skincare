# 01 — Product Requirements Document: AReal: Skincare Detector

| | |
|---|---|
| Versi | 1.5 (30 Des 2026) |
| Nama produk | **AReal: Skincare Detector** |
| Sumber desain | [Figma, halaman `UI/UX Detector`, node `24:8`](https://www.figma.com/design/WWQvrPJj5Gmvu5Zge2Bx11/Pixel-Commit-Pet---Electron-UI-Kit?node-id=24-8) |
| Eksekutor | Big Pickle Open Code |

> **AI agent:** sebelum menulis atau mengubah kode, baca `01` → `02` → `03` → `04` → `05` (jika ada). Aturan lengkap ada di `04-todo.md`.

## 1. Ringkasan produk

**AReal: Skincare Detector** (halaman Figma `UI/UX Detector`) adalah aplikasi pemeriksa produk skincare: pengguna bertanya atau memindai label untuk melihat komposisi, status BPOM, status Halal, dan masa pakai (PAO). Admin mengelola data produk dan menindaklanjuti laporan error.

Merek **AReal** berlaku untuk sisi user dan admin. Admin memakai sublabel "Admin Console". Teks "SkinCheck AI" di Figma **diganti** menjadi AReal, termasuk copyright. Email contoh `@skincheck.id` hanya placeholder.

## 2. Tujuan

- User memahami isi produk skincare dengan cepat lewat chat atau pindai.
- Admin menjaga data produk tetap akurat, termasuk impor massal CSV.
- Satu aplikasi, satu sistem auth, dua pengalaman yang dipisah berdasarkan role.

## 3. Aturan teknis

| Topik | Aturan |
|---|---|
| Repo | Satu monorepo untuk backend dan frontend |
| Frontend | Seluruh kode di `fe-dev/` |
| Stack | **Vite + Vue 3** (`<script setup>`), Vue Router, Pinia, Tailwind CSS, `shadcn-vue` bila perlu |
| Bahasa kode | TypeScript *(asumsi)*, komponen `.vue` |
| Font | Merriweather Sans dan Inter saja |
| Backend | **Sudah aktif (`../backend/API.md`, `/api/v1`)**. Frontend mengonsumsi API nyata (Firebase Auth + Bearer token), tanpa mock; backend tidak diubah |
| Acuan visual | `../fe-dev/src/style/design-tokens.json` dan `../fe-dev/src/style/reference/*.png` (dari root `docs/`; dari `docs/fe-dev/` → `../../fe-dev/src/style/`) |

**Stack:** hanya Vue. Jangan menambahkan React atau pustaka khusus React (termasuk shadcn/ui versi React).

## 4. Role, auth, dan hak akses

**Satu auth (Firebase JS SDK) untuk semua role.** Role berasal dari server (`GET /api/v1/me` → `is_admin`, `is_guest`, `claims`), tidak boleh dipilih atau diubah di klien. API **tidak** menyediakan endpoint login/register/reset password (`../backend/API.md:64-67`).

| Identitas | Cara masuk (Firebase) | Role aplikasi |
|---|---|---|
| Guest | "Continue as guest" → `signInAnonymously` (lazy saat butuh simpan data, 2 app Firebase terpisah) | `user` (akses terbatas, `is_guest=true`) |
| User terdaftar | "Continue with Google" atau email + kata sandi + **verifikasi email wajib** (`403` bila belum) | `user` |
| Admin | Email + kata sandi via Firebase; `admin=true` atau `role=admin` pada custom claim (bukan akun undangan) | `admin` |

- Desain punya dua tampilan login (opener user dan `/admin/login`). Keduanya **harus** memakai Firebase JS SDK yang sama dan mengirim `Authorization: Bearer <Firebase ID token>`.
- Sesi admin berakhir setelah **30 menit tidak aktif** (tertulis di desain): **diterapkan di frontend saja**. Backend tidak punya idle timeout/revoke; token Firebase berlaku ~1 jam (`../docs/FIREBASE_AUTH.md:82-83`).
- "Super Admin" tampil di desain sebagai jabatan. Untuk v1 diperlakukan sama dengan `admin` (backend hanya mengenal claim `admin`).
- Guard di frontend mengatur tampilan. **Backend memeriksa role dengan `require_admin` hanya pada `/api/v1/admin/*`**; endpoint user tidak memblokir admin, dan `GET /api/v1/checks/{id}` mengizinkan admin membaca check user lain. Matriks di bawah adalah batasan UI yang ditegakkan frontend (gap server dicatat di CR-018/CR-024).

| Kemampuan | Guest | User | Admin |
|---|:-:|:-:|:-:|
| Chat, pindai produk | ✅ | ✅ | ❌ |
| Riwayat chat dan pindai | ✅ lokal di perangkat | ✅ di akun | ❌ |
| Simpan favorit | ❌ *(asumsi)* | ✅ | ❌ |
| Ajukan produk yang belum ada | ✅ | ✅ | ❌ |
| Kelola permintaan produk dan flag | ❌ | ❌ | ✅ |
| Kirim laporan error | `*[Q-04]*` | ✅ | ❌ |
| Dashboard, CRUD produk, impor CSV | ❌ | ❌ | ✅ |
| Tindak lanjut laporan | ❌ | ❌ | ✅ |

> **Catatan Opsi A:** favorit, laporan error, permintaan produk, dashboard/CRUD produk, impor CSV, dan tindak lanjut laporan **tidak memiliki endpoint backend** saat ini; fitur-fitur itu tidak diimplementasikan dengan mock di v1 dan dicatat sebagai gap di `05_BACKLOGS.md` CR-024. Backend tidak diubah.

## 5. Aturan screen size

| Role | Mobile | iPad | Desktop |
|---|:-:|:-:|:-:|
| `user` | ✅ | ✅ | ✅ |
| `admin` | ⛔ diblokir | ✅ | ✅ |

Semua layout wajib responsif (`03` bagian 5). Breakpoint: mobile `< 744px`, iPad `744–1279px`, desktop `≥ 1280px`. Frame acuan: 390, 834, 1440.

**Guard admin:** lolos hanya jika lebar viewport `≥ 744px` **dan** sisi terpendek layar perangkat `≥ 744px`, supaya ponsel landscape tidak lolos. Jika gagal, tampilkan layar "Panel Admin hanya tersedia di iPad dan Desktop" dengan tombol **Keluar**. Jangan merender atau mengambil data admin. Sesi tidak dihapus otomatis.

## 6. Kebutuhan fungsional

### User
| ID | Fitur | Kriteria utama |
|---|---|---|
| U-01 | Opener dan consent | Consent bertingkat (6.2) wajib lengkap sebelum masuk sebagai guest atau Google; disimpan lokal perangkat (gap server CR-024) |
| U-14 | Sinkronisasi riwayat guest | Saat guest login Google/email, panggil `POST /api/v1/auth/guest/claim` (6.3) |
| U-02 | Login Google, guest, logout | Firebase JS SDK (Google / email+sandi+verifikasi / Anonymous); guest dapat login kemudian dari menu akun |
| U-03 | Beranda chat | Saran pertanyaan, kolom input, disclaimer AI selalu terlihat; `POST /api/v1/chats` |
| U-04 | Lampiran | Sheet berisi Photos, OCR Camera, PAO Shelf Life, BPJPH & BPOM Check, Ingredients Check; validasi 8 MB / 20 MP / kuota 10 per hari (6.1) |
| U-05 | Pindai produk (OCR) | Mode Photo atau Barcode; upload → **koreksi field OCR** → analisis (`/checks/ocr-scans` → `PATCH` → `/checks`) + HITL bila `pending_hitl` |
| U-12 | Pindai dengan kamera (Mobile, iPad) | Kamera depan dan belakang, tombol ganti kamera, penanganan izin |
| U-13 | Pindai dari gambar (Desktop) | Upload gambar/screenshot atau screen capture, tanpa kamera |
| U-06 | Hasil analisis | `reply`, `follow_ups`, `verdict`, `report.ingredients`, flag (6.4), `GoodToKnow`, `AskNext` (`03` 8.1) |
| U-15 | Permintaan produk (komponen Note) | **Gap v1 (CR-024)** — tidak ada endpoint backend |
| U-16 | Komponen percakapan | Varian pesan user, jawaban AI, dan composer dipetakan ke field `turn`/`report` (`03` bagian 8.1) |
| U-07 | Library | Riwayat teks/verdict dari `GET /api/v1/checks` & `GET /api/v1/chats`; **foto OCR tidak disajikan ulang oleh API** |
| U-08 | Favorites | **Gap v1 (CR-024)** — tidak ada tabel/endpoint favorit |
| U-09 | Riwayat chat | `GET /api/v1/chats` → daftar session dengan `last_turn`; detail via `GET /api/v1/chats/{id}` |
| U-10 | Settings akun | Isi detail: `*[Isi dari inspeksi Figma node-id=24-8]*`; backend hanya `GET /api/v1/me` (baca) |
| U-11 | Laporan error | **Gap v1 (CR-024)** — tidak ada tabel/endpoint laporan |

### Admin
| ID | Fitur | Kriteria utama |
|---|---|---|
| A-01 | Login admin | Email, kata sandi, "Ingat perangkat ini", "Lupa kata sandi?" |
| A-02 | Dashboard | **Gap v1 (CR-024)** — backend `/api/v1/admin/*` hanya menyediakan diagnostik LLM & daftar user Firebase (`llm/status`, `llm/ping`, `llm/models`, `llm/calls`, `users`) |
| A-03 | Data produk | **Gap v1 (CR-024)** — tidak ada tabel `products` |
| A-04 | Tambah, ubah, hapus produk | **Gap v1 (CR-024)** |
| A-07 | Permintaan produk | **Gap v1 (CR-024)** |
| A-08 | Flag bahan | **Gap v1 (CR-022, CR-024)** — flag berasal dari string backend, bukan entitas CRUD |
| A-05 | Impor CSV | **Gap v1 (CR-024)** |
| A-06 | Laporan sistem | **Gap v1 (CR-024)** |

### 6.1 Ketentuan OCR

| Perangkat | Sumber gambar |
|---|---|
| Mobile, iPad (termasuk tablet Android) | Kamera depan dan belakang; unggah dari galeri |
| Desktop | Upload file, drag & drop, tempel screenshot (Ctrl/Cmd+V), screen capture. **Tanpa kamera** |

- **Jenis perangkat tidak ditentukan dari lebar layar.** iPad landscape bisa ≥ 1280px dan jendela desktop bisa sempit. Anggap Mobile/iPad jika user agent Android, iPhone, iPad, iPod, atau Macintosh dengan `maxTouchPoints > 1`. Selain itu Desktop. Layout tetap mengikuti breakpoint.
- Kamera default adalah **belakang** (`environment`). Jika tidak ada, pakai kamera yang tersedia.
- Tombol ganti kamera hanya muncul jika ada lebih dari satu kamera.
- Izin kamera diminta saat user membuka pindai, bukan saat aplikasi dimuat. Jika ditolak, unggah gambar tetap tersedia.
- Kamera dan screen capture memerlukan HTTPS (atau `localhost`).
- Stream dimatikan saat keluar dari layar pindai, setelah screen capture, dan saat tab tidak aktif.
- Pratinjau kamera depan boleh dicerminkan, tetapi **gambar yang dikirim ke OCR tidak boleh tercermin**.
- Screen capture hanya mengambil satu frame atas pilihan user. Tidak ada perekaman.
- Format: **JPEG, PNG, WEBP** (415 untuk format lain; **HEIC tidak didukung**). Batas dari backend: **8 MB, 20 megapiksel, 20 detik**; server resize ke sisi terpanjang 2048 px, flatten alpha, simpan JPEG q85 ≤1,5 MB.
- Kuota upload sukses: **10 per user per hari kalender WIB** (`429 + Retry-After`); file OCR disimpan 30 hari, **API tidak menyajikan kembali file gambar**. Detail: `../backend/API.md:199-203`, `../backend/app/config.py:55-63`.
- Gambar hanya dikirim setelah user mengonfirmasi pratinjau, lalu **wajib ditampilkan untuk koreksi field OCR sebelum analisis**.

### 6.2 Consent bertingkat

| Checkbox | Lokasi | Isi |
|---|---|---|
| C1 | Modal | Disclaimer: informasi referensi, bukan nasihat medis |
| C2 | Modal | Sumber data dan lisensi: BPOM, BPJPH, Open Beauty Facts (ODbL) |
| C3 (gabungan) | Opener | "I understand and accept all the consent" |

- C3 **hanya** tercentang jika C1 **dan** C2 disetujui. Satu saja tidak cukup.
- C3 adalah nilai turunan (`C1 && C2`), tidak disimpan atau diubah terpisah.
- Menekan C3 saat belum lengkap membuka modal; tidak mencentang C1/C2 otomatis.
- "Continue with Google" dan "Continue as guest" nonaktif sampai C3 tercentang.
- Persetujuan disimpan **lokal di perangkat beserta versi teks consent**. Jika teksnya berubah, minta persetujuan ulang. Belum ada endpoint sync consent ke akun (CR-024).

### 6.3 Riwayat guest ke akun Google
- Guest memakai Firebase Anonymous Auth; `checks`, `chat_sessions`, dan `ocr_scans` dimiliki UID guest di server.
- Saat login ke akun nyata (Google/email terverifikasi), client memanggil **`POST /api/v1/auth/guest/claim`** dengan `{"guest_token": "<ID token anonymous>"}`.
- Backend memindahkan kepemilikan data dalam satu transaksi, menulis tombstone `claimed_guest_uids`, lalu menghapus akun anonymous (`guest_account_deleted`); idempoten, retry aman.
- Setelah tombstone ada, token guest lama ditolak `401 "Guest session has already been claimed"`. Bila `guest_account_deleted:false`, pertahankan sesi guest dan ulangi klaim.
- Sebelum login, tampilkan: "Your guest history will be added to this account."
- Setelah logout, riwayat akun tidak tertinggal di perangkat. Detail: `../backend/API.md:70-108`, `../docs/FIREBASE_AUTH.md:27-60`.

### 6.4 Flag bahan dan status produk (kontrak backend aktif)

**Status produk** — berasal dari `report.halal.status`, `report.bpom.status`, dan `verdict.halal` / `verdict.bpom` (`../backend/agent/schemas.py:56-87`, `../backend/API.md:180`):

| Jenis | Nilai enum backend | Catatan UI |
|---|---|---|
| Halal (BPJPH) | `verified` · `label_only` · `not_found` · `unknown` · `needs_review` · `cert_expired` | `certificate_no` opsional; **tidak ada** `haram`/`unverified` |
| BPOM | `verified` · `not_found` · `unknown` · `needs_review` | `notification_no` opsional; **tidak ada** `registered`/`revoked` |
| Compare | `per_side` | Tampilkan per sisi dari `verdict.comparison` |

Filter riwayat `GET /api/v1/checks?halal_status=` hanya menerima 6 nilai Halal di atas. `unknown` / `not_found` / `needs_review` ditampilkan sebagai **"Belum terverifikasi"** (kuning), bukan klaim Haram/Revoked. `label_only` dan `cert_expired` juga memakai kuning dengan teks penjelas.

**Flag bahan** — string dari `report.ingredients[].flags`, `report.ingredients[].families`, dan `verdict.ingredient_flags` (sumber: `../backend/agent/tools/ingredients.py:364-381`, `../backend/data/ingredient_flags_cureskin.json`, `../backend/data/ingredient_families.json`):

| Kelompok | Nilai |
|---|---|
| Flag dari classifier | `fragrance/perfuming`, `alcohol_check`, `peg`, `paraben`, `sulfate`, `formaldehyde_releaser_check`, `comedogenic_<N>/5` |
| Overlay / family | `fungal-acne`, `pregnancy-caution`, `eu-allergens`, `fragrance`, `essential-oils`, `drying-alcohol`, `sulfates`, `silicones`, `parabens`, `mi-mci`, `formaldehyde-releasers`, `mineral-oil`, `lanolin`, `chemical-uv-filters` |

Aturan:
- Backend **tidak** menyediakan `level` (`red|yellow|green`), `reason`, atau `source` per flag, dan tidak ada CRUD flag admin (CR-022, CR-024).
- `families=[]` dengan `family_source="unknown"` adalah **abstain, bukan "aman"**; **jangan** dirender sebagai "No known flags" hijau.
- Tampilkan semua flag apa adanya sebagai teks + kategori turunan UI yang didefinisikan di `03` bagian 8.2 (bukan dari payload backend), disertai `evidence` jika tersedia.
- Jawaban bersifat referensi, bukan nasihat medis (`verdict.note`).

### 6.5 Permintaan produk
- **Gap v1 (CR-024):** tidak ada tabel/endpoint permintaan produk di backend; komponen `ProductRequestNote` tidak diimplementasikan pada Opsi A.
- Desain asli (dicatat sebagai backlog untuk v1.1): muncul saat data tidak ditemukan/`unknown`, berisi nama, brand, nomor BPOM, catatan, foto; status `Baru` → `Diproses` → `Ditambahkan` / `Ditolak`; menggantikan "How did your skin react?".

## 7. Non-fungsional

- Aksesibilitas: target WCAG 2.1 AA, navigasi keyboard, target sentuh ≥ 44px.
- Bahasa mengikuti desain: sisi user **Inggris**, sisi admin **Indonesia**. Simpan teks di file terpisah.
- Kode admin di-*lazy load*, tidak ikut terunduh oleh user.
- Foto dan data kulit/kehamilan bersifat sensitif: jangan masuk log atau analytics.

## 8. Di luar cakupan v1 (Opsi A)

Backend **tidak diubah**; frontend mengonsumsi `/api/v1` yang sudah ada. Di luar cakupan v1: fitur tanpa endpoint (favorit, laporan error, permintaan produk, dashboard/CRUD produk, impor CSV, flag admin, consent server, idle timeout/revoke server — `05_BACKLOGS.md` CR-024), aplikasi native, dark mode (ada label "Light Mode" di sidebar tetapi desain gelap tidak ditemukan), dan manajemen akun admin.

## 9. Pertanyaan terbuka

Jangan diasumsikan diam-diam. Jawaban dicatat di `05_BACKLOGS.md`.

| ID | Pertanyaan | Keputusan / Default |
|---|---|---|
| Q-04 | Batasan guest untuk favorit dan lapor (riwayat sudah diputuskan, 6.3) | Fitur favorit & lapor = gap v1 (CR-024) |
| Q-06 | Alur lupa kata sandi | **Ditutup:** Firebase `sendPasswordResetEmail` (`../docs/FIREBASE_AUTH.md:17-25`, `../apps/web/src/pages/ForgotPasswordPage.tsx`) |
| Q-08 | Ejaan "BPJH" di sebagian desain | Pakai "BPJPH" |