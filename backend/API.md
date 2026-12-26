# API + CLI notes

## Menjalankan API

Postgres (disarankan):

```powershell
cd backend
docker compose up -d
uv run alembic upgrade head
uv run python scripts/migrate_legacy_data.py --owner-uid <FIREBASE_UID>
uv run uvicorn app.main:app --reload
```

Tanpa Docker, untuk smoke test lokal pakai SQLite:

```powershell
cd backend
$env:DATABASE_URL = "sqlite+pysqlite:///./.tmp_api.db"
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Dokumen interaktif: `http://127.0.0.1:8000/docs`.

> Firebase belum dikonfigurasi? Di `ENVIRONMENT=dev|local|test`, set `ALLOW_DEV_AUTH=true` untuk menerima bearer token lokal (UID = hash token). Untuk development admin tanpa token, set `AUTH_REQUIRED=false` **dan** `ALLOW_DEV_AUTH=true`. Keduanya ditolak di luar dev/local/test; produksi wajib mengkonfigurasi `FIREBASE_*` / `GOOGLE_APPLICATION_CREDENTIALS`.

Variabel penting lain ada di `.env.example`. Nama path sudah disatukan untuk API dan agent: `DATA_DIR`, `MODELS_DIR`, `LOGS_DIR`, `CACHE_DB_PATH`, `LLM_USAGE_DB_PATH` (awalan `AGENT_` tidak dipakai lagi).

## Endpoint

| Method | Path | Keterangan |
| --- | --- | --- |
| GET | `/healthz` | Process alive |
| GET | `/readyz` | Cek koneksi DB (503 jika gagal) |
| GET | `/api/v1/me` | Profil + status admin (`is_admin`) dan status guest (`is_guest`) dari token |
| POST | `/api/v1/auth/guest/claim` | Pindahkan riwayat guest ke akun yang sedang login dan hapus akun anonymous; idempoten |
| DELETE | `/api/v1/me/data` | Hapus permanen semua data milik user token + file OCR; idempoten |
| POST | `/api/v1/checks` | Jalankan agent; bisa return `pending_hitl` |
| GET | `/api/v1/checks?limit=20&offset=0&halal_status=verified` | Riwayat check milik user token; respons ringkas tanpa `report`, bisa difilter per status halal |
| POST | `/api/v1/checks/ocr-scans` | Upload satu JPEG/PNG/WEBP (dikompres + kuota 10/hari WIB), jalankan Tesseract lokal, ekstrak field label |
| GET | `/api/v1/checks/ocr-scans/quota` | Sisa kuota upload foto harian user (`{limit, used, remaining, reset_at}`) |
| PATCH | `/api/v1/checks/ocr-scans/{id}` | Simpan koreksi field OCR dari user |
| POST | `/api/v1/checks/ocr-scans/{id}/checks` | Jalankan analisis dari hasil OCR/koreksi user |
| GET | `/api/v1/checks/{id}` | Ambil check milik user |
| GET | `/api/v1/checks/{id}/events` | Riwayat event check |
| POST | `/api/v1/checks/{id}/select-candidate` | Lanjutkan HITL dengan `selected_barcode` |
| POST | `/api/v1/chats` | Buat session + turn pertama sekaligus (`201`, `{session, turn}` lengkap dengan `report`) |
| GET | `/api/v1/chats?limit=20&offset=0` | Recent chats milik user, tiap item memuat `last_turn` ringkas |
| GET | `/api/v1/chats/{id}` | Detail session + daftar turn ringkas (tanpa `report` penuh) |
| POST | `/api/v1/chats/{id}/messages` | Tambah pesan/turn baru (`201`, `{session, turn}` dengan `report`) |
| DELETE | `/api/v1/chats/{id}` | Hapus permanen session + semua turn dan event-nya; owner-only (`404` bila bukan pemilik) |
| GET | `/api/v1/admin/llm/status` | Admin: config + kuota LLM dari DB |
| POST | `/api/v1/admin/llm/ping` | Admin: ping Gemini |
| POST | `/api/v1/admin/llm/models` | Admin: daftar model Gemini |
| GET | `/api/v1/admin/llm/calls?limit=50` | Admin: riwayat `llm_calls` |
| GET | `/api/v1/admin/users?limit=50&page_token=...` | Admin: daftar user Firebase (`uid`, `email`, `method`, `created_at_ms`, `last_sign_in_at_ms`) + `next_page_token`; `method` dari `provider_data`, bukan provider login terakhir |

Semua `/api/v1/*` butuh `Authorization: Bearer <Firebase ID token>` kecuali `AUTH_REQUIRED=false`.
Token anonymous Firebase (`firebase.sign_in_provider == "anonymous"`) diterima sebagai
guest tanpa verifikasi email dan selalu `is_admin=false`. Admin jika claim `admin=true`
atau `role=admin` pada akun non-anonymous.

Web app memakai Firebase JavaScript SDK untuk register/login email-password, login
Google, reset password, dan Anonymous sign-in; API tidak menyimpan password dan tidak
menyediakan endpoint login. Akun `password` maupun `google.com` dengan email
terverifikasi diperlakukan sama sebagai akun nyata.
Setup lengkap ada di `../docs/FIREBASE_AUTH.md`.

## Guest (Firebase Anonymous Auth)

Guest dibuat otomatis lewat `signInAnonymously` hanya saat ada aksi yang perlu
menyimpan data. UID guest adalah UID Firebase biasa, sehingga kepemilikan `checks`,
`chat_sessions`, dan `ocr_scans` langsung memakai UID itu. Web app memakai dua app
Firebase terpisah agar sesi anonymous tidak hilang saat registrasi/login.

Saat login ke akun nyata, client memanggil:

```http
POST /api/v1/auth/guest/claim
Authorization: Bearer <ID token akun terverifikasi>
Content-Type: application/json

{"guest_token": "<ID token user anonymous>"}
```

Backend memverifikasi `guest_token`, memastikan provider-nya `anonymous`, lalu dalam
satu transaksi menulis tombstone `claimed_guest_uids` dan memindahkan `user_id` pada
`checks`, `chat_sessions`, dan `ocr_scans`. UID diambil dari token, bukan dari body.
Setelah transaksi commit, backend memanggil `firebase_admin.auth.delete_user(guest_uid)`
secara best-effort untuk menghapus akun anonymous Firebase. Respons `200`:

```json
{"claimed": {"checks": 2, "chat_sessions": 1, "ocr_scans": 0}, "guest_account_deleted": true}
```

`guest_account_deleted: false` berarti data sudah pindah tetapi penghapusan akun
anonymous gagal sementara (`UserNotFoundError` dianggap `true`); client menyimpan sesi
guest dan mengulang klaim. Retry dengan token guest yang sama mengembalikan angka `0`
dan mencoba hapus lagi. Bila `guest_uid == account_uid`, tidak ada penghapusan dan
`guest_account_deleted` bernilai `false`.

Setelah tombstone ada, token guest lama ditolak pada endpoint lain dengan
`401 "Guest session has already been claimed"`, termasuk untuk write baru. Endpoint klaim
sendiri tetap menerima token guest yang sudah diklaim agar retry penghapusan tetap dapat dilakukan.
Token guest tidak valid/kedaluwarsa -> `401`; bukan token anonymous -> `403`;
pemanggil guest atau akun belum verifikasi email -> `403`. Event tetap mengikuti
`check`, file OCR tidak dipindah, dan rate-limit bucket tidak ikut diklaim.

## Auth adapter development

Tidak ada endpoint login development. Pada `ENVIRONMENT=dev|local|test` dengan
`ALLOW_DEV_AUTH=true`, client lama dapat memakai bearer token acak yang stabil;
backend menjadikannya UID deterministik (`local:<hash-token>`). Jalur ini hanya
untuk development tanpa Firebase dan jangan dipakai di production. Web app saat ini
tidak lagi memakai token lokal tersebut; untuk pengujian guest di dev, aktifkan
Anonymous provider di Firebase Auth Emulator (atau Firebase Console).

## Format error

Semua error pada route API (termasuk 404 route tidak dikenal, 405, validasi, dan
exception tak terduga) memakai JSON dengan bentuk yang sama:

```json
{
  "detail": "Pesan aman untuk klien",
  "error": {
    "code": "RATE_LIMITED",
    "request_id": "8f2c..."
  }
}
```

- `detail` selalu string agar kompatibel dengan web app dan CLI.
- `error.request_id` sama dengan header respons `X-Request-ID`. ID dibuat server
  untuk setiap request (termasuk respons sukses) dan tidak diambil dari klien.
- Error validasi menambahkan `error.fields` berisi `{loc, message, type}` tanpa
  nilai `input` mentah.

| Status | `error.code` |
| --- | --- |
| 400 | `BAD_REQUEST` |
| 401 | `UNAUTHENTICATED` |
| 403 | `FORBIDDEN` |
| 404 | `NOT_FOUND` |
| 405 | `METHOD_NOT_ALLOWED` |
| 409 | `CONFLICT` |
| 413 | `PAYLOAD_TOO_LARGE` |
| 415 | `UNSUPPORTED_MEDIA_TYPE` |
| 422 | `VALIDATION_ERROR` |
| 429 | `RATE_LIMITED` |
| 500 | `INTERNAL_ERROR` |
| 503 | `SERVICE_UNAVAILABLE` |

Header penting dipertahankan pada respons error: `Retry-After` pada 429 (rate
limit, kuota OCR, dan batas request bersamaan), `Allow` pada 405, serta header
keamanan, CORS, dan `Cache-Control: no-store` pada 5xx. `Retry-After` dan
`X-Request-ID` diekspos lewat CORS.

- Exception tak terduga → 500 `"Internal server error"`; stack trace hanya masuk
  log server bersama `request_id`, method, dan path (tanpa query string/body).
- Error layanan OCR (Tesseract tidak tersedia, gagal, atau timeout) → 503
  `"OCR service unavailable"`; error input gambar tetap 422.
- `GET /healthz` dan `GET /readyz` mempertahankan bentuk health-check masing-masing
  (`{"status": ...}`), tetapi tetap membawa header `X-Request-ID`.

Respons daftar:

```json
{
  "items": [{"id": "uuid", "status": "completed", "source": "searched", "query": "cek ...", "verdict": {}, "created_at": "..."}],
  "limit": 20,
  "offset": 0,
  "next_offset": 20
}
```

`source` ada di item riwayat, detail check, dan turn chat: `scanned` untuk check yang dibuat dari OCR scan (`user_data.ocr_scan_id` diisi server), selain itu `searched` (query teks/chat). Klien tidak bisa mengirim `ocr_scan_id` sendiri.

Filter riwayat `halal_status` memakai nilai `verdict.halal`: `verified`, `label_only`, `not_found`, `unknown`, `needs_review`, `cert_expired`; UI "Verified" -> `verified` dan "Halal not found" -> `not_found`. Nilai lain menghasilkan `422`. Tanpa param, semua check (termasuk `compare` dengan `halal = "per_side"` dan check tanpa verdict) tetap muncul. Filter diterapkan sebelum paginasi sehingga `next_offset` tetap akurat.

## Chat session

Satu pesan user = satu `Check` (`turn`); tidak ada tabel `chat_messages`. Session dibuat otomatis pada pesan pertama lewat `POST /api/v1/chats` dengan body `{ "query": "...", "user_data": {} }`, sehingga tidak ada session kosong. Judul session diambil dari pesan pertama. `POST /api/v1/chats/{id}/messages` memakai body yang sama dan mengembalikan `201 {session, turn}`.

Semua endpoint chat (dan detail check milik user lain, termasuk untuk admin) mengembalikan `404` bila bukan pemiliknya. Check standalone dari `POST /api/v1/checks` tetap memiliki `session_id = null` dan tidak muncul di Recent chats. Detail `report` lengkap untuk sebuah turn diambil dari `GET /api/v1/checks/{turn.id}`; daftar session dan detail session hanya mengembalikan ringkasan turn.

Follow-up tanpa nama produk/brand/barcode/BPOM baru mewarisi **identitas produk saja** dari check `completed` terakhir di session yang bukan `compare` (`context_check_id`, `report.inherited_context`, dan `entities.product_identity_source = "conversation_context"`). Verdict, evidence, dan event lama tidak disalin; tool yang diminta dijalankan ulang. Pesan yang menyebut produk baru tidak mewarisi konteks. Konteks juga dipulihkan saat `POST /api/v1/checks/{turn.id}/select-candidate` pada turn chat.

### Narrative reply

Setiap turn/check menyertakan `reply` (teks jawaban percakapan) di level atas serializer, plus `follow_ups` (maks. 3 saran chip) dan di dalam `report`: `reply`, `reply_source` (`"llm"` atau `"template"`), `follow_ups`. Field ini selalu ada di check detail dan turn chat (lengkap); daftar ringkas memuat `reply` tanpa `report`.

- Verdict, evidence, dan status halal/BPOM tetap deterministik; LLM hanya membungkus hasil.
- `GEMINI_ENABLED=1` + key valid → `agent/narrative.py` meminta Gemini menulis 2–4 kalimat dari JSON report (kind `narrative`, kuota guard yang sama dengan admin LLM).
- Gemini nonaktif, error, kuota habis, atau output tidak lolos guard (kosong, >700 karakter, frasa terlarang seperti "dijamin"/"menyembuhkan"/"100% aman") → fallback ke template deterministik; request tidak gagal.
- Report lama tanpa `reply` dihitung fallback saat serialisasi.

Upload OCR dibatasi 8 MB, 20 megapiksel, dan 20 detik secara default. Server resize ke sisi terpanjang 2048 px, flatten alpha ke latar putih, lalu menyimpan JPEG q85 tanpa EXIF di `OCR_UPLOAD_DIR`; jika hasil > 1,5 MB kualitas/dimensi diturunkan bertahap (hard cap `OCR_MAX_STORED_BYTES`). Respons upload menyertakan `image` (`width`, `height`, `original_bytes`, `stored_bytes`) dan `quota`. API tidak menyajikan file gambar kembali. Hasil OCR wajib ditampilkan untuk koreksi user sebelum dijadikan bahan analisis.

Kuota upload foto: maksimal `OCR_UPLOAD_DAILY_LIMIT` (default 10) upload sukses per user per hari kalender WIB. Upload gagal (format salah, gambar invalid, OCR error) tidak dihitung. Upload ke-(limit+1) mengembalikan `429` dengan `Retry-After` detik menuju 00:00 WIB. `GET /api/v1/checks/ocr-scans/quota` mengembalikan `{limit, used, remaining, reset_at}`. Scan guest yang diklaim ke akun ikut dihitung.

Retensi file OCR: file gambar lebih tua dari `OCR_FILE_RETENTION_DAYS` (default 30, 0 = off) dihapus dan `storage_path` dikosongkan, tetapi `ocr_text`/`extracted` tetap disimpan. Scan tanpa `check_id` lebih tua dari 7 hari dihapus beserta filenya. Cleanup berjalan oportunistik maksimal sekali per 24 jam per proses saat upload.

## Hapus data

Semua hapus bersifat permanen (hard delete) tanpa soft delete; dialog konfirmasi ("Delete chat?" / "Cancel" / "Delete") ditangani frontend.

- `DELETE /api/v1/chats/{id}` menghapus session beserta seluruh turn `Check` dan `CheckEvent`-nya. Bukan pemilik (termasuk admin) atau session tidak ada -> `404`; panggilan kedua -> `404`. File OCR tidak disentuh. Respons `200`:
  ```json
  {"deleted": {"chat_sessions": 1, "checks": 2, "check_events": 4}}
  ```
- `DELETE /api/v1/me/data` untuk "Reset semua data" dan "Delete all" di Riwayat: menghapus semua `Check`, `CheckEvent`, `ChatSession`, `OcrScan` milik user login, lalu file upload OCR yang berada di dalam `OCR_UPLOAD_DIR` (file yang sudah hilang atau path di luar folder dilewati). Tidak menyentuh akun Firebase, `external_cache`, `llm_calls`, `rate_limit_buckets`, baris legacy `user_id = NULL`, maupun data user lain. Tanpa auth -> `401`; idempoten (panggilan kedua mengembalikan semua angka `0`). Respons `200`:
  ```json
  {"deleted": {"checks": 3, "check_events": 6, "chat_sessions": 1, "ocr_scans": 2, "ocr_files": 2}}
  ```

Rate limit (DB-backed via `rate_limit_buckets`): general 120/menit; run 6/menit, 30/jam, 100/hari per user plus bucket global 60/menit untuk semua user; admin LLM 20/menit, admin users 20/menit. `429` menyertakan header `Retry-After`. Limit inflight (2/user, 16 global) masih per-process.

## CLI

Mode offline tetap default:

```powershell
uv run python main.py --json --no-save "cek wardah sunscreen"
```

Mode API client:

```powershell
uv run python main.py auth login --firebase-api-key <WEB_KEY> --email <EMAIL> --password <PASS>
uv run python main.py auth whoami
uv run python main.py api health
uv run python main.py api ready
uv run python main.py api get-check <CHECK_ID>
uv run python main.py --use-api "cek wardah sunscreen"
uv run python main.py --use-api --select 2 "cek wardah sunscreen"
uv run python main.py admin llm-status
uv run python main.py admin llm-calls --limit 20
uv run python main.py auth logout
```

Session disimpan di `backend/logs/api_session.json`. `--api-url` / `--api-token` meng-override session.

## Test

```powershell
cd backend
uv run --with pytest python -m pytest -q
```

Warning `StarletteDeprecationWarning` dari `TestClient` tidak memengaruhi hasil test.
