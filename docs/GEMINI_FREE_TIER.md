# Gemini Free Tier (Opsional)

Modul ini menambahkan konfigurasi + client + quota guard untuk Gemini API.
**Pipeline inti detektor skincare tetap tanpa LLM**: planner, verdict, evidence,
dan eval deterministik. Saat `GEMINI_ENABLED=1`, Gemini dipakai untuk menulis
`reply` narasi chat dari JSON report (`agent/narrative.py`, kind `narrative`),
dengan fallback template bila gagal. Default aplikasi: `GEMINI_ENABLED=0`.
Deployment Render repo ini menyetel `GEMINI_ENABLED=1` lewat `render.yaml`,
jadi produksi memakai Gemini bila `GEMINI_API_KEY` diisi di Dashboard.

## Cara pakai

1. Buat API key di Google AI Studio.
2. Isi `.env`:

```env
GEMINI_ENABLED=1
GEMINI_API_KEY=...key dari AI Studio...
GEMINI_API_KEY2=...key cadangan (opsional)...
GEMINI_API_KEY3=...key cadangan (opsional)...
GEMINI_MODEL=gemini-3.5-flash-lite
```

3. Cek status lokal (tanpa network):

```bash
uv run python main.py --llm-status
```

4. Cek model yang tersedia untuk key Anda (1 request):

```bash
uv run python main.py --llm-models
```

5. Ping 1 request minimal (mencatat kuota lokal):

```bash
uv run python main.py --llm-ping
```

## Kenapa limit harus dicek di AI Studio

Limit free tier Gemini **berubah** tergantung model, tier akun, dan kebijakan
Google. Guard lokal di repo ini hanya pembatas konservatif agar tidak sengaja
menghabiskan kuota project.

Cek limit aktual:
- https://aistudio.google.com/rate-limit
- https://ai.google.dev/gemini-api/docs/rate-limits

## Cara Google menghitung limit (ringkas)

- **RPM**: request per menit.
- **TPM**: token input per menit (dimensi model tertentu).
- **RPD**: request per hari.
- Limit berlaku **per project**, bukan per API key.
- RPD reset pada **tengah malam Pacific Time**.

Karena limit per project, **rotasi beberapa key dari project yang sama tidak
menambah kuota**. Rotasi `GEMINI_API_KEY` → `GEMINI_API_KEY2` → `GEMINI_API_KEY3`
hanya bertindak sebagai failover: key yang kena `429` (rate limited) atau
`401/403` (unauthorized) di-cooldown lalu request pindah ke key berikutnya.
Kalau key berasal dari project Google Cloud berbeda, total kuota bertambah.

Guard lokal dihitung **per key** (`key_id` = hash pendek key, bukan key asli).
Key dipilih dari pemakaian hari ini paling sedikit yang tidak cooldown dan lolos
guard lokal. Semua key cooldown → `quota_blocked`/`rate_limited` dengan
`retry_after_s` paling cepat.

## Guard lokal (bukan limit resmi)

Env guard lokal:

- `GEMINI_RPM`, `GEMINI_TPM`, `GEMINI_RPD`, `GEMINI_TPD`
- `GEMINI_MAX_OUTPUT_TOKENS` (batas output per request)
- `GEMINI_USAGE_DB` (SQLite log pemakaian lokal)

Perilaku:

- Preflight: tolak request jika estimasi lokal melewati guard (per key).
- Postflight: catat `usageMetadata` aktual (prompt/output/total token) + `key_id`.
- Estimasi token preflight kasar (`~4/3 char per token + max_output_tokens`),
  jadi TPM bisa sedikit meleset; guard tetap konservatif.
- Guard hanya melihat pemakaian dari repo ini. Request dari AI Studio/app lain
  pada project yang sama **tidak terlihat** oleh guard lokal.

## Error yang diharapkan

- `disabled` / `no_key`: tidak ada HTTP call.
- `quota_blocked`: guard lokal menolak; lihat `retry_after_s`.
- `rate_limited` (HTTP 429): Google menolak; client membaca `Retry-After` /
  `RetryInfo.retryDelay` bila ada.
- `unauthorized` (401/403): key invalid / tidak punya akses.
- `model_not_found` (404): model tidak tersedia untuk key/tier; ganti
  `GEMINI_MODEL` lalu cek `--llm-models`.

## Keamanan

- Jangan commit `.env`.
- Key tidak ditulis ke log/URL; request memakai header `x-goog-api-key`.
- Pesan error tidak menyertakan key.

## Batasan desain

- Modul ini dipakai untuk narasi `reply` (opt-in, fallback ke template) dan
  tidak boleh memengaruhi status halal/BPOM/verdict berbasis bukti.
- `GeminiClient` memakai `httpx` langsung (tanpa SDK) agar testable offline
  dengan `httpx.MockTransport`, konsisten dengan client API yang sudah ada.
