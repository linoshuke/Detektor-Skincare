# Laporan Penutupan Gap (MVP Detektor Skincare)

Dokumen ini menutup lima gap "belum siap" yang ditemukan pada audit awal.
Prinsip yang dipegang: **tidak ada LLM API**, tidak ada retraining model sebelum
baseline baru dibekukan, dan tidak ada klaim yang lebih kuat dari buktinya.

Baseline mentah: `eval/reports/baseline_v2.md`.
Manifest checksum: `eval/frozen/baseline_manifest.json`.

## Ringkasan status

| Gap | Status | Bukti utama |
|---|---|---|
| Integritas evaluasi | Selesai | Dev 392 / test 119 terpisah, leakage audit, first-run dibekukan |
| E2E failure testing | Selesai | 30/30 skenario lulus; 57 test pytest |
| Cakupan bahan | Selesai (terukur, jujur) | Exact KB 0,79; OOV 42/200; model tidak dipakai untuk flag |
| Evidence / compare / HITL | Selesai | Evidence per klaim, compare 2–3 produk, pemilihan kandidat |
| Degradasi OBF | Selesai (bukan "melengkapi OBF") | Audit 27 produk; `docs/OBF_LIMITATIONS.md` |

## 1. Integritas evaluasi

Yang dibangun:

- `docs/LABEL_SPEC.md` — definisi label, aturan `clarify`/`compare`, kelas risiko,
  status evidence, dan batas anotasi.
- `eval/golden_intents_v2.csv` — 392 baris dev (seed 208 + analyst holdout 184).
- `eval/golden_intents_test.csv` — 119 baris test yang **ditulis setelah**
  pekerjaan aturan.
- `scripts/eval_intent.py` — leakage audit (exact/near), slice (generic, multi,
  typo, code-switch, compare), bootstrap CI, metrik per label, dan blok honesty.
- `eval/frozen/intent_test_first_run.json` — hasil test pertama dibekukan
  **sebelum** bugfix pasca-test.
- `scripts/freeze_baseline.py` — checksum file data/model/laporan + metrik
  headline.

Hasil:

| Split | n | Exact | Micro-F1 | Error |
|---|---|---|---|---|
| Dev (tuning) | 392 | 1,000 | 1,000 | 0 |
| Test first-run (frozen) | 119 | 0,966 | 0,987 | 4 |
| Test setelah 1 bugfix umum | 119 | 0,983 | 0,995 | 2 |

Leakage terhadap data training: 4 baris (0,8%) — 1 exact, 3 near.

Dua error test yang dibiarkan:

- `somethinc ceramide serum masih ada gak` → prediksi menambah `check_ingredients`.
- `avoskin miraculous toner terdaftar gak` → prediksi menambah `check_bpom`.

Keduanya adalah batas cue rule, bukan bug yang diperbaiki dengan melihat test.

**Kejujuran:** dev 1,0 adalah skor tuning, bukan generalisasi. Test 0,983 adalah
single-analyst, ditulis setelah aturan, dan **bukan** uji buta atau data dua
anotator. Jangan mengutip angka ini sebagai bukti kualitas manusia.

## 2. E2E failure testing

Yang dibangun:

- `tests/fakes.py` — fake deterministik untuk OBF, halal/BPOM, dan bahan.
  Mode: `ok`, `empty`, `error`, `malformed`, `missing_barcode`, `ambiguous`,
  `no_ingredients`, `expired`, `no_expiry`, `halal_label`, serta mode BPOM
  `no_key`, `401`, `timeout`, `empty`, `mismatch`, `brand_only`, `no_url`.
- `eval/golden_scenarios.jsonl` — 30 skenario dengan ekspektasi eksplisit.
- `scripts/eval_agent.py` — menjalankan skenario offline dan menilai invariant:
  intent, risiko, status tool, evidence, save gating, HITL, dan tool yang
  **tidak boleh** dipanggil.
- `tests/test_agent_scenarios.py` — 30 skenario sebagai test pytest.
- `tests/test_api_failures.py` — client HTTP nyata diuji dengan
  `httpx.MockTransport` (401, timeout, 500, 404, JSON rusak, retry).
- `tests/test_verdict_and_resolution.py` — unit test scoped verdict dan
  penolakan pencocokan produk yang lemah.

Hasil: **30/30 skenario lulus**, 57 test pytest lulus.

Cakupan skenario mencakup: halal/BPOM tanpa key, 401, timeout, mismatch,
`no_url`, label saja; OBF timeout/empty/malformed; barcode hilang; expired,
tanpa tanggal, perlu review; fallback input user; produk saja tanpa panggilan
API yang tidak diminta; compare lengkap/tidak lengkap/3 produk; dan `clarify`.

## 3. Cakupan bahan (diukur, bukan diasumsikan)

- `eval/inci_corpus.csv` — 200 nama: 80 dari dataset bersih (behoss), 120 dari
  cache OBF (sengaja noisy).
- `scripts/eval_ingredients.py` — exact KB coverage, token coverage,
  fragmentasi parser, OOV, low-confidence share, dan sanity check daftar bahan
  nyata.

Hasil:

| Metrik | Nilai |
|---|---|
| Exact KB coverage | 0,790 (behoss 0,912; obf_cache 0,708) |
| Token coverage | 0,932 |
| Parser 1-piece | 0,825 |
| OOV | 42/200 |
| KB size | 22.286 entri |

Temuan penting: `model_function_coverage` terlihat tinggi (0,98) tetapi **bukan
akurasi**. Model char n-gram terlalu percaya diri pada nama OOV dan cenderung
memprediksi label mayoritas (`skin_conditioning`). Karena itu:

- Flag risiko (`fragrance/perfuming`, `alcohol_check`, `paraben`, dll.) hanya
  berasal dari fungsi KB.
- Prediksi model tetap ditampilkan sebagai petunjuk lemah dengan sumber
  `model`/`model_low_confidence`.
- Status evidence bahan menjadi `insufficient_data` bila semua nama tidak
  yakin, `needs_review` bila mayoritas tidak yakin, dan `verified` hanya bila
  mayoritas nama punya dukungan KB.

## 4. Evidence, compare, dan HITL

Evidence:

- `agent/schemas.py` — model `Evidence` dengan `claim`, `value`, `source`,
  `url`, `url_kind`, `fetched_at`, `cache_age_s`, `confidence`, `status`, `note`.
- `agent/evidence.py` — kolektor evidence per klaim.
- `agent/cache.py` — cache HTTP dengan metadata umur cache.
- Setiap klaim penting punya evidence sendiri: `search_result`, `product_match`,
  `halal_status`, `bpom_status`, `expiry_status`, `ingredient_analysis`, dan
  `comparison`.

Aturan aman yang ditegakkan:

- `verified` hanya jika ada record sumber dengan URL publik.
- Record tanpa URL / mismatch / label saja → `needs_review` atau `label_only`.
- Timeout/401/tanpa key → `unknown`, bukan `verified`.
- Tool layer dan core sama-sama menolak memberi `verified` pada sertifikat tanpa
  URL (pertahanan berlapis).

Compare:

- Intent `compare` eksklusif untuk query dengan penanda bandingkan.
- Mendukung 2 produk (target MVP) dan 3 produk.
- Produk dibelah hanya pada penanda bandingkan, sehingga nama produk tidak
  tercampur.
- Bila satu sisi gagal diidentifikasi, laporan menyatakan perbandingan tidak
  lengkap dan **tidak** disimpan.
- Verdict memakai kelas risiko per sisi dan menyebut sisi dengan risiko terendah.

HITL:

- Kandidat ambigu (skor berdekatan, brand tidak cocok, varian tidak cocok, query
  terlalu generik) tidak dipilih otomatis.
- Status `pending` memblokir penyimpanan; `--select N` atau `auto_select`
  mencatat `selected_by` dan `selected_barcode`.
- Barcode eksplisit melewati ambiguitas teks.

Scoped verdict:

- Hanya pemeriksaan yang diminta yang dihitung.
- Pemeriksaan lain dilaporkan `not_requested`, bukan `unknown`.
- `low` tidak pernah dipakai saat data yang diminta hilang.

## 5. Degradasi OBF (jujur, bukan "melengkapi OBF")

- `scripts/audit_obf.py` → `eval/reports/obf_audit.json`.
- `docs/OBF_LIMITATIONS.md` menjelaskan temuan dan perilaku agent.

Temuan dari 16 query cache (27 produk unik):

- 31,2% query tanpa hasil.
- `ingredients_text` kosong 44,4%; hanya 12/27 (44,4%) komposisi bisa dipakai;
  2 placeholder (`"RH 180"`), 1 tanpa pemisah.
- `expiration_date` kosong 96,3%; `labels_tags` kosong 88,9%; tidak ada satu pun
  label halal di cache.
- `brands` kosong 37,0%; `product_name` kosong 11,1%.

Perilaku agent: `missing_data` eksplisit, `not_found` dibedakan dari error,
placeholder tidak dianggap komposisi, label halal saja → `label_only`, input
user → `user_input` + `label_only`, dan tidak ada verdict `low` dari data yang
tidak ada.

## Bug nyata yang ditemukan dan diperbaiki

1. **Pencocokan produk palsu.** Query "serum ajaib premium" sempat cocok ke
   produk serum acak hanya karena kata generik "serum". Sekarang kata kategori
   tidak dihitung sebagai identitas; perlu overlap kata spesifik atau brand yang
   cocok. Ini juga memperbaiki sisi compare yang sebelumnya bisa memakai produk
   salah.
2. **Compare satu referensi.** Query "bandingkan brand yang bagus" sempat
   diproses sebagai compare tanpa dua produk. Sekarang dilaporkan butuh minimal
   dua produk dan tidak disimpan.
3. **Sertifikat halal tanpa URL.** Tool sempat bisa memberi `verified` dari
   nomor sertifikat tanpa URL record. Sekarang `needs_review`, sejalan dengan
   aturan inti.

## Batas yang masih tersisa

- Test intent single-analyst dan ditulis setelah aturan; bukan bukti dua
  anotator.
- Entity brand accuracy sebagian sirkular dengan gazetteer.
- E2E memakai fake; kegagalan jaringan nyata tetap bisa berbeda.
- OBF Indonesia tetap sparse dan tidak bisa dijamin lengkap.
- Model bahan overconfident pada OOV; karena itu tidak dipakai untuk flag.
- Compare tersedia di CLI/JSON, belum ada UI khusus.
- Belum ada pengukuran latency/kegagalan live API di luar cache.

## Cara mereproduksi

```bash
uv run python scripts/eval_intent.py
uv run python scripts/eval_entities.py
uv run python scripts/eval_ingredients.py
uv run python scripts/eval_agent.py
uv run python scripts/audit_obf.py
uv run python scripts/freeze_baseline.py
uv run python scripts/make_baseline_report.py
uv run pytest -q
```
