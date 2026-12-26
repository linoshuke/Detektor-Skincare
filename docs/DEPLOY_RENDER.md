# Deploy backend: Render + Neon

Backend memakai Render Free Web Service (Docker, Singapore) dan Neon Free
Postgres. Free Render punya 0,1 CPU, 512 MB RAM, dan 750 jam instance per
bulan. Gunakan satu worker. Render dapat meminta payment method untuk membuat
service Free; validasi Blueprint workspace saat deploy akan memberi tahu bila
akun belum memenuhi syarat.

## 1. Neon

1. Buat project dan database Neon.
2. Simpan dua URL secara lokal, jangan commit:
   - URL **pooled** (`*-pooler.*`) untuk `DATABASE_URL` Render.
   - URL **direct** untuk Alembic.
3. Ganti skema URL ke `postgresql+psycopg` dan tambahkan
   `?sslmode=require`.
4. Jalankan migrasi memakai URL direct:

   ```powershell
   cd backend
   $env:DATABASE_URL = "postgresql+psycopg://USER:PASS@DIRECT_HOST/DB?sslmode=require"
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\alembic.exe current
   Remove-Item Env:DATABASE_URL
   ```

`alembic current` harus menunjuk revision terbaru. Jangan jalankan migrasi
dari startup container: Render Free tidak mendukung pre-deploy command dan
startup paralel dapat menyebabkan race.

## 2. Render

1. Push repo, lalu Render Dashboard → **New → Blueprint** → pilih repo.
   `render.yaml` membuat Docker Web Service di region Singapore.
2. Isi environment variable yang ditandai `sync: false` di Dashboard:

   | Key | Nilai |
   |---|---|
   | `DATABASE_URL` | URL Neon pooled, format `postgresql+psycopg://...?...` |
   | `FIREBASE_PROJECT_ID` | Firebase project ID |
   | `FIREBASE_SERVICE_ACCOUNT_JSON` | seluruh service-account JSON dalam satu baris |
   | `CORS_ORIGINS` | `https://<domain-frontend>` tanpa trailing slash |
   | `HALAL_API_KEY` | key API Halal |
   | `USER_AGENT` | `DetektorSkincare/0.1 (contact: <email-atau-url>)` |
   | `GEMINI_API_KEY` | hanya bila Gemini diaktifkan |
   | `GEMINI_API_KEY2`, `GEMINI_API_KEY3` | opsional, key cadangan untuk rotasi saat `429`/`401`; hanya menambah kuota bila beda project |

Jangan isi `FIREBASE_AUTH_EMULATOR_HOST`. `AUTH_REQUIRED=true`,
`ALLOW_DEV_AUTH=false`, dan `ENVIRONMENT=production` sudah diatur Blueprint.
Jangan pernah commit `.env`, Neon URL, API key, atau Firebase service-account
JSON.

Health check Render adalah `GET /healthz`. `/readyz` dipakai hanya untuk cek
manual database karena endpoint itu membangunkan Neon.

## 3. Keep-alive

Setelah URL Render tersedia, buat job uptime eksternal (misalnya cron-job.org):

- URL: `https://<service>.onrender.com/healthz`
- Method: `GET`
- Interval: 12 menit (10–14 menit diterima)
- Timeout: minimal 60 detik

Jangan ping `/readyz` atau `/api/v1/*`. Ping `/healthz` menjaga Render aktif
tanpa koneksi database sehingga Neon tetap dapat scale-to-zero. Maksimum 31 ×
24 = 744 jam per bulan, masih di bawah 750 jam Free Render.

## 4. Frontend dan Firebase

1. Set `VITE_API_BASE_URL=https://<service>.onrender.com` lalu build/deploy
   frontend.
2. Tambah domain frontend ke Firebase Authentication → Authorized domains.
3. Pastikan nilai domain yang sama ada pada `CORS_ORIGINS` di Render.

## 5. Smoke test

```powershell
Invoke-WebRequest https://<service>.onrender.com/healthz
Invoke-WebRequest https://<service>.onrender.com/readyz
```

Kemudian uji Firebase login, guest claim, upload OCR, check, chat, rate limit,
dan preflight CORS dari frontend. Produksi sengaja tidak menyediakan `/docs`.

## Operasional

- OCR file dan cache SQLite bersifat ephemeral; data aplikasi penting disimpan
  di Neon.
- Pantau Render instance hours, Neon CU-hours/storage, log Render, dan uptime
  job tiap bulan.
- Jika secret bocor: rotasi di provider terkait, ubah environment variable
  Render, lalu redeploy.
- Rollback kode lewat Deploys → Rollback di Render. Rollback skema database
  perlu rencana migrasi/restore Neon terpisah.
