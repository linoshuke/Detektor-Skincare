# Rencana Build — Perbaikan Tiga Bug Nyata

Dokumen ini adalah instruksi kerja untuk model build. Fokusnya hanya tiga bug
yang ditemukan saat build: pencocokan produk generik, compare tanpa dua produk,
dan sertifikat halal tanpa URL. Tidak ada fitur baru, tidak ada retraining, dan
tidak ada perubahan pada baseline beku.

Snapshot kode: 2026-12-13. Sebagian guard sudah ada di snapshot ini. Jangan
menulis ulang dari nol: verifikasi guard yang ada, tutup sisa lubang, lalu
buktikan dengan regression test. Jangan mengubah test lama agar lulus.

## 0. Target yang harus dicapai

| # | Bug | Perilaku benar setelah fix | Bukti minimum |
|---|---|---|---|
| 1 | `"serum ajaib premium"` bisa memilih serum acak | Kata kategori dan kata marketing tidak boleh menjadi identitas produk. Tanpa brand, query yang hanya berisi kata semacam ini tidak boleh auto-pilih; hasilnya ambigu/HITL atau klarifikasi. | Produk kandidat yang kebetulan bernama `"X Serum Premium"` tetap tidak boleh terpilih. |
| 2 | `"bandingkan brand yang bagus"` diproses tanpa dua produk | Compare dengan kurang dari dua referensi harus ditolak, diberi `compare_butuh_dua_produk`, dan tidak disimpan. Satu sisi gagal resolve juga memblokir simpan. | `data_quality.saved == false`, tidak ada file laporan, verdict `insufficient_data`. |
| 3 | Tool halal bisa memberi `verified` dari nomor sertifikat tanpa URL | `verified` hanya jika ada nomor sertifikat **dan** URL record publik. Tanpa URL: `needs_review` di tool dan di core; evidence tidak boleh berstatus `verified`. | Tool test + core test dengan fake yang sengaja mengembalikan `verified` tanpa URL. |

## 1. Kondisi awal (baca sebelum mengubah kode)

| Bug | Yang sudah ada | Sisa yang harus ditutup |
|---|---|---|
| 1 | `agent/core.py` punya daftar kata generik dan guard di `_resolve_product`; `tests/test_verdict_and_resolution.py` sudah punya test query generik. | Kata marketing seperti `premium` dan `ajaib` belum masuk daftar non-identitas. Kandidat `"X Serum Premium"` masih bisa menang karena overlap `premium`. Test lama tidak menangkap ini karena fake catalog tidak punya kandidat tersebut. Daftar kata juga terduplikasi antara `core.py` dan `tools/entities.py`. |
| 2 | `_run_compare` sudah menolak `len(refs) < 2`; `_can_save` sudah memblokir `compare_butuh_dua_produk`; S26 di `eval/golden_scenarios.jsonl` sudah ada. | `_can_save` belum memblokir compare jika `report.comparison is None` (mis. step compare error). `"brand"` masih bisa dianggap nama produk oleh entity extractor. |
| 3 | `HalalClient._normalize` dan `_get_halal` sudah mengecek URL; `tests/test_api_failures.py` sudah menguji record tanpa URL. | Belum ada test core-level dengan fake yang sengaja mengembalikan `verified` tanpa URL. Konsistensi `HalalResult.evidence` saat status diturunkan belum diuji. |

Probe yang harus gagal sebelum fix dan lulus sesudahnya:

```python
# Bug 1: kata marketing tidak boleh menyelamatkan kandidat
candidates = [Product(barcode="1", name="X Serum Premium", brand="X")]
entities = {"brand": None, "product_name": "serum ajaib premium"}
resolved = agent._resolve_product(
    candidates, entities, "cek serum ajaib premium", AgentReport(query="cek serum ajaib premium")
)
assert resolved.product is None
assert resolved.ambiguous is True

# Bug 2: compare tanpa dua produk tidak boleh lolos gate simpan
report = AgentReport(query="bandingkan brand yang bagus", intents=["compare"])
assert agent._can_save(report)[0] is False
```

Catatan Bug 1: brand tetap identitas. Query ber-brand seperti `"hanasui lip
cream"` boleh tetap resolve seperti perilaku sekarang; jangan mengubahnya tanpa
test baru, karena itu akan meregresi skenario S17–S20. Yang diperbaiki adalah
query **tanpa brand** yang hanya berisi kategori/marketing.

## 2. Aturan kerja

- Jangan retrain `models/intent_clf.joblib` atau `models/ingredient_clf.joblib`.
- Jangan mengubah `eval/golden_intents_test.csv`, `eval/frozen/*`,
  `eval/golden_scenarios.jsonl`, atau angka di `eval/reports/baseline_v2.md`.
- Jangan menjalankan script yang menimpa laporan beku. Untuk E2E, pakai
  `--out` ke file baru.
- Jangan menambah UI, LLM API, data source baru, atau klaim medis/hukum.
- Jangan mengubah label intent hanya agar test lulus. `"bandingkan brand yang
  bagus"` tetap berlabel `compare`; yang ditolak adalah alur runtime-nya.
- Jangan mengubah 30 skenario lama. Tambah regression test terpisah.
- Jika `uv run pytest` gagal collect karena `agent` tidak ditemukan, jalankan
  dari PowerShell dengan `$env:PYTHONPATH='.'; uv run pytest -q`. Itu masalah
  harness, bukan bug produk.

## 3. Bug 1 — kategori/marketing bukan identitas

### 3.1 Kontrak

1. Kata kategori (`serum`, `toner`, `sunscreen`, `moisturizer`, `cleanser`,
   `cream`, `mask`, `gel`, `essence`, `lotion`, dan varian ejaan yang sudah ada)
   tidak boleh menjadi bukti identitas produk.
2. Kata marketing/puffery (`premium`, `ajaib`, `magic`, `best`, `terbaik`,
   `super`, `ultimate`, `viral`, `hits`, `murah`, `mahal`, `recommended`,
   `rekomendasi`) juga tidak boleh menjadi identitas.
3. Tanpa barcode dan tanpa brand: auto-pilih hanya boleh jika ada token
   identitas yang benar-benar cocok dengan kandidat. Jika tidak ada token
   identitas, hasilnya ambigu (`needs_clarification` atau HITL pending), bukan
   produk acak.
4. Dengan brand: brand match tetap menjadi dasar seperti perilaku sekarang.
   Kategori tidak dihitung sebagai token identitas; pada query ber-brand,
   kategori hanya membantu pencarian. Jangan memperketat query ber-brand di
   luar scope bug ini.
5. Barcode eksplisit tetap melewati semua ambiguitas teks.

### 3.2 Implementasi minimum

`agent/core.py`:

- Tambahkan `MARKETING_WORDS` (konservatif; jangan masukkan nama lini produk
  seperti `bright`, `glow`, `acne`, atau `uv` yang sudah ada di daftar kategori).
- Ubah `_specific_tokens` agar membuang token di `MARKETING_WORDS` selain
  `GENERIC_PRODUCT_WORDS`.
- Jangan mengubah `_score_candidates` kecuali perlu; keputusan aman harus
  diambil di gate `_resolve_product`, bukan hanya dari skor.
- Di `_resolve_product`, pertahankan struktur sekarang:
  - tanpa brand: `q_specific` kosong → ambigu; ada `q_specific` tetapi tidak
    overlap dengan kandidat → ambigu;
  - dengan brand: brand match tetap boleh; varian dicek seperti sekarang;
  - barcode → tidak ambigu.

Opsional tetapi disarankan: pindahkan daftar kategori ke
`agent/tools/entities.py` sebagai satu sumber, lalu impor di `core.py`. Jika
dilakukan, jangan mengubah perilaku `has_specific_product` untuk kata marketing
tanpa test intent; bug ini cukup diselesaikan di layer resolusi.

`agent/tools/entities.py` (hanya jika diperlukan untuk Bug 2):

- Tambahkan `"brand"` dan `"merek"` ke `FILLER_WORDS`, supaya
  `"bandingkan brand yang bagus"` tidak menghasilkan `product_name: "brand"`.

### 3.3 Regression test

Tambahkan ke `tests/test_verdict_and_resolution.py` atau file baru
`tests/test_bugfix_regressions.py`:

- `test_generic_marketing_query_does_not_resolve_candidate_sharing_only_generic_words`
  - kandidat: `Product(barcode="1", name="X Serum Premium", brand="X")`
  - entities: `{"brand": None, "product_name": "serum ajaib premium"}`
  - assert `resolved.product is None`, `resolved.ambiguous is True`,
    `report.hitl.status == "pending"`.
- `test_generic_query_without_identity_tokens_is_ambiguous`
  - query `"cek serum ajaib premium"` dengan kandidat serum apa pun;
  - assert tidak ada produk terpilih.
- `test_brand_query_still_resolves` (guard anti-overfix)
  - `"cek hanasui lip cream"` seperti S17–S20 tetap memilih produk yang sama.
- `test_specific_variant_still_resolves` sudah ada; jangan diubah.

Acceptance Bug 1: probe di atas lulus; S17–S20 dan S24–S27 tetap lulus.

## 4. Bug 2 — compare wajib dua produk

### 4.1 Kontrak

1. Intent `compare` dengan kurang dari dua referensi valid:
   - tambahkan `compare_butuh_dua_produk` ke `missing_data`;
   - `comparison.conclusion` menyebut butuh minimal dua produk;
   - verdict `insufficient_data` (bukan `low`);
   - tidak ada pencarian produk tunggal sebagai pengganti;
   - tidak ada HITL palsu yang menawarkan satu kandidat;
   - tidak disimpan, termasuk saat `--approve`.
2. Dua referensi tetapi satu sisi gagal resolve: tambahkan
   `compare_produk_tidak_lengkap`; jangan simpan.
3. `report.comparison is None` karena tool error/exception: jangan simpan.
4. Dua referensi yang resolve ke produk yang sama: idealnya juga ditolak
   sebagai bukan dua produk. Ini opsional, tetapi jangan sampai lolos tanpa
   sadar.
5. `"bandingkan brand yang bagus"` tetap berintent `compare`; runtime yang
   menolak, bukan labelnya.

### 4.2 Implementasi

`agent/core.py` — `_can_save`:

```python
if "compare" in report.intents:
    comp = report.comparison
    if comp is None or len(comp.sides) < 2:
        return False, "Compare butuh dua produk yang valid."
    if any(side.product is None for side in comp.sides):
        return False, "Perbandingan belum lengkap; satu atau lebih produk tidak teridentifikasi."
    # opsional: tolak produk duplikat
    ids = [(side.product.barcode or side.product.name) for side in comp.sides]
    if len(set(ids)) < len(ids):
        return False, "Compare butuh dua produk yang berbeda."
```

Pertahankan pengecekan `compare_butuh_dua_produk` yang sudah ada. Gate baru
harus berjalan sebelum prompt approval, jadi `auto_approve=True` pun tidak bisa
menyimpan laporan yang tidak lengkap.

`agent/core.py` — `_run_compare`:

- Pertahankan early return untuk `len(refs) < 2`.
- Pastikan `report.comparison` tetap dibuat dengan `sides=[]`, conclusion
  eksplisit, dan `confidence="low"`.
- Jangan memanggil OBF untuk satu produk jika refs kurang dari dua.

`agent/tools/entities.py`:

- `"brand"`/`"merek"` sebagai filler (lihat Bug 1) agar query contoh tidak
  menghasilkan produk palsu.

### 4.3 Regression test

- `test_compare_without_two_refs_is_not_saved`
  - jalankan agent dengan `save_reports=True`, `save_dir=tmp_path`,
    `auto_approve=True`, query `"bandingkan brand yang bagus"`;
  - assert `report.data_quality["saved"] is False`;
  - assert `"compare_butuh_dua_produk" in report.missing_data`;
  - assert `"minimal dua"` ada di `report.comparison.conclusion`;
  - assert `list(tmp_path.glob("*.json")) == []`.
- `test_compare_missing_comparison_is_blocked`
  - `AgentReport(query="bandingkan ...", intents=["compare"])` tanpa
    `comparison`; assert `_can_save(report)[0] is False`.
- `test_compare_one_side_unresolved_is_not_saved`
  - satu ref valid, satu ref `"serum ajaib premium"`;
  - assert `compare_produk_tidak_lengkap` dan tidak ada file.
- S26 yang sudah ada tidak boleh diubah; ia tetap menjadi bukti perilaku dasar.

## 5. Bug 3 — halal `verified` wajib URL

### 5.1 Kontrak

1. Tool layer:
   - `verified` hanya jika `certificate_no` ada **dan** URL record publik valid;
   - tanpa URL / URL kosong / URL tidak valid → `needs_review`;
   - `Evidence` di dalam `HalalResult` harus mengikuti status luar:
     `status="needs_review"`, `url=None`, `url_kind="api_endpoint"` jika tidak
     ada URL publik;
   - catatan eksplisit menyebut nomor sertifikat ada tetapi URL tidak ada.
2. Core layer (pertahanan berlapis):
   - `verified` hanya jika tool sudah `verified`, URL publik valid, dan record
     benar-benar cocok dengan produk terpilih (`match == "product"`);
   - produk belum teridentifikasi, mismatch, brand-only, atau `unknown` →
     `needs_review`;
   - `halal_status` evidence tidak boleh `verified` jika URL tidak ada;
   - fallback label OBF tetap `label_only`, bukan `verified`.
3. URL minimal harus non-kosong. Lebih baik validasi absolut `http://` atau
   `https://`; URL relatif/placeholder diperlakukan `needs_review`.
4. Jangan mengubah aturan BPOM yang sudah analog; jika refactor, jalankan S07
   dan test BPOM yang ada.

### 5.2 Implementasi

`agent/tools/halal.py`:

- Tambahkan helper kecil, misalnya `_is_public_url(url)`, yang menerima hanya
  string non-kosong dengan scheme `http`/`https` dan host.
- Di `_normalize`, gunakan helper itu untuk menentukan `status` dan `Evidence`.
- Jangan hanya mengecek `cert`; URL adalah syarat terpisah.

`agent/core.py` — `_get_halal`:

- Gunakan aturan URL yang sama; jangan mengandalkan `chosen.status` dari tool.
- Setelah semua downgrade, sinkronkan `chosen.evidence` jika ada:
  status, `url`, `url_kind`, dan `note` harus sama dengan status luar.
- Pertahankan fallback `label_only` dan aturan mismatch/brand-only yang sudah
  ada.

`tests/fakes.py`:

- Tambahkan `halal_mode="no_url"` yang **sengaja** mengembalikan
  `HalalResult(status="verified", certificate_no=..., evidence_url=None, ...)`.
  Fake ini mensimulasikan tool/API yang masih overclaim; tujuannya menguji
  pertahanan core, bukan mengubah skenario lama.

### 5.3 Regression test

- Tool: `tests/test_api_failures.py` sudah punya
  `test_halal_record_without_url_is_needs_review`; tambahkan assertion
  `evidence_url is None`, `evidence.status == "needs_review"`, dan
  `evidence.url_kind == "api_endpoint"`.
- Tool: tambahkan kasus URL tidak valid (`"not-a-url"` atau string kosong) →
  `needs_review`.
- Core: `test_halal_verified_without_url_is_downgraded_in_core`
  - agent dengan `FakeHalal(halal_mode="no_url")`, query
    `"cek halal wardah uv shield"`;
  - assert `report.halal.status == "needs_review"`;
  - assert `report.verdict["overall_risk"] == "medium"`;
  - assert evidence `halal_status` berstatus `needs_review`, `url is None`,
    `url_kind == "api_endpoint"`;
  - assert tidak ada evidence `halal_status` berstatus `verified`.
- Core: `test_halal_with_url_and_product_match_stays_verified` dapat memakai
  S01/fake default; jangan mengubah S01.
- Core: mismatch dengan URL tetap `needs_review` (S05/S06 sudah mencakup).

## 6. Regression suite dan evaluasi

Test baru boleh berupa file terpisah `tests/test_bugfix_regressions.py` agar
tidak mencampur 30 skenario beku. Jika ingin menambah E2E, buat file baru
`eval/regression_scenarios.jsonl` dan jalankan:

```powershell
$env:PYTHONPATH='.'
uv run python scripts/eval_agent.py --scenarios eval/regression_scenarios.jsonl --out eval/reports/agent_regression.json
```

Jangan menulis ke `eval/golden_scenarios.jsonl` atau
`eval/reports/agent_e2e.json` yang dibekukan.

Perintah verifikasi wajib:

```powershell
$env:PYTHONPATH='.'
uv run pytest -q
```

Target: semua test lama tetap lulus (snapshot ini 57 passed) + test regresi baru.
Jalankan juga 30 skenario lama ke file baru untuk memastikan tidak ada regresi:

```powershell
$env:PYTHONPATH='.'
uv run python scripts/eval_agent.py --out eval/reports/agent_e2e_postfix.json
```

Jangan mengklaim angka baru sebagai baseline. Ini bukti regresi pasca-freeze,
bukan baseline generalisasi baru.

## 7. Definition of done

- [ ] Bug 1: query tanpa brand yang hanya berisi kategori/marketing tidak
      memilih produk; kandidat `"X Serum Premium"` tidak lolos; query varian
      spesifik dan query ber-brand yang lama tetap lulus.
- [ ] Bug 2: compare tanpa dua referensi ditolak sebelum approval dan tidak
      menghasilkan file; `comparison is None` juga diblokir; satu sisi gagal
      resolve tidak disimpan.
- [ ] Bug 3: tool dan core sama-sama menurunkan `verified` tanpa URL ke
      `needs_review`; evidence konsisten; URL valid + product match tetap
      `verified`; mismatch/brand-only tetap `needs_review`.
- [ ] `pytest -q` lulus; 30 skenario lama lulus; tidak ada file beku yang
      berubah.
- [ ] Laporan handoff menyebut file yang diubah, hasil test, dan batas yang
      belum berubah.

## 8. Batas yang tetap jujur

Jangan mengubah, menghapus, atau mengklaim hal-hal berikut selesai:

- Test split intent **single-analyst** dan ditulis setelah aturan; bukan uji
  buta dan bukan bukti dua anotator.
- Entity brand accuracy sebagian **sirkular** dengan gazetteer; jangan menambah
  klaim akurasi entity dari test baru.
- E2E memakai **fake**, bukan API live; kegagalan jaringan nyata tetap bisa
  berbeda.
- OBF Indonesia tetap **sparse**; data yang tidak ada tetap `missing_data`,
  bukan ditebak.
- Model bahan **overconfident pada OOV**; karena itu flag risiko hanya boleh
  berasal dari KB, bukan prediksi model.
- Compare baru tersedia di **CLI/JSON**, belum ada UI khusus.
- Tidak ada LLM API, tidak ada klaim "haram", "aman", atau jaminan hukum/medis.

## 9. Format laporan handoff

Setelah selesai, tulis `docs/BUGFIX_VERIFICATION.md` (file baru) berisi:

```markdown
## Hasil
- Bug 1: <ringkasan + test yang membuktikan>
- Bug 2: <ringkasan + test yang membuktikan>
- Bug 3: <ringkasan + test yang membuktikan>

## Verifikasi
- `uv run pytest -q`: <jumlah> passed
- 30 skenario lama: <jumlah>/30, output di <path>
- Probe Bug 1/2/3: lulus

## File berubah
- <daftar file>

## Batas yang tidak berubah
- <ringkasan bagian 8>
```

Jangan mengedit `eval/frozen/baseline_manifest.json` atau
`eval/reports/baseline_v2.md`. Jika hasil test berbeda dari ekspektasi, laporkan
apa adanya; jangan menurunkan standar test agar hijau.
