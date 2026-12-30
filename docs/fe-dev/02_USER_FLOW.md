# 02 — User Flow: AReal: Skincare Detector

Versi 1.5 (30 Des 2026) · Router: Vue Router

> **AI agent:** baca `01` dulu, lalu file ini, kemudian `03` → `04` → `05` (jika ada).

## 1. Peta rute *(usulan)*

| Rute | Akses | Frame Figma |
|---|---|---|
| `/welcome` | publik | `243:2180` |
| `/` dan `/chat/:id` | guest, user | `243:2812`, `243:4143`, `243:4559`, `264:3479` |
| `/scan` | guest, user | `243:2813` |
| `/library` | guest, user | `265:3484`, `267:3753` |
| `/favorites` | user | `267:3965`, `267:4056` |
| `/settings` | user | `*[Isi dari inspeksi Figma node-id=24-8]*` |
| `/admin/login` | publik | `272:3265` |
| `/admin` | admin | `272:4566` |
| `/admin/products` | admin | `272:3329` |
| `/admin/reports` | admin | `272:4223` |
| `/admin/requests` | admin | belum didesain |
| `/forbidden` | semua | belum didesain |

## 2. Auth dan guard

```mermaid
flowchart TD
  A[Buka rute] --> B{Sesi sudah dicek?}
  B -- belum --> L[Loading, jangan render halaman] --> B
  B -- ya --> C{Rute admin?}
  C -- ya --> D{Ada sesi?}
  D -- tidak --> E[/admin/login/]
  D -- ya --> F{role = admin?}
  F -- tidak --> G[/forbidden/]
  F -- ya --> H{Layar iPad atau Desktop?}
  H -- tidak --> I[Layar blokir mobile]
  H -- ya --> J[Halaman admin]
  C -- tidak --> K{Guest atau user?}
  K -- tidak ada --> W[/welcome/]
  K -- admin --> M[/admin/]
  K -- ya --> N[Halaman user]
```

Urutan guard: **sesi → role → screen size**. Sesi diverifikasi lewat Firebase ID token + `GET /api/v1/me` (`is_admin`, `is_guest`); idle timeout admin 30 menit dan sinkron logout antar-tab diterapkan di frontend (gap server, CR-017). Setelah login, `admin` diarahkan ke `/admin` dan `user` ke `/`. Parameter `returnTo` hanya dipakai jika path internal dan sesuai role.

## 3. Alur user

### 3.1 Onboarding dan consent
```mermaid
flowchart TD
  A[Opener] --> B{C1 dan C2 disetujui?}
  B -- belum --> C[Tap C3 atau View full license] --> D[Modal: C1 dan C2]
  D --> E{Keduanya dicentang?}
  E -- belum --> F[Agree and continue nonaktif]
  F -- tutup modal --> A
  E -- ya --> G[Agree and continue] --> H[C3 tercentang, tombol masuk aktif]
  B -- ya --> H
  H --> I[Continue with Google / email+sandi + verifikasi email]
  H --> J[Continue as guest - signInAnonymously]
  I --> K[Beranda chat]
  J --> K
```
Menutup modal sebelum menekan "Agree and continue" tidak menyimpan persetujuan. Consent disimpan lokal beserta versi teks (belum ada sync server, CR-024).

### 3.1.1 Guest login Google dan sinkronisasi riwayat (server-side claim)
```mermaid
flowchart TD
  A[Guest memilih Login with Google / email] --> B[Info: riwayat guest akan ditambahkan]
  B --> C{Login berhasil & email terverifikasi?}
  C -- tidak atau batal --> D[Tetap guest, data server utuh]
  C -- ya --> E[POST /api/v1/auth/guest/claim dengan guest_token]
  E --> F{Respons 200?}
  F -- ya --> G{guest_account_deleted?}
  G -- true --> H[signOutGuest, tampilkan riwayat akun, toast sukses]
  G -- false --> I[Simpan sesi guest, tandai pending, tombol Retry] --> E
  F -- 401/403 terminal --> J[signOutGuest, lanjut ke akun]
  F -- 429/5xx/network --> I
```

### 3.2 Chat dan pindai
```mermaid
flowchart TD
  A[Beranda] --> B[Ketik atau pilih saran]
  A --> C[Tombol +] --> S[Sheet atau popover lampiran] --> D
  A --> D[Scan a product]
  D --> E{Jenis perangkat}
  E -- Mobile atau iPad --> M[Alur kamera 3.2.1]
  E -- Desktop --> U[Alur gambar 3.2.2]
  M --> P[Pratinjau]
  U --> P
  P -- ulangi --> E
  P -- pakai --> O[POST /api/v1/checks/ocr-scans - cek kuota 10/hari]
  O --> H{Terbaca & kuota tersedia?}
  H -- tidak / 429 --> I[Error: ulangi atau input manual] --> E
  H -- ya --> C2[PATCH /api/v1/checks/ocr-scans/id - koreksi field wajib]
  C2 --> C3[POST /api/v1/checks/ocr-scans/id/checks]
  C3 --> X2{status check?}
  X2 -- pending_hitl --> Y[POST /api/v1/checks/id/select-candidate] --> J
  X2 -- needs_clarification --> Z[Permintaan klarifikasi produk] --> B
  X2 -- completed / failed --> J[Hasil: reply, follow_ups, verdict, report]
  B --> J
  J --> K[Tanya lanjutan; favorit & permintaan produk = gap v1]
```

#### 3.2.1 Kamera (Mobile, iPad)
```mermaid
flowchart TD
  A[Buka pindai] --> B{Konteks aman dan API kamera ada?}
  B -- tidak --> X[Pesan + unggah gambar]
  B -- ya --> C{Izin kamera}
  C -- belum ditanya --> D[Penjelasan singkat lalu dialog browser] --> C
  C -- ditolak --> E[Panduan aktifkan izin + Coba lagi + unggah]
  C -- diizinkan --> F{Kamera tersedia?}
  F -- tidak ada atau sedang dipakai --> X
  F -- ya --> G[Preview kamera belakang]
  G -- Switch camera --> H[Hentikan stream, buka kamera lain] --> G
  H -- gagal --> R[Kembali ke kamera sebelumnya + toast]
  R --> G
  G -- Shutter --> I[Ambil foto, hentikan stream, pratinjau]
```
Mode Barcode memakai stream dan tombol ganti kamera yang sama.

#### 3.2.2 Gambar (Desktop)
```mermaid
flowchart TD
  A[Buka pindai] --> B{Sumber}
  B --> C[Pilih file atau drag and drop]
  B --> D[Tempel screenshot]
  B --> E[Capture screen]
  E --> F{User memilih layar atau jendela?}
  F -- batal --> A
  F -- ya --> G[Ambil satu frame, hentikan capture]
  C --> V{Format dan ukuran valid?}
  D --> V
  G --> V
  V -- tidak --> W[Pesan error] --> A
  V -- ya --> P[Pratinjau]
```
Jika browser tidak mendukung screen capture, tombolnya disembunyikan. Validasi dari backend: JPEG/PNG/WEBP, maks **8 MB / 20 MP / 20 detik**, kuota **10 upload sukses per hari WIB** (`429 + Retry-After`); API tidak menyajikan kembali file gambar.

### 3.3 Library, favorit, laporan
- **Sidebar:** New chat, Library, Favorite *(gap v1)*, Light Mode, Recent chats, Settings. Mobile: drawer. Tablet: rail 92px yang dapat diperluas. Desktop: sidebar tetap 280px, bisa diciutkan.
- **Library (Opsi A):** `GET /api/v1/checks` (riwayat pindai/teks + `halal_status`) dan `GET /api/v1/chats` (session + `last_turn`); detail turn via `GET /api/v1/checks/{id}`. **Foto OCR tidak ditampilkan** karena API tidak mengembalikan file gambar; "Reset semua data" → `DELETE /api/v1/me/data`.
- **Favorit:** **gap v1 (CR-024)** — tidak ada tabel/endpoint; sembunyikan atau tandai belum tersedia.
- **Menu akun:** Accounts Settings *(baca `GET /api/v1/me` saja)*, Report System Error *(gap v1)*, Login with Google / Login/Register (guest) via Firebase, Log-out (user) via `signOut`.
- **Lapor error:** **gap v1 (CR-024)** — alur asli ("What happened?" → "Where did it happen?" → foto → "Send report" → admin `Terbuka`) tidak memiliki endpoint; dicatat untuk v1.1.

## 4. Alur admin

> **Opsi A:** backend `/api/v1/admin/*` saat ini hanya `llm/status`, `llm/ping`,
> `llm/models`, `llm/calls`, `users` (diagnostik LLM + Firebase user). Seluruh
> alur 4.1–4.5 di bawah **tidak memiliki endpoint** dan ditandai gap v1
> (`05_BACKLOGS.md` CR-024); tidak diimplementasikan dengan mock.

### 4.1 Produk
```mermaid
flowchart TD
  A[Data Produk] --> B[Cari atau filter]
  A --> C[Tambah Produk]
  A --> D[Ikon edit] --> E[Modal Edit]
  C --> E
  E --> F[Simpan] --> A
  E --> G[Hapus Produk] --> H{Konfirmasi}
  H -- ya --> A
  H -- batal --> E
```

### 4.2 Impor CSV
```mermaid
flowchart LR
  A[Unggah] --> B{Format dan ukuran valid?}
  B -- tidak --> A
  B -- ya --> C[Validasi: total, valid, perlu diperbaiki]
  C --> D[Impor baris valid]
  C --> A
  D --> E[Selesai]
```
Layar "Selesai" belum ditemukan di Figma: `*[Isi dari inspeksi Figma node-id=24-8]*`.

### 4.3 Laporan sistem
`Terbuka` → `Diproses` → `Selesai`. Admin membaca detail dan bukti foto, menyimpan catatan, lalu mengubah status. Desain juga menampilkan tombol status yang bisa dipilih langsung; apakah status boleh mundur: `*[konfirmasi product owner]*`.

### 4.4 Permintaan produk (user ke admin)
```mermaid
flowchart TD
  A[Hasil: tidak ditemukan atau Unverified] --> B[Note: Request this product] --> C[Isi form] --> D{Valid?}
  D -- tidak --> C
  D -- ya --> E[Kirim: toast Request sent]
  E --> F[Admin: Permintaan Produk, status Baru]
  F --> G[Diproses]
  G --> H{Data bisa diverifikasi?}
  H -- ya --> I[Tambah ke database, form terisi awal] --> J[Status Ditambahkan]
  H -- tidak --> K[Status Ditolak dengan alasan]
```

### 4.5 Flag bahan
Admin membuka produk → pilih bahan → pasang flag → isi alasan dan sumber (wajib untuk merah dan kuning) → simpan. Flag tampil pada hasil analisis user.

## 5. Edge cases

| Area | Kondisi | Perilaku |
|---|---|---|
| Sesi | Kedaluwarsa atau idle 30 menit (admin) | Arahkan ke login sesuai area, tampilkan alasan |
| Sesi | Logout di tab lain | Semua tab ikut keluar |
| Role | User membuka `/admin/*` | `/forbidden`, tanpa kilasan konten admin |
| Screen | Admin mengecilkan jendela < 744px | Tampilkan blokir; isi form tetap tersimpan di memori saat diperbesar lagi |
| Screen | iPad diputar | Layout menyesuaikan, state tidak hilang |
| Screen | Resize melewati breakpoint saat drawer, sheet, atau modal terbuka | Komponen berganti bentuk tanpa kehilangan input |
| Screen | Admin tablet membuka detail laporan lalu melebar | Sheet menjadi panel detail, laporan terpilih tetap sama |
| Consent | Hanya C1 atau C2 dicentang | C3 tetap kosong, tombol lanjut dan masuk nonaktif |
| Consent | Modal ditutup | Tetap di opener, tidak ada yang disimpan |
| Consent | Versi teks berubah | Minta persetujuan ulang |
| Sync | Halaman ditutup saat klaim guest | Klaim idempoten di server; ulangi `POST /api/v1/auth/guest/claim` saat dibuka lagi |
| Sync | `guest_account_deleted:false` / `429` / `5xx` | Pertahankan sesi guest, tandai pending, tawarkan Retry |
| Sync | `401 "Guest session has already been claimed"` | Guest sudah diklaim; `signOutGuest`, lanjut ke akun |
| Kamera | Izin ditolak atau tidak ada kamera | Tawarkan unggah foto |
| Kamera | Izin diubah di pengaturan lalu user kembali | Cek ulang izin, mulai preview tanpa reload jika bisa |
| Kamera | Dipakai aplikasi lain | Pesan jelas, tombol coba lagi |
| Kamera | Hanya satu kamera | Sembunyikan tombol ganti |
| Kamera | Tab disembunyikan atau layar diputar | Hentikan/lanjutkan stream, sesuaikan rasio preview |
| Desktop | Clipboard tidak berisi gambar | Abaikan dengan pesan singkat |
| Desktop | Beberapa file sekaligus | Minta satu file |
| Pindai | Gagal di tengah ("Gagal memuat komposisi") | Pesan jelas, tombol coba lagi |
| Data | Produk tidak ditemukan / `unknown` / `not_found` | Tampilkan "Belum terverifikasi" (kuning); permintaan produk = gap v1 |
| Jaringan | Offline atau timeout | Error state dengan retry; teks input dipertahankan |
| Chat | Kirim ganda | Tombol kirim nonaktif selama proses |
| Upload | Foto terlalu besar / format salah / >20 MP | Tolak dengan pesan; **8 MB, 20 MP, JPEG/PNG/WEBP** (`415`/`422`) |
| Upload | Kuota 10/hari habis | Tampilkan sisa waktu dari `Retry-After` / `quota.reset_at` (00:00 WIB) |
| OCR | `503 "OCR service unavailable"` | Pesan jelas + tombol Coba lagi; upload gagal tidak hitung kuota |
| HITL | `pending_hitl` | Tampilkan `hitl.candidates`, kirim `selected_barcode` |
| Verdict | `needs_clarification` / `unknown` / `not_found` | Tampilkan "Belum terverifikasi" (kuning), **bukan** Haram/Revoked |
| API | `429` / `5xx` / error envelope `{detail, error:{code,request_id}}` | Error state dengan retry; tampilkan `detail`, simpan `request_id` untuk log; teks input dipertahankan |
| CSV / Request / Flag admin / Edit produk | — | **Gap v1 (CR-024)** — tidak ada endpoint, tidak diimplementasikan |
