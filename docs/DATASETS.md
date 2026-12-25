# Data Card - Detektor Skincare

Versi: 4.0 (2026-12-25)
Cakupan: semua data yang ikut di repo, sumbernya, lisensinya, cara membangun
ulang, dan batas yang tidak boleh diklaim.

Aturan umum:

- **Raw dump tidak di-commit.** Semua raw masuk `backend/data/raw/` dan
  di-ignore. Hanya subset turunan yang reprodusibel dan metadata sumber yang
  masuk repo.
- Setiap file turunan menyimpan lisensi sumbernya. Teks lengkap ada di
  `data/licenses/`; atribusi ada di `NOTICE`.
- Angka di tabel adalah hitungan file saat ini. Jika file berubah, perbarui
  tabel ini di commit yang sama.
- Konflik tidak menimpa kanonik OBF/kurasi: OBF > kurasi repo > overlay.

## 1. Inventaris

### 1.1 Data produk

| File | Baris | Sumber | Lisensi | Cara bangun ulang |
|---|---:|---|---|---|
| `data/obf_id_snapshot.jsonl` | 440 | Open Beauty Facts, filter `en:indonesia` | ODbL 1.0 / DbCL 1.0 | `uv run python scripts/build_obf_snapshot.py --input <dump.jsonl.gz>` |
| `data/obf_id_ingredient_corpus.csv` | 71 | subset snapshot yang punya `ingredients_text` | ODbL 1.0 | sama dengan di atas |
| `data/bpom_cosmetics.jsonl.gz` | 53.430 | BPOM Indonesia Product Registry, filter `NA` | CC0-1.0 (metadata Kaggle; cek ToS cekbpom) | `uv run python scripts/build_bpom_registry.py` |
| `data/sources/bpom_cosmetics.meta.json` | 1 | metadata + SHA-256 raw BPOM | - | sama |
| `data/cache/http_cache.db` | runtime | cache respons HTTP nyata | - | tidak di-commit (`data/cache/*.db`) |

Catatan BPOM: raw `NA` berisi 53.440 baris; 10 baris duplikat nomor registrasi
(termasuk varian kapitalisasi) dibuang deterministik sehingga output 53.430
baris. Semua baris `NA` tidak punya teks ingredients, jadi file ini **tidak**
mengarang komposisi. `valid_until` adalah masa berlaku notifikasi BPOM
(`product_expired`), **bukan** tanggal expired kemasan atau PAO. Lisensi Kaggle
adalah CC0, tetapi registry sumber adalah layanan publik `cekbpom.pom.go.id`;
verifikasi ToS registry sebelum redistribusi komersial. Raw tidak di-commit.

Catatan OBF: dari 483 produk Indonesia di dump penuh, 440 punya barcode + nama
(483 -> 43 tanpa salah satunya). Hanya 71 yang punya teks komposisi. Ini angka
nyata, bukan target yang bisa dilengkapi oleh model.

### 1.2 Knowledge base bahan + overlay

| File | Baris | Sumber | Lisensi | Cara bangun ulang |
|---|---:|---|---|---|
| `data/ingredients_kb.json` | 22.286 | OBF INCI taxonomy | ODbL 1.0 | `uv run python scripts/build_ingredient_dataset.py` |
| `data/ingredients_dataset.csv` | 21.909 | turunan KB (nama + fungsi) | ODbL 1.0 | sama |
| `data/behoss_ingredients.json` | 636 | behoss "Skincare ingredients decoded" | metadata CC-BY-4.0; repo MIT | salinan manual dari sumber |
| `data/comedogenic_ingredients.csv` | 261 | icecream100/comedogenic-ingredients | MIT | salinan manual dari sumber |
| `data/inci_synonyms.csv` | 49 baris alias | ditulis tangan untuk repo ini | milik proyek | edit langsung |
| `data/ingredient_aliases.json` | 680 alias | kurasi + behoss + comedogenic + overlay (CureSkin/CosFunc/EU) | campuran (lihat NOTICE) | `uv run python scripts/build_knowledge_bases.py` |
| `data/comedogenic_kb.json` | 261 | CSV di atas, dinormalisasi | MIT | sama |
| `data/ingredient_families.json` | 630 dikenal / 97 ber-flag / 12 famili behoss + 2 famili overlay | behoss + definisi repo | CC-BY-4.0 + milik proyek | sama |
| `data/brand_lexicon.json` | 59 brand kurasi + 10 brand OBF berulang + 6.961 brand BPOM berulang | gazetteer repo + OBF + BPOM | milik proyek + ODbL + CC0 | sama |
| `data/ingredient_flags_cureskin.json` | 1.369 INCI unik dari 1.448 baris | CureSkin Indian Skincare Ingredient Flags | CC-BY-4.0 | `uv run python scripts/build_ingredient_overlays.py` |
| `data/ingredient_functions_cosfunc.json` | 2.373 bahan (dari 6.747 nama ternormalisasi; 6.748 nama unik raw) | CosFunc-HO | Apache-2.0 | sama |
| `data/eu_allergens_2023_1545.json` | 82 allergen + 10 preset | EU 82 Fragrance Allergens (Reg EU 2023/1545) | MIT | sama |
| `data/sources/{cureskin,cosfunc,eu_allergens}.meta.json` | 3 | metadata + SHA-256 raw | - | sama |

Alias tidak pernah menimpa nama kanonik OBF. Alias kurasi menang saat konflik.
`ingredient_families.json` menyimpan **semua** 630 nama behoss, termasuk yang
tanpa flag, supaya "dikenal dan tidak punya famili" bisa dibedakan dari
"tidak dikenal" (abstain). Dua famili overlay (`fungal-acne`,
`pregnancy-caution`) adalah flag sumber CureSkin, bukan vonis medis.

Aturan overlay:

- CureSkin: nama dinormalisasi, duplikat digabung (flag OR, comedogenic max,
  product count max). Flag dipetakan ke `fungal-acne`, `pregnancy-caution`,
  `drying-alcohol`, `fragrance`, `eu-allergens`. Rating comedogenic hanya
  disimpan jika nama belum ada di `comedogenic_kb.json` (17 disimpan dari 46
  rating; 29 overlap dilewati). `fa_trigger` bersifat agresif di sumber
  (1.199/1.448 baris) dan tidak boleh disebut diagnosis.
- CosFunc-HO: fungsi hanya disimpan jika bahan belum ada di KB OBF atau entri
  OBF-nya kosong fungsi. 4.374 bahan yang sudah punya fungsi OBF dilewati;
  39 bahan KB tanpa fungsi boleh terisi. Fungsi dinormalisasi ke slug
  snake_case gaya OBF.
- EU 82: 82 entri dengan threshold leave-on 0.001% dan rinse-off 0.01%,
  alias, CAS/EC, grouping, dan preset essential oil. Threshold ini aturan
  label EU, bukan klaim produk Indonesia non-compliant.

### 1.3 Dataset intent dan evaluasi

| File | Baris | Sumber | Catatan |
|---|---:|---|---|
| `data/intent_dataset.csv` | 731 | sintetis, template + seed | untuk training saja |
| `eval/golden_intents_v2.csv` | 392 | seed + holdout analis pertama | dev set; aturan diiterasi di sini |
| `eval/golden_intents_test.csv` | 119 | ditulis setelah aturan | test headline; **jangan diubah** |
| `eval/golden_entities.csv` | 80 | ditulis tangan | brand sebagian sirkular |
| `eval/inci_corpus.csv` | 200 | 80 bersih + 120 dari cache OBF | mengukur coverage/OOV |
| `eval/golden_scenarios.jsonl` | 30 | skenario E2E deterministik | fake API, termasuk S17-S20 |
| `data/real_queries_template.csv` | 2 contoh | - | kerangka; isi dengan query nyata |

Query nyata (50-100) **belum tersedia**. Alur lengkapnya:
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
  -> build_obf_snapshot.py -> obf_id_snapshot.jsonl + obf_id_ingredient_corpus.csv
  -> build_ingredient_dataset.py -> ingredients_kb.json + ingredients_dataset.csv

BPOM raw CSV (tidak di-commit)
  -> build_bpom_registry.py -> bpom_cosmetics.jsonl.gz + sources/bpom_cosmetics.meta.json

CureSkin + CosFunc + EU raw (tidak di-commit)
  -> build_ingredient_overlays.py -> ingredient_flags_cureskin.json
                                    ingredient_functions_cosfunc.json
                                    eu_allergens_2023_1545.json
                                    sources/{cureskin,cosfunc,eu_allergens}.meta.json

behoss + comedogenic + inci_synonyms + OBF snapshot + BPOM + overlays
  -> build_knowledge_bases.py -> ingredient_aliases.json
                                 comedogenic_kb.json
                                 ingredient_families.json
                                 brand_lexicon.json
```

Semua builder deterministik (timestamp build tetap, tanpa sampling acak) dan
menulis JSON dengan key terurut, sehingga dua kali build menghasilkan hash yang
sama. Jalankan builder berurutan: BPOM + overlay dulu, lalu
`build_knowledge_bases.py` karena alias/brand/famili membaca output overlay.

Integrasi runtime minimal:

- `agent/tools/ingredients.py` memakai CosFunc hanya sebagai fallback fungsi
  saat KB kosong (`source="overlay"`), dan memakai rating CureSkin hanya jika
  `comedogenic_kb.json` tidak punya entri. Canonical KB dicek sebelum alias.
- `agent/tools/families.py` menambahkan flag CureSkin/EU sebagai sumber
  `overlay`/`pattern+overlay`/`function+overlay` setelah KB behoss, tanpa
  mengubah verdict `low` otomatis.
- BPOM registry **belum** otomatis mengubah status `verified`; integrasi ke
  `check_bpom` tetap pekerjaan terpisah karena menyentuh evidence/URL/verdict.

## 3. Batas yang harus disebut

1. **BPOM tanpa ingredients dan tanpa expiry kemasan.** Semua 53.430 baris `NA`
   tidak punya teks komposisi; `valid_until` adalah masa berlaku registrasi.
   Expiry kemasan/PAO tetap `missing_data`. Status BPOM di agent tidak
   otomatis `verified` dari katalog lokal.
2. **Lisensi BPOM perlu konfirmasi ToS.** Kaggle menyatakan CC0, tetapi data
   berasal dari `cekbpom.pom.go.id`; verifikasi sebelum redistribusi komersial.
3. **CureSkin bukan ground truth medis.** Flag `fa_trigger`,
   `pregnancy_caution`, dan lainnya adalah bukti sumber, bukan diagnosis.
   `fa_trigger` sangat agresif di sumber dan harus ditampilkan sebagai
   referensi.
4. **CosFunc hanya fallback.** Fungsi OBF tidak pernah ditimpa; label CosFunc
   hanya mengisi bahan/entri yang kosong dan tidak menjadi bukti medis.
5. **EU 82 bukan aturan Indonesia.** Threshold 2023/1545 adalah aturan label
   EU; file ini tidak mengklaim produk Indonesia melanggar aturan.
6. **OBF Indonesia sparse.** 71/440 produk punya komposisi. Agent mencatat
   `missing_data`, bukan menebak. Lihat `docs/OBF_LIMITATIONS.md`.
7. **Brand eval sebagian sirkular.** `eval/golden_entities.csv` memakai
   gazetteer yang sama dengan extractor. 59 brand kurasi tidak diubah; 10.427
   brand BPOM hanya disimpan sebagai frekuensi, tidak otomatis masuk exact
   gazetteer. Akurasi brand adalah batas atas.
8. **Intent test single-analyst.** 119 baris, bukan studi dua-anotator. Tidak
   ada inter-annotator agreement.
9. **Famili bahan tidak dilatih sebagai model.** Hanya 97 positif di 12 famili
   behoss. Lapisan runtime = KB + alias + pola INCI + overlay + abstain.
   Metrik "rules-only" adalah kesepakatan dengan label kurasi, bukan
   generalisasi. `family_eval.json` memisahkan `oov_corpus`/`obf_corpus`
   (tanpa overlay) dari `oov_corpus_overlay`/`obf_corpus_overlay`; angka
   overlay bukan skor benchmark behoss.
10. **Alias bahasa Indonesia terbatas.** Taksonomi OBF tidak punya sinonim
    Indonesia; alias yang ada ditulis tangan/diturunkan dari nama INCI.
11. **Query nyata belum masuk.** Tanpa 50-100 query nyata yang dibekukan, tidak
    ada klaim generalisasi di luar template sintetis.
12. **Model fungsi bahan overconfident pada OOV.** Karena itu flag risiko hanya
    memakai fungsi dari KB, bukan prediksi model.
13. **Sociolla tidak di-commit.** Katalog Sociolla hanya untuk eval internal
    dan bukan sumber brand lexicon committed.
14. **Compare hanya CLI/JSON.** Tidak ada UI atau laporan produksi.

## 4. Cara memverifikasi integritas

```bash
uv run python scripts/build_bpom_registry.py     # butuh raw BPOM
uv run python scripts/build_ingredient_overlays.py  # butuh raw CureSkin/CosFunc/EU
uv run python scripts/build_knowledge_bases.py   # bangun ulang alias/famili/brand
uv run python scripts/eval_all.py                # semua evaluasi offline
uv run python scripts/freeze_baseline.py --v4    # checksum + metrik headline v4
uv run python scripts/check_regressions.py       # bandingkan dengan manifest v4
```

`eval/frozen/manifest_v3.json` tetap immutable sebagai baseline lama.
`eval/frozen/manifest_v4.json` mencatat SHA-256 file data/eval/docs baru
(BPOM, overlay, metadata, lisensi) beserta metrik headline. Jika checksum
berubah, angka lama tidak boleh dibandingkan tanpa menyebut perubahan itu.
Raw `backend/data/raw/` tidak pernah masuk git.
