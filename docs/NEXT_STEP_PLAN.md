# Next Step Plan — Kesiapan Model Agentic (Detektor Skincare)

Tanggal: 2026-12-12
Status: selesai dieksekusi — lihat `docs/GAP_CLOSURE_REPORT.md` dan
`eval/reports/baseline_v2.md`. Dokumen ini disimpan sebagai jejak rencana awal.

## Audit singkat (kondisi 2026-12-12, angka sudah digantikan hasil di bawah)
- Intent classifier: TF-IDF char + LogisticRegression (multi-label). **Baseline golden set (n=208, manual/paraphrase): exact 0.798, micro-F1 0.930, macro-F1 0.923**. Catatan: test set belum fully-human/production.
- Entity extraction: rule+gazetteer brand Indonesia + barcode. Baseline 40 kasus: brand 1.0, name 1.0, barcode 1.0, clarify 1.0 (masih kasus terkurasi).
- Ingredient: KB OBF + model fungsi (micro-F1 train-split 0.481, macro-F1 0.330) + comedogenic DB. Belum ada coverage eval pada daftar bahan nyata.
- Planner: rule-based, sekarang intent-aware (tidak memicu semua tool) + step `clarify`.
- Verdict/evidence: taxonomy diperbaiki ke `verified/label_only/not_found/unknown/needs_review`; belum ada evidence URL+timestamp per klaim.
- Repro/tests: `pytest` 5 test lolos; eval scripts ditambahkan.

## Target readiness
- L1 Measured baseline (awal, done)
- L2 Robust perception
- L3 Adaptive policy
- L4 Evidence-grade verdict
- L5 Submission-ready

## Fase 1 — Evaluation harness (PRIORITAS, 2-4 hari) [SEBAGIAN DONE]
Deliverable:
- [x] `eval/golden_intents.csv` (208 rows seed) + `scripts/eval_intent.py`
- [x] `scripts/eval_entities.py` + baseline
- [x] `eval/reports/baseline.md`
- [x] Perluas golden set jadi 150-300 query **human-written** (tanpa template leakage)
- [x] `eval/golden_scenarios.jsonl` (30 skenario E2E: expected intents, tools, verdict class)
- [x] `scripts/eval_agent.py` + mock tool failure injection

Acceptance:
- Baseline report tersedia sebelum ubah model lebih jauh.
- Error list dipakai sebagai backlog training.

## Fase 2 — Perception hardening (5-6 hari)
Intent:
- Tambah contoh nyata (typo, campur Indo-English, brand typo: scarlet/msglow/g2g).
- Kalibrasi threshold per label (`CalibratedClassifierCV`/sigmoid tuning).
- Pisahkan kelas `clarify` sebagai policy (rule) vs model; ukur precision clarify.
- Target test nyata: micro-F1 >=0.85, exact-match >=0.75.

Entity:
- Perluas gazetteer brand/alias (100+), tambah fuzzy match (`rapidfuzz`) untuk typo.
- Ekstraksi varian produk (SPF, % aktif, shade) sebagai atribut.
- Evaluasi top-1/top-3 pada 100 query nyata.
- Target: top-1 >=0.85, top-3 >=0.95.

Ingredient:
- Ukur KB coverage pada 200 INCI list nyata (OBF + contoh kemasan).
- Model OOV: coba character n-gram + calibration; pertahankan KB-first.
- Tambah normalisasi sinonim (aqua/water, parfum/fragrance).
- Target: KB coverage >=0.75; OOV macro-F1 >=0.45.

## Fase 3 — Adaptive policy/planner (4-5 hari)
- Intent-specific plan (jangan full-audit untuk pertanyaan spesifik).
- `compare` flow: resolve 2 produk -> analisis side-by-side.
- Clarify interaktif saat kandidat ambigu (HITL pilih kandidat).
- Retry/fallback policy: timeout -> cache/unknown; max steps; no silent fail.
- Decision trace: intent, entity confidence, selected tool, reason, evidence.
- Failure injection tests: API timeout, 401 no key, empty result, malformed payload.

Acceptance:
- >=90% tool sequence benar pada 30 skenario.
- 100% graceful degradation (tidak crash).
- Tidak auto-pick saat ambiguous tanpa menandai ambiguity.

## Fase 4 — Evidence-grade verdict (4-5 hari)
- Evidence object per klaim: {claim,value,source,url,fetched_at,confidence,status}.
- Risk matrix: halal x bpom x expiry x ingredient flags (pisah "unknown" dari "bad").
- Jangan klaim "haram/aman"; hanya status berbasis bukti.
- HITL payload: action + target + sumber + konsekuensi; log approve/reject.
- Model card + data card + lisensi/atribusi (OBF ODbL, MIT datasets).

## Hasil aktual (2026-12-13)

Semua angka di bawah dapat direproduksi dengan script di `docs/GAP_CLOSURE_REPORT.md`.

| Metrik | Baseline lama | Hasil sekarang |
|---|---:|---:|
| Intent exact-match (test 119) | 0,798 (seed n=208) | 0,983 (post-fix) / 0,966 (first-run) |
| Intent micro-F1 (test) | 0,930 | 0,995 |
| Intent macro-F1 (test) | 0,923 | 0,994 |
| Entity brand accuracy | 1,000 (small curated) | 1,000 (masih sirkular) |
| Entity clarify detection | 1,000 | 0,975 |
| Ingredient KB coverage | TBD | 0,790 |
| Tool sequence / E2E | TBD | 30/30 skenario |
| Graceful failure | TBD | 30/30 skenario failure-mode lulus |

Catatan: test split tetap single-analyst dan ditulis setelah aturan. Skor dev 1,0
adalah regression check, bukan klaim generalisasi.

## Backlog prioritas (status)

1. [x] Author test intent manusia (119 baris, single-analyst).
2. [x] 30 skenario E2E + `eval_agent.py` dengan fake failure mode.
3. [~] Fuzzy brand matching belum ditambahkan; pencocokan memakai token/gazetteer.
4. [x] Coverage evaluator bahan (200 INCI: 80 bersih + 120 cache OBF).
5. [x] Evidence URL/timestamp per klaim (termasuk `url_kind` dan `needs_review`).
6. [x] Compare flow + kandidat-ambigu HITL.

## Risiko
- Golden set kecil/paraphrase -> metrik over-optimistic. Mitigasi: human test set terpisah.
- OBF data Indonesia tidak lengkap -> banyak unknown. Mitigasi: honest status + fallback source.
- API halal/BPOM tanpa key/rate-limit -> unknown. Mitigasi: cache, retry, graceful status.
- Overclaim halal -> bahaya trust. Mitigasi: label_only/verified/unknown taxonomy.
