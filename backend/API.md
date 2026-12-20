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
| GET | `/api/v1/me` | Profil + status admin dari token |
| POST | `/api/v1/checks` | Jalankan agent; bisa return `pending_hitl` |
| GET | `/api/v1/checks?limit=20&offset=0` | Riwayat check milik user token; respons ringkas tanpa `report` |
| POST | `/api/v1/checks/ocr-scans` | Upload satu JPEG/PNG/WEBP, jalankan Tesseract lokal, ekstrak field label |
| PATCH | `/api/v1/checks/ocr-scans/{id}` | Simpan koreksi field OCR dari user |
| POST | `/api/v1/checks/ocr-scans/{id}/checks` | Jalankan analisis dari hasil OCR/koreksi user |
| GET | `/api/v1/checks/{id}` | Ambil check milik user |
| GET | `/api/v1/checks/{id}/events` | Riwayat event check |
| POST | `/api/v1/checks/{id}/select-candidate` | Lanjutkan HITL dengan `selected_barcode` |
| GET | `/api/v1/admin/llm/status` | Admin: config + kuota LLM dari DB |
| POST | `/api/v1/admin/llm/ping` | Admin: ping Gemini |
| POST | `/api/v1/admin/llm/models` | Admin: daftar model Gemini |
| GET | `/api/v1/admin/llm/calls?limit=50` | Admin: riwayat `llm_calls` |

Semua `/api/v1/*` butuh `Authorization: Bearer <Firebase ID token>` kecuali `AUTH_REQUIRED=false`. Admin jika claim `admin=true` atau `role=admin`.

Web app memakai Firebase JavaScript SDK untuk register/login/reset password; API tidak
menyimpan password dan tidak menyediakan endpoint login. Setup lengkap ada di
`../docs/FIREBASE_AUTH.md`.

## Auth adapter development

Tidak ada endpoint login development. Pada `ENVIRONMENT=dev|local|test` dengan
`ALLOW_DEV_AUTH=true`, client membuat lalu menyimpan bearer token acak yang stabil
di localStorage. Backend menjadikannya UID deterministik (`local:<hash-token>`),
sehingga `POST /api/v1/checks` dan `GET /api/v1/checks` memakai riwayat user yang
sama setelah refresh. Jangan gunakan token ini di production.

Riwayat guest hanya milik localStorage dan tidak dimigrasikan saat login. Setelah
login, panggil `GET /api/v1/checks`; check baru otomatis terikat ke UID token.

Respons daftar:

```json
{
  "items": [{"id": "uuid", "status": "completed", "query": "cek ...", "verdict": {}, "created_at": "..."}],
  "limit": 20,
  "offset": 0,
  "next_offset": 20
}
```

Upload OCR dibatasi 8 MB, 20 megapiksel, dan 20 detik secara default. File disimpan sebagai JPEG baru tanpa EXIF di `OCR_UPLOAD_DIR`; API tidak menyajikan file gambar kembali. Hasil OCR wajib ditampilkan untuk koreksi user sebelum dijadikan bahan analisis.

Rate limit (DB-backed via `rate_limit_buckets`): general 120/menit; run 6/menit, 30/jam, 100/hari per user plus bucket global 60/menit untuk semua user; admin LLM 20/menit. `429` menyertakan header `Retry-After`. Limit inflight (2/user, 16 global) masih per-process.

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
