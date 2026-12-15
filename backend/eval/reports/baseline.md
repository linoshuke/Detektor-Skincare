# Agentic Readiness Baseline

## Intent (golden set)
- N: 208
- Exact match: 0.798
- Micro F1: 0.93
- Macro F1: 0.923
- Errors: 42

### Per label
- check_bpom: P=1.0 R=0.98 F1=0.99 support=50
- check_expiry: P=1.0 R=0.828 F1=0.906 support=29
- check_halal: P=1.0 R=0.962 F1=0.981 support=53
- check_ingredients: P=0.926 R=0.875 F1=0.9 support=72
- check_product: P=0.852 R=1.0 F1=0.92 support=161
- clarify: P=1.0 R=0.75 F1=0.857 support=12
- compare: P=0.882 R=0.938 F1=0.909 support=16

## Entity extraction
- n: 40
- brand_accuracy: 1.0
- name_contains_brand_rate: 1.0
- barcode_accuracy: 1.0
- clarify_detection: 1.0

## Known gaps
- Intent model dilatih dari data sintetis; golden set masih kecil dan sebagian paraphrase.
- `clarify` belum sempurna untuk query generik non-produk (contoh: 'apa itu PAO').
- Belum ada end-to-end eval dengan mock tool/API failure injection.
- Ingredient model OOV masih lemah (macro F1 training 0.33); perlu coverage measurement pada daftar bahan nyata.
- Status evidence belum lengkap (belum ada URL/timestamp per klaim).