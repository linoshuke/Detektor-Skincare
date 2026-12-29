# Pre-deploy checklist backend: Render Free + Neon Free

Target: Render Free Web Service (Docker, Singapore, 1 worker) + Neon Free
Postgres + Firebase Auth Spark. Gemini aktif di Render lewat
`render.yaml` (`GEMINI_ENABLED=1`) dan key diisi di Dashboard.

Gate G0-G4 dijalankan sebelum push/deploy. Gate G5 dijalankan setelah service
Render pertama tersedia dan sebelum aplikasi diumumkan. Semua blocker wajib
lulus; catat bukti di tabel akhir.

## Artefak

- `backend/scripts/predeploy_check.py` — gate statis offline: rahasia Git/build
  context, `render.yaml`, fail-closed produksi, Dockerfile, input build, head
  Alembic, dan keputusan Gemini.
- `backend/scripts/smoke_backend.py` — smoke read-only ke URL lokal/hosted:
  `/healthz`, `/readyz`, docs 404, format error, header keamanan, CORS, auth
  401, dan endpoint read-only bila token diberikan.
- `docs/DEPLOY_RENDER.md` — langkah deploy dan operasional.
- `docs/GEMINI_FREE_TIER.md` — guard dan kuota Gemini.

## G0 — Baseline dan audit rahasia

Jalankan dari `backend`:

```powershell
uv lock --check
uv run python scripts/predeploy_check.py
```

Lulus jika semua check `PASS`. Script memeriksa:

- tidak ada `.env`, kredensial Firebase, atau file sensitif yang tracked;
- `.env` dan `firebase-adminsdk.json` ter-ignore;
- `.dockerignore` mengecualikan kredensial;
- `render.yaml`: 1 service Docker Free Singapore, health check `/healthz`,
  tanpa pre-deploy/start command, env produksi sesuai matriks;
- `GEMINI_ENABLED=1` dan `GEMINI_API_KEY` hanya `sync: false`;
- `Settings.validate_security()` menolak konfigurasi produksi tidak aman;
- Dockerfile: 1 worker, `$PORT`, Tesseract, `uv sync --frozen --no-dev`;
- input build (model, KB, migrasi) ada dan Alembic punya satu head.

## G1 — Test suite dan image Docker

Dari `backend`:

```powershell
uv run --with pytest python -m pytest -q
```

Dari root repo:

```powershell
docker build -t detektor-api:rc backend
docker run --rm --entrypoint sh detektor-api:rc -c "which tesseract && test -f /app/models/ingredient_clf.joblib && test ! -e /app/.env && test ! -e /app/firebase-adminsdk.json && test ! -e /app/tests && test ! -e /app/scripts && test ! -e /app/eval && echo IMAGE_OK"
```

- Semua test lulus dan output image `IMAGE_OK`.
- Image tidak boleh berisi `.env`, kredensial, `tests/`, `scripts/`, atau `eval/`.

## G2 — Neon Free: migrasi dan koneksi pooled

Gunakan **Neon branch khusus tes**, bukan data produksi. Siapkan dua URL:
direct untuk Alembic dan pooled untuk runtime aplikasi.

Dari `backend`:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASS@DIRECT_HOST/DB?sslmode=require"
uv run alembic upgrade head
uv run alembic current
Remove-Item Env:DATABASE_URL
```

- `alembic current` harus `0006_add_llm_call_key_id`.
- Jangan jalankan migrasi dari startup container Render.
- Jalankan container G3 dengan `DATABASE_URL` pooled, lalu pastikan:
  - `/readyz` 200 saat cold wake dan warm; ukur latensinya;
  - CRUD check/chat/OCR, guest claim, hapus data, rate limit bersamaan, dan
    quota LLM berjalan di Postgres nyata (test suite memakai SQLite);
  - koneksi kembali ke 0 setelah request dan tidak ada error pooling/prepared
    statement;
  - setelah >5 menit idle, `/healthz` tetap 200 tanpa membangunkan Neon dan
    `/readyz` membangunkan DB lalu 200.

## G3 — Simulasi Render Free (0,1 CPU, 512 MB)

Siapkan file env lokal (tidak di-commit) berisi env produksi dan
`DATABASE_URL` pooled. `FIREBASE_SERVICE_ACCOUNT_JSON` satu baris.

```powershell
docker run --rm --name detektor-api-rc --cpus=0.1 --memory=512m --memory-swap=512m -p 10000:10000 -e PORT=10000 --env-file <env-lokal> detektor-api:rc
```

Dari `backend` di terminal lain:

```powershell
uv run python scripts/smoke_backend.py --base-url http://127.0.0.1:10000 --origin http://localhost:5173
```

Ambang lulus:

- tidak OOM/exit 137; peak RSS dari `docker stats --no-stream detektor-api-rc`
  di bawah 400 MB saat idle, setelah model dimuat, dan saat 2 check bersamaan
  + 1 upload OCR;
- `/healthz` ≤ 2 dtk; `/readyz` warm ≤ 3 dtk, cold ≤ 15 dtk;
- check pertama < 30 dtk, berikutnya ≤ 20 dtk; OCR selesai dalam timeout
  internal 20 dtk (atau mengembalikan 503 yang aman);
- restart container: data di Neon tetap ada, file OCR/SQLite ephemeral hilang,
  aplikasi pulih tanpa error;
- dengan `DATABASE_URL` tidak tersedia: `/healthz` tetap 200 dan `/readyz` 503
  dengan body aman.

Simpan 1 gambar label kecil untuk uji OCR di G4. Uji format salah, ukuran
>8 MB, dan batas kuota upload (10/hari) di akun tes, bukan akun produksi.

## G4 — Fungsional API, Firebase Spark, dan kuota eksternal

Jalankan terhadap container G3 dengan env produksi nyata dan Neon branch tes.

- Auth nyata dengan 1-2 akun tes (hindari membuat banyak akun guest; batas
  pembuatan akun Firebase Spark 100/jam per IP):
  - tanpa token 401, token invalid 401, email belum verifikasi 403;
  - non-admin ditolak di `/api/v1/admin/*`, admin lolos;
  - guest: buat data -> login akun nyata -> `POST /api/v1/auth/guest/claim` ->
    data pindah, idempoten, token guest lama 401, akun anonymous terhapus.
- Alur inti: check live (OBF + Halal, `USER_AGENT` berisi kontak asli), chat +
  follow-up context, OCR upload -> koreksi -> analisis, HITL
  `select-candidate`, daftar/detail, hapus chat, `DELETE /api/v1/me/data`.
- Kontrak error: 400/401/403/404/405/413/415/422/429/500/503 memakai JSON
  seragam, `X-Request-ID` cocok, `Retry-After` ada saat 429.
- API eksternal gagal/timeout harus menjadi `unknown`, bukan `verified`.
- Gemini (aktif di Render):
  - isi `GEMINI_API_KEY`; `GEMINI_API_KEY2/3` opsional dan hanya menambah kuota
    bila dari project berbeda;
  - bandingkan guard lokal (`GEMINI_RPM/TPM/RPD/TPD`) dengan limit aktual di
    https://aistudio.google.com/rate-limit;
  - 1 ping admin/CLI dan 1 narasi nyata; pastikan `reply_source="llm"` dan
    `llm_calls`/quota tersimpan di Postgres serta bertahan setelah restart;
  - uji key invalid atau quota habis: request tetap sukses dengan fallback
    template, bukan 500.
- Log container: tidak ada token, DSN, API key, service-account JSON, atau
  query sensitif.

## G5 — Smoke hosted (setelah deploy pertama)

1. Pastikan migrasi Neon produksi (URL direct) sudah di head sebelum deploy
   kode. Deploy lewat Render Dashboard/Blueprint (Free, Singapore), isi semua
   env `sync: false`, termasuk `GEMINI_API_KEY`.
2. Dari `backend`, jalankan smoke publik + CORS:

   ```powershell
   uv run python scripts/smoke_backend.py --base-url https://<service>.onrender.com --origin https://<frontend-domain> --timeout 60
   ```

   Tanpa `--allow-docs`; `/docs`, `/redoc`, `/openapi.json` wajib 404.

3. Untuk cek read-only terautentikasi, set token akun tes sementara:

   ```powershell
   $env:SMOKE_BEARER_TOKEN = "<firebase-id-token-akun-tes>"
   uv run python scripts/smoke_backend.py --base-url https://<service>.onrender.com --origin https://<frontend-domain> --timeout 60
   Remove-Item Env:SMOKE_BEARER_TOKEN
   ```

4. Uji manual lewat frontend: login, guest claim, 1 check nyata, 1 upload OCR,
   chat, hapus data tes. Jangan tinggalkan data tes di akun produksi.
5. Biarkan service idle ≥20 menit untuk mengukur cold start Render. Setelah
   itu buat cron keep-alive: `GET https://<service>.onrender.com/healthz`,
   interval 12 menit, timeout ≥60 detik. Jangan ping `/readyz` atau
   `/api/v1/*`.
6. Catat pemakaian awal/akhir: Render instance hours (maks. 744 jam/bulan dari
   750), Neon CU-hours/storage/egress, Firebase MAU/email, Gemini request.
   Pantau 24 jam pertama.

## Blocker GO/NO-GO

- Test/build gagal, rahasia tracked atau masuk image/build context.
- Migrasi gagal/tidak di head, error dengan URL pooled, atau koneksi bocor.
- OOM, RSS ≥ 400 MB, `/healthz` menyentuh DB, atau timeout pada alur kritis.
- Bypass auth, alur inti gagal, rahasia muncul di log, atau fallback Gemini
  tidak bekerja saat error.
- Cron keep-alive mengenai `/readyz`/API atau proyeksi pemakaian melewati
  free tier.

## Tabel bukti

| Gate | Status | Bukti (command/output/metrik) | Waktu | Operator |
| --- | --- | --- | --- | --- |
| G0 Baseline & rahasia | Lulus | `uv lock --check` resolved 72; `uv run python scripts/predeploy_check.py` 9/9 lulus (inkl. cek revision id Alembic <=32 karakter) | 2026-12-29 | Agent |
| G1 Test & image | Lulus | `uv run --with pytest python -m pytest -q` 272 passed; `docker build -t detektor-api:rc backend` sukses; inspeksi image `IMAGE_OK` | 2026-12-29 | Agent |
| G2 Neon direct/pooled | Lulus sebagian | Branch tes `predeploy-test`; migrasi awal gagal di Postgres karena revision id 0005 >32 karakter, diperbaiki jadi `0005_ocr_quota_compression`; `alembic current` = `0006_add_llm_call_key_id`; pooled CRUD check/chat/OCR/PATCH/quota/delete lulus; rate limit 5 thread paralel count=5; uji idle >5 menit belum | 2026-12-29 | Agent |
| G3 Simulasi Render Free | Lulus sebagian | Container `--cpus=0.1 --memory=512m`: smoke 6 PASS 1 SKIP; peak RSS 283.7 MiB; `/healthz` 0.02-0.21 dtk; `/readyz` cold DB 6.07 dtk, warm 0.16 dtk; DB mati `/healthz` 200 + `/readyz` 503 tanpa DSN; catatan: cold boot fresh container 117.79 dtk, restart 41.86 dtk, OCR solo 0.1 CPU timeout aman 503 (21.56 dtk); uji data bertahan setelah container dibuat ulang belum | 2026-12-29 | Agent |
| G4 Fungsional, auth, Gemini | Sebagian | Service account Firebase nyata: inisialisasi OK, token invalid 401, non-admin 403; kontrak error/CORS/header lulus; alur check/chat/follow-up/OCR/PATCH/quota/delete lulus di pooled Neon (dev auth); belum: akun Firebase nyata + email verification + guest claim + admin nyata, Gemini key nyata (`reply_source=llm`, `llm_calls`), fallback Gemini pada request nyata, uji 429 Retry-After | 2026-12-29 | Agent |
| G5 Hosted & budget | Belum | Butuh deploy Render dan URL hosted; belum dijalankan | - | - |
