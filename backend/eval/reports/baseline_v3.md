# Agentic Readiness Baseline v3

Dibekukan setelah P0–P4 (data layer + family deterministik + kalibrasi confidence + E2E 40 skenario). Definisi label: `docs/LABEL_SPEC.md`. Data card: `docs/DATASETS.md`.

## Intent

Angka utama adalah **test split** (single-analyst, ditulis setelah aturan). Dev adalah regression/tuning, bukan klaim generalisasi.

- test (headline): n=119, exact=0.983, micro-F1=0.995, macro-F1=0.994, error=2
  - 95% CI exact [0.958, 1.0], micro-F1 [0.987, 1.0]
- dev (regression): n=392, exact=1.0, micro-F1=1.0, macro-F1=1.0, error=0
  - 95% CI exact [1.0, 1.0], micro-F1 [1.0, 1.0]
- Leakage terhadap training: 4 baris (rate 0.008)
- Kalibrasi confidence (sigmoid, cv=3, split internal train): ECE=0.0288 (uncalibrated sigmoid 0.1216). Kalibrasi hanya untuk confidence, tidak mengubah label yang dipilih.

### Test per label

- check_bpom: P=0.955 R=1.0 F1=0.977 support=21
- check_expiry: P=1.0 R=1.0 F1=1.0 support=20
- check_halal: P=1.0 R=1.0 F1=1.0 support=21
- check_ingredients: P=0.964 R=1.0 F1=0.982 support=27
- check_product: P=1.0 R=1.0 F1=1.0 support=75
- clarify: P=1.0 R=1.0 F1=1.0 support=16
- compare: P=1.0 R=1.0 F1=1.0 support=16

## Entity extraction

- n: 80
- brand_accuracy: 1.0
- barcode_accuracy: 1.0
- clarify_accuracy: 1.0
- name_contains_brand_rate: 1.0
- compare_ref_set_accuracy: 1.0
- compare_ref_count_rate: 1.0
- Catatan: Brand expectations use the same gazetteer as the extractor, so brand accuracy is an upper bound. Clarify and compare-reference metrics are less circular.
- Typo brand (warda/skintifik) diperlakukan sebagai **saran klarifikasi**, bukan match yang ditegaskan; ini menghindari resolve produk salah.

## Ingredient coverage / family

- Corpus: 200 nama; exact KB coverage None (behoss 0.912, obf_cache 0.708); OOV None/200
- Parser quality: micro P=None R=None (mean P=None, mean R=None)
- Model fungsi bahan **tidak** dipakai untuk flag risiko (overconfident pada OOV); flag hanya dari KB.
- Family KB consistency (sanity, bukan generalisasi): micro-F1=1.0 n=630
- Family rules-only vs label kurasi (kesepakatan, bukan generalisasi): micro-F1=0.8619 coverage=0.1333 abstained=546 n=630
- Alias consistency: 1.0 (387/387)
- OBF corpus family determination: 0.6994 (470/672 mention); unknown dicatat, tidak dipaksa
- OOV corpus abstention: 0.195 (abstain adalah perilaku aman; bukan klaim bebas-risiko)

## Agent end-to-end (offline)

- Skenario: 40/40 lulus (pass rate 1.0).
  - halal_ok: 1/1
  - halal_missing_key: 1/1
  - halal_401: 2/2
  - halal_timeout: 1/1
  - halal_mismatch: 1/1
  - halal_brand_only: 1/1
  - bpom_no_url: 1/1
  - bpom_empty: 1/1
  - bpom_401: 1/1
  - obf_timeout: 2/2
  - obf_empty: 2/2
  - obf_malformed: 1/1
  - ambiguous_pending: 1/1
  - ambiguous_resolved: 1/1
  - barcode_missing: 1/1
  - barcode_ok: 1/1
  - expiry_expired: 1/1
  - expiry_unknown: 1/1
  - expiry_needs_review: 1/1
  - user_expiry_fallback: 1/1
  - user_ingredients_fallback: 1/1
  - ingredients_unavailable: 1/1
  - product_only_scoped: 1/1
  - compare_ok: 1/1
  - compare_incomplete: 2/2
  - compare_one_ref: 1/1
  - compare_three: 1/1
  - clarify: 1/1
  - halal_label_only: 1/1
  - ingredient_flags: 1/1
  - typo_brand_clarify: 2/2
  - resolution_guard: 2/2
  - ingredient_missing: 1/1
  - bpom_timeout: 1/1
- Fake deterministik; mode: timeout/401/empty/malformed/missing/no_key/mismatch/ambiguous/typo-brand. Tidak ada jaringan, tidak ada LLM.
- Skenario baru (v3): typo brand -> klarifikasi + tidak ada tool call; OBF empty/timeout dibedakan; BPOM/halal timeout/401 -> unknown; compare incomplete tidak disimpan; guard resolusi S17–S20 tetap hijau.

## OBF data audit

- OBF Indonesia snapshot: 440 produk, 71 punya ingredients (sparse). Cache audit: 16 query, 27 produk unik, zero-result rate 0.312.
- Kualitas komposisi cache: {'placeholder': 2, 'missing': 12, 'usable': 12, 'no_separator': 1} (usable rate 0.444).
- Detail: `docs/OBF_LIMITATIONS.md`.

## Real-query blind set

- Belum tersedia (belum disuplai user). Alur siap: `scripts/scrub_real_queries.py` -> anotasi -> `scripts/validate_real_queries.py --freeze` -> `scripts/eval_real_queries.py`. Tanpa ini tidak ada klaim generalisasi query nyata.

## Known gaps (jujur)

- Test intent single-analyst (119 baris); bukan studi dua-anotator / bukan uji buta murni.
- Brand eval sebagian sirkular dengan gazetteer; typo hanya diverifikasi sebagai saran klarifikasi.
- E2E memakai fake, bukan API live; kegagalan jaringan nyata bisa berbeda.
- OBF Indonesia sparse (71/440 punya komposisi); missing_data dilaporkan, bukan ditebak.
- Family layer = KB + alias + pola + abstain (97 positif/12 famili). Angka rules-only adalah kesepakatan label, bukan generalisasi.
- Model fungsi bahan overconfident pada OOV; flag risiko tidak memakai prediksi model.
- Compare hanya CLI/JSON; belum ada UI/latensi produksi.
- Real-query blind set belum dibekukan; jangan klaim generalisasi di luar data sintetis/golden.
