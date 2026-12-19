# Agentic Skincare Detector (MVP)

Hybrid agentic system: model klasik kecil (scikit-learn) + planner berbasis
aturan + tool calls ke API publik + human-in-the-loop. **Pipeline inti tanpa
LLM API**. Modul Gemini opsional (default nonaktif) tersedia untuk
konfigurasi/diagnostik kuota free tier; lihat `docs/GEMINI_FREE_TIER.md`.

## Fokus MVP

- Cek produk kosmetik/skincare (Open Beauty Facts)
- Cek status sertifikat halal (API ahmadsanusi, butuh API key gratis)
- Cek nomor notifikasi BPOM
- Cek indikasi expired / PAO
- Analisis fungsi bahan (KB taksonomi OBF + model multi-label lokal)
- Bandingkan 2–3 produk
- Simpan laporan hanya setelah approval manusia

## Prinsip kejujuran data

- Status halal berbasis bukti (sertifikat/label). Sistem **tidak** menyimpulkan
  "haram".
- `verified` hanya jika ada record sumber dengan URL publik yang bisa diperiksa.
  Record tanpa URL, mismatch produk, atau label saja → `needs_review` /
  `label_only`.
- API mati/timeout/401 → `unknown`, bukan `verified` dan bukan `low`.
- "Expired di kemasan" dan "masa berlaku notifikasi BPOM" dipisah.
- Data OBF Indonesia memang sparse; agent mencatat `missing_data` alih-alih
  menebak. Lihat `docs/OBF_LIMITATIONS.md`.
- Risiko hanya dihitung dari pemeriksaan yang **diminta**. Pemeriksaan lain
  dilaporkan `not_requested`, bukan dianggap `unknown`.

## Lisensi dataset pihak ketiga

Atribusi lengkap dan teks lisensi: `NOTICE` dan `data/licenses/`. Ringkasnya:

- **Open Beauty Facts** — ODbL 1.0 (database) / DbCL 1.0 (konten). Semua file
  turunan OBF di repo ini ditawarkan di bawah ODbL 1.0.
- **behoss/skincare-ingredients** — metadata dataset menyatakan **CC-BY-4.0**;
  LICENSE repo adalah MIT. Kami memakai syarat yang lebih ketat (CC-BY-4.0).
- **icecream100/comedogenic-ingredients** — MIT.
- **beauteeru/cosmetic-ingredients-dataset** — MIT, tetapi **tidak**
  didistribusikan ulang; hanya dipakai sebagai pembanding offline.

`data/inci_synonyms.csv` ditulis tangan untuk proyek ini, bukan turunan
beauteeru.

Sumber data utama: Open Beauty Facts (ODbL/DbCL) — atribusi wajib, share-alike
untuk turunan data.

Inventaris lengkap, jumlah baris, dan cara membangun ulang:
`docs/DATASETS.md`.

## Quick start

```bash
uv sync
cp .env.example .env
uv run python scripts/build_ingredient_dataset.py
uv run python scripts/train_ingredient.py
uv run python main.py "cek wardah sunscreen"
```

### Gemini opsional (diagnostik/kuota)

```bash
uv run python main.py --llm-status          # tanpa network
uv run python main.py --llm-models           # list model (1 request)
uv run python main.py --llm-ping             # 1 request minimal
```

## Login web Firebase

Frontend React mendukung register, login email/password, reset password, dan proteksi
admin lewat Firebase Authentication. Isi `apps/web/.env.local` dan konfigurasi service
account backend sesuai `docs/FIREBASE_AUTH.md`. Firebase Console harus mengaktifkan
provider **Email/Password**.

Lihat `docs/GEMINI_FREE_TIER.md` untuk limit, reset Pacific, dan catatan keamanan.

## Pemakaian CLI

```bash
# jawab tanpa prompt (approval otomatis)
uv run python main.py "cek halal wardah uv shield" --approve

# mode non-interaktif + output JSON
uv run python main.py "cek bpom wardah uv shield" --no-interactive --json --approve

# pilih kandidat produk secara eksplisit (HITL)
uv run python main.py "cek halal wardah uv shield" --select 2 --approve

# data dari user saat API tidak menyediakan
uv run python main.py "cek expired hanasui lip cream" \
  --user-expiry 2030-01-01 --approve
uv run python main.py "cek kandungan hanasui lip cream" \
  --ingredients-text "Aqua, Alcohol Denat, Fragrance" --approve

# jangan simpan laporan
uv run python main.py "cek wardah uv shield" --no-save
```

Flag lain: `--save-dir`, `--user-pao`.

## Evaluasi

Semua evaluasi offline dan deterministik (tanpa LLM, tanpa network untuk E2E):

```bash
uv run python scripts/eval_intent.py        # dev + test split, leakage, slice
uv run python scripts/eval_entities.py      # brand/barcode/compare extraction
uv run python scripts/eval_ingredients.py   # cakupan KB, OOV, kualitas parser
uv run python scripts/eval_families.py      # famili bahan: KB vs pola vs abstain
uv run python scripts/eval_agent.py         # 30 skenario E2E (fake API)
uv run python scripts/audit_obf.py          # audit kelengkapan cache OBF
uv run python scripts/eval_all.py           # jalankan semua di atas + tulis ringkasan
uv run python scripts/check_regressions.py  # gate terhadap manifest v3
uv run python scripts/freeze_baseline.py --v3
uv run python scripts/make_baseline_report.py
uv run pytest -q                            # unit + E2E + failure-path test
```

Query nyata (blind set) punya alur terpisah: scrub → anotasi → freeze → skor.
Lihat `docs/REAL_QUERY_PROTOCOL.md`.

Kontrak label dan definisi metrik: `docs/LABEL_SPEC.md`.
Ringkasan hasil: `eval/reports/baseline_v3.md`.
Laporan penutupan gap: `docs/GAP_CLOSURE_REPORT.md`.
Data card: `docs/DATASETS.md`.

## Batch data

- `data/intent_dataset.csv` — dataset intent sintetis untuk training awal.
- `eval/golden_intents_v2.csv` — dev set 392 baris (dipakai iterasi aturan).
- `eval/golden_intents_test.csv` — test set 119 baris (headline, ditulis setelah
  aturan; single-analyst).
- `eval/golden_entities.csv` — 80 baris entity.
- `eval/inci_corpus.csv` — 200 nama INCI (80 bersih + 120 cache OBF noisy).
- `eval/golden_scenarios.jsonl` — 30 skenario E2E dengan failure mode.

## Catatan pengembangan

- Jalankan script demo dengan `PYTHONPATH` repo:
  `$env:PYTHONPATH='.'; uv run python scripts/demo_run.py`
- Model intent dilatih dari data sintetis; aturan planner tetap menjadi lapisan
  utama. Skor tinggi pada dev set bukan klaim generalisasi.
- E2E memakai fake; kegagalan jaringan nyata tetap bisa berbeda.
