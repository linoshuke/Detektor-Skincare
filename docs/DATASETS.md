# Data Card — Detektor Skincare

Versi: 3.0 (2026-12-13)
Cakupan: semua data yang ikut di repo, sumbernya, lisensinya, cara membangun
ulang, dan batas yang tidak boleh diklaim.

Aturan umum:

- **Raw dump tidak di-commit.** Hanya subset turunan yang kecil dan
  reprodusibel yang masuk repo.
- Setiap file turunan menyimpan lisensi sumbernya. Teks lengkap ada di
  `data/licenses/`; atribusi ada di `NOTICE`.
- Angka di tabel adalah hitungan file saat ini. Jika file berubah, perbarui
  tabel ini di commit yang sama.

## 1. Inventaris

### 1.1 Data produk

| File | Baris | Sumber | Lisensi | Cara bangun ulang |
|---|---:|---|---|---|
| `data/obf_id_snapshot.jsonl` | 440 | Open Beauty Facts, filter `en:indonesia` | ODbL 1.0 / DbCL 1.0 | `uv run python scripts/build_obf_snapshot.py --input <dump.jsonl.gz>` |
| `data/obf_id_ingredient_corpus.csv` | 71 | subset snapshot yang punya `ingredients_text` | ODbL 1.0 | sama dengan di atas |
| `data/cache/http_cache.db` | runtime | cache respons HTTP nyata | — | tidak di-commit (`data/cache/*.db`) |

Catatan: dari 483 produk Indonesia di dump penuh, 440 punya barcode + nama
(483 − 43 tanpa salah satunya). Hanya 71 yang punya teks komposisi. Ini angka
nyata, bukan target yang bisa "dilengkapi" oleh model.

### 1.2 Knowledge base bahan

| File | Baris | Sumber | Lisensi | Cara bangun ulang |
|---|---:|---|---|---|
| `data/ingredients_kb.json` | 22.286 | OBF INCI taxonomy | ODbL 1.0 | `uv run python scripts/build_ingredient_dataset.py` |
| `data/ingredients_dataset.csv` | 21.909 | turunan KB (nama + fungsi) | ODbL 1.0 | sama |
| `data/behoss_ingredients.json` | 636 | behoss "Skincare ingredients decoded" | metadata CC-BY-4.0; repo MIT | salinan manual dari sumber |
| `data/comedogenic_ingredients.csv` | 261 | icecream100/comedogenic-ingredients | MIT | salinan manual dari sumber |
| `data/inci_synonyms.csv` | 50 | ditulis tangan untuk repo ini | milik proyek | edit langsung |
| `data/ingredient_aliases.json` | 472 | gabungan sinonim kurasi + alias behoss + alias comedogenic | campuran (lihat NOTICE) | `uv run python scripts/build_knowledge_bases.py` |
| `data/comedogenic_kb.json` | 261 | CSV di atas, dinormalisasi | MIT | sama |
| `data/ingredient_families.json` | 630 dikenal / 97 ber-flag / 12 famili | behoss | CC-BY-4.0 | sama |
| `data/brand_lexicon.json` | 59 brand kurasi + 10 brand OBF berulang | gazetteer repo + snapshot OBF | milik proyek + ODbL | sama |

Alias tidak pernah menimpa nama kanonik OBF. Alias kurasi menang saat konflik.
`ingredient_families.json` menyimpan **semua** 630 nama behoss, termasuk yang
tanpa flag, supaya "dikenal dan tidak punya famili" bisa dibedakan dari
"tidak dikenal" (abstain).

### 1.3 Dataset intent dan evaluasi

| File | Baris | Sumber | Catatan |
|---|---:|---|---|
| `data/intent_dataset.csv` | 731 | sintetis, template + seed | untuk training saja |
| `eval/golden_intents_v2.csv` | 392 | seed + holdout analis pertama | dev set; aturan diiterasi di sini |
| `eval/golden_intents_test.csv` | 119 | ditulis setelah aturan | test headline; **jangan diubah** |
| `eval/golden_entities.csv` | 80 | ditulis tangan | brand sebagian sirkular |
| `eval/inci_corpus.csv` | 200 | 80 bersih + 120 dari cache OBF | mengukur coverage/OOV |
| `eval/golden_scenarios.jsonl` | 30 | skenario E2E deterministik | fake API, termasuk S17–S20 |
| `data/real_queries_template.csv` | 2 contoh | — | kerangka; isi dengan query nyata |

Query nyata (50–100) **belum tersedia**. Alur lengkapnya:
`docs/REAL_QUERY_PROTOCOL.md`. Setelah diisi, file dibekukan dengan
`scripts/validate_real_queries.py --freeze`, dan checksum-nya masuk
`eval/frozen/real_queries_manifest.json`.

### 1.4 Model

| File | Isi | Dibangun oleh |
|---|---|---|
| `models/intent_clf.joblib` | TF-IDF char + OvR logistic; pipeline kalibrasi terpisah | `scripts/train_intent.py` |
| `models/intent_metrics.json` | micro/macro F1, per-label, ECE | sama |
| `models/ingredient_clf.joblib` | OvR char n-gram untuk fungsi bahan | `scripts/train_ingredient.py` |
| `models/metrics.json` | micro/macro F1 in-distribution | sama |

Model joblib di-ignore dari git (`models/*.joblib`); metrik JSON ikut.

## 2. Alur turunan

```text
OBF dump (tidak di-commit)
  └─ build_obf_snapshot.py → obf_id_snapshot.jsonl + obf_id_ingredient_corpus.csv
  └─ build_ingredient_dataset.py → ingredients_kb.json + ingredients_dataset.csv

behoss + comedogenic + inci_synonyms + OBF snapshot
  └─ build_knowledge_bases.py → ingredient_aliases.json
                               comedogenic_kb.json
                               ingredient_families.json
                               brand_lexicon.json
```

Semua builder deterministik (tanpa sampling acak) dan menulis JSON dengan key
terurut, sehingga dua kali build menghasilkan hash yang sama.

## 3. Batas yang harus disebut

1. **OBF Indonesia sparse.** 71/440 produk punya komposisi. Agent mencatat
   `missing_data`, bukan menebak. Lihat `docs/OBF_LIMITATIONS.md`.
2. **Brand eval sebagian sirkular.** `eval/golden_entities.csv` memakai
   gazetteer yang sama dengan extractor. Akurasi brand adalah batas atas.
3. **Intent test single-analyst.** 119 baris, bukan studi dua-anotator. Tidak
   ada inter-annotator agreement.
4. **Famili bahan tidak dilatih sebagai model.** Hanya 97 positif di 12 famili.
   Lapisan runtime = KB + alias + pola INCI + abstain. Metrik "rules-only"
   adalah kesepakatan dengan label kurasi, bukan generalisasi.
5. **Alias bahasa Indonesia terbatas.** Taksonomi OBF tidak punya sinonim
   Indonesia; alias yang ada ditulis tangan/diturunkan dari nama INCI.
6. **Query nyata belum masuk.** Tanpa 50–100 query nyata yang dibekukan, tidak
   ada klaim generalisasi di luar template sintetis.
7. **Model fungsi bahan overconfident pada OOV.** Karena itu flag risiko hanya
   memakai fungsi dari KB, bukan prediksi model.
8. **Compare hanya CLI/JSON.** Tidak ada UI atau laporan produksi.

## 4. Cara memverifikasi integritas

```bash
uv run python scripts/build_knowledge_bases.py     # bangun ulang KB
uv run python scripts/freeze_baseline.py --v3      # checksum + metrik headline
uv run python scripts/eval_all.py                  # semua evaluasi offline
```

`eval/frozen/manifest_v3.json` mencatat SHA-256 setiap file data/eval/model yang
menentukan angka. Jika checksum berubah, angka lama tidak boleh dibandingkan
tanpa menyebut perubahan itu.
