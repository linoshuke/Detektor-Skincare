# Agentic Readiness Baseline v2

Dibekukan sebelum perubahan model/rule lanjutan. Definisi label: `docs/LABEL_SPEC.md`.

## Intent

Angka utama adalah **test split** yang ditulis setelah pekerjaan aturan. Split dev dipakai untuk iterasi aturan, jadi skornya adalah regression check, bukan klaim kesiapan.

- test (headline): n=119, exact=0.983, micro-F1=0.995, macro-F1=0.994, error=2
  - 95% CI exact [0.958, 1.0], micro-F1 [0.987, 1.0]
- dev (regression): n=392, exact=1.0, micro-F1=1.0, macro-F1=1.0, error=0
  - 95% CI exact [1.0, 1.0], micro-F1 [1.0, 1.0]
- Leakage terhadap training: 4 baris (0.008); exact=1, near=3
- Errors: 2

### Test per label

- check_bpom: P=0.955 R=1.0 F1=0.977 support=21
- check_expiry: P=1.0 R=1.0 F1=1.0 support=20
- check_halal: P=1.0 R=1.0 F1=1.0 support=21
- check_ingredients: P=0.964 R=1.0 F1=0.982 support=27
- check_product: P=1.0 R=1.0 F1=1.0 support=75
- clarify: P=1.0 R=1.0 F1=1.0 support=16
- compare: P=1.0 R=1.0 F1=1.0 support=16

### Slice utama (semua split)

- all: n=511, exact=0.996, micro=0.999, macro=0.999
- dev: n=392, exact=1.0, micro=1.0, macro=1.0
- test: n=119, exact=0.983, micro=0.995, macro=0.994
- split:test: n=119, exact=0.983, micro=0.995, macro=0.994
- tag:generic: n=71, exact=1.0, micro=1.0, macro=1.0
- tag:multi: n=28, exact=1.0, micro=1.0, macro=1.0
- tag:typo: n=12, exact=1.0, micro=1.0, macro=1.0
- tag:code_switch: n=25, exact=1.0, micro=1.0, macro=1.0
- tag:compare: n=34, exact=1.0, micro=1.0, macro=1.0

### Test errors (dibiarkan, tidak diperbaiki dengan melihat test)

- `somethinc ceramide serum masih ada gak` → true ['check_product'], pred ['check_ingredients', 'check_product']
- `avoskin miraculous toner terdaftar gak` → true ['check_product'], pred ['check_bpom', 'check_product']

## Entity extraction

- n: 80
- brand_accuracy: 1.0
- barcode_accuracy: 1.0
- clarify_accuracy: 0.975
- name_contains_brand_rate: 1.0
- compare_ref_set_accuracy: 1.0
- compare_ref_count_rate: 1.0
- Catatan: Brand expectations use the same gazetteer as the extractor, so brand accuracy is an upper bound. Clarify and compare-reference metrics are less circular.

## Ingredient coverage

- Corpus: 200 nama INCI (target 200)
- behoss: n=80, exact KB=0.912, token=0.988, parser 1-piece=0.925, OOV n=7
- obf_cache: n=120, exact KB=0.708, token=0.895, parser 1-piece=0.758, OOV n=35
- Full-list parser: 12 list, rata-rata 19.58 bahan/list, unknown rate 0.029

Catatan kejujuran: `model_function_coverage` **bukan** akurasi. Model char n-gram terlalu percaya diri pada nama OOV dan cenderung memprediksi label mayoritas. Karena itu flag risiko hanya memakai fungsi dari KB, bukan prediksi model.

## Agent end-to-end (offline)

- Skenario: 30/30 lulus (pass rate 1.0).
  - halal_ok: 1/1
  - halal_missing_key: 1/1
  - halal_401: 1/1
  - halal_timeout: 1/1
  - halal_mismatch: 1/1
  - halal_brand_only: 1/1
  - bpom_no_url: 1/1
  - bpom_empty: 1/1
  - bpom_401: 1/1
  - obf_timeout: 1/1
  - obf_empty: 1/1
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
  - compare_incomplete: 1/1
  - compare_one_ref: 1/1
  - compare_three: 1/1
  - clarify: 1/1
  - halal_label_only: 1/1
  - ingredient_flags: 1/1
- Fake deterministik; failure mode disuntik: timeout, 401, empty, malformed, mismatch, barcode hilang, expired, kandidat ambigu.
- Skenario lulus hanya jika semua invariant terpenuhi (risk, status, evidence, save gating, HITL, dan tool yang tidak dipanggil).

## OBF data audit

- Cache: 16 query, 27 produk unik, query tanpa hasil 0.312.
- `product_name` hilang: 0.111
- `brands` hilang: 0.37
- `ingredients_text` hilang: 0.444
- `expiration_date` hilang: 0.963
- `labels_tags` hilang: 0.889
- `categories_tags` hilang: 0.593
- `url` hilang: 0.0
- Kualitas komposisi: {'placeholder': 2, 'missing': 12, 'usable': 12, 'no_separator': 1} (usable rate 0.444).
- Label halal di `labels_tags`: 0 record.
- Detail dan implikasi: `docs/OBF_LIMITATIONS.md`.

## Known gaps (jujur)

- Kedua split intent disusun satu analis; belum dua anotator independen.
- Test split ditulis setelah aturan; ini bukan uji buta sepenuhnya.
- Dua error test dibiarkan sebagai bukti keterbatasan, bukan dihapus.
- Entity brand accuracy masih sebagian sirkular dengan gazetteer.
- OBF Indonesia tetap sparse; corpus `obf_cache` sengaja noisy.
- Skor intent tinggi tidak berarti alur E2E benar; lihat evaluasi skenario.
- E2E memakai fake, bukan API live; kegagalan jaringan nyata tetap bisa berbeda.
