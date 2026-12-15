# Verifikasi Build — Perbaikan Tiga Bug Nyata

Tanggal: 2026-12-13
Rencana acuan: `docs/BUILD_PLAN_BUGFIX.md`
Status: selesai, terverifikasi offline.

## Hasil

### Bug 1 — kategori/marketing bukan identitas produk

- `agent/core.py` sekarang punya `MARKETING_WORDS` (`premium`, `ajaib`,
  `magic`, `best`, `terbaik`, `super`, `ultimate`, `viral`, `hits`, `murah`,
  `mahal`, `recommended`, `rekomendasi`).
- `_specific_tokens` membuang kata kategori dan kata marketing, sehingga query
  tanpa brand yang hanya berisi kata semacam itu tidak punya token identitas.
- Gate `_resolve_product` menandai hasil ambigu + HITL `pending`; kandidat
  `"X Serum Premium"` tidak lagi menang hanya karena overlap `premium`.
- Query ber-brand dan varian spesifik yang lama tetap resolve (guard anti-overfix).

Bukti:
- `tests/test_bugfix_regressions.py::test_generic_marketing_query_does_not_resolve_candidate_sharing_only_generic_words`
- `tests/test_bugfix_regressions.py::test_generic_query_without_identity_tokens_is_ambiguous`
- `tests/test_bugfix_regressions.py::test_brand_query_still_resolves_after_marketing_filter`
- Test lama `test_generic_query_does_not_resolve_to_unrelated_product`,
  `test_same_brand_wrong_variant_is_ambiguous`, dan `test_specific_variant_resolves`
  tetap lulus.

Probe langsung: kandidat `X Serum Premium` + entities
`{"brand": None, "product_name": "serum ajaib premium"}` menghasilkan
`product=None`, `ambiguous=True`, `hitl.status="pending"`.

### Bug 2 — compare wajib dua produk

- `_can_save` sekarang memblokir intent `compare` jika `comparison is None`,
  jumlah sisi kurang dari dua, ada sisi tanpa produk, atau kedua sisi merujuk
  produk yang sama.
- Gate berjalan sebelum prompt approval, jadi `auto_approve=True` tetap tidak
  bisa menyimpan laporan yang tidak lengkap.
- `_run_compare` yang sudah ada tetap menolak `refs < 2` dengan
  `compare_butuh_dua_produk` dan tidak mencari produk tunggal sebagai pengganti.
- `"brand"`/`"merek"` ditambahkan ke `FILLER_WORDS` supaya
  `"bandingkan brand yang bagus"` tidak menghasilkan nama produk palsu.

Bukti:
- `tests/test_bugfix_regressions.py::test_compare_without_two_refs_is_not_saved`
- `tests/test_bugfix_regressions.py::test_compare_missing_comparison_is_blocked`
- `tests/test_bugfix_regressions.py::test_compare_one_side_unresolved_is_not_saved`
- `tests/test_bugfix_regressions.py::test_compare_two_identical_products_is_blocked`
- Skenario beku S26 `compare_one_ref` tetap lulus tanpa diubah.

Probe langsung: `_can_save(AgentReport(intents=["compare"]))` →
`(False, 'Compare butuh dua produk yang valid.')`.

### Bug 3 — halal `verified` wajib URL publik

- `agent/tools/halal.py` menambahkan `is_public_url()`: hanya URL absolut
  `http`/`https` dengan host yang dihitung valid. URL kosong, relatif, atau
  placeholder tidak valid.
- Tool tidak lagi memberi `verified` hanya dari nomor sertifikat. Tanpa URL
  publik, status turun ke `needs_review`, `evidence_url=None`, dan nested
  `Evidence` ikut menjadi `needs_review` dengan `url=None`,
  `url_kind="api_endpoint"`.
- `agent/core.py::_get_halal` memakai aturan URL yang sama sebagai pertahanan
  berlapis, lalu menyinkronkan status/note/url/url_kind pada `chosen.evidence`.
  Fallback label OBF tetap `label_only`, bukan `verified`.
- `FakeHalal(halal_mode="no_url")` sengaja mengembalikan `verified` tanpa URL
  untuk menguji pertahanan core.

Bukti:
- `tests/test_api_failures.py::test_halal_record_without_url_is_needs_review`
  (ditambah assertion `evidence_url is None`, status evidence, dan `url_kind`)
- `tests/test_api_failures.py::test_halal_record_with_invalid_url_is_needs_review`
- `tests/test_bugfix_regressions.py::test_halal_verified_without_url_is_downgraded_in_core`
- `tests/test_bugfix_regressions.py::test_halal_with_url_and_product_match_stays_verified`
- Skenario beku S01/S05/S06/S07/S29 tetap lulus.

## Verifikasi

- `$env:PYTHONPATH='.'; uv run pytest -q`: **67 passed**
  (57 test lama + 10 test regresi baru).
- 30 skenario E2E lama: **30/30 passed**, output baru di
  `eval/reports/agent_e2e_postfix.json`.
- Pemeriksaan checksum manifest beku: **15 file, 0 mismatch**
  (`eval/frozen/baseline_manifest.json` tidak diubah).
- Probe Bug 1, Bug 2, dan Bug 3: lulus sesuai hasil di atas.

Catatan harness: `uv run pytest -q` tanpa `PYTHONPATH='.'` gagal collect karena
`agent`/`scripts` tidak ditemukan. Perintah verifikasi di atas dipakai apa
adanya; test tidak dilonggarkan.

## File berubah

- `agent/core.py` — `MARKETING_WORDS`, filter `_specific_tokens`, sinkronisasi
  evidence halal, gate simpan compare.
- `agent/tools/halal.py` — `is_public_url()` dan penurunan status tanpa URL
  publik yang valid.
- `agent/tools/entities.py` — `brand`/`merek` sebagai filler.
- `tests/fakes.py` — mode `FakeHalal(halal_mode="no_url")`.
- `tests/test_api_failures.py` — assertion tambahan + kasus URL tidak valid.
- `tests/test_bugfix_regressions.py` — file regresi baru (10 test).
- `eval/reports/agent_e2e_postfix.json` — output E2E pasca-fix (file baru,
  bukan baseline).
- `docs/BUGFIX_VERIFICATION.md` — laporan ini.

Tidak ada perubahan pada model, dataset, `eval/golden_scenarios.jsonl`,
`eval/frozen/*`, `eval/reports/agent_e2e.json`, atau
`eval/reports/baseline_v2.md`.

## Batas yang tidak berubah

- Test split intent tetap **single-analyst** dan ditulis setelah aturan; bukan
  uji buta dan bukan bukti dua anotator.
- Entity brand accuracy sebagian **sirkular** dengan gazetteer; hasil test baru
  bukan klaim akurasi entity baru.
- E2E memakai **fake**, bukan API live; kegagalan jaringan nyata tetap bisa
  berbeda.
- OBF Indonesia tetap **sparse**; data yang tidak ada tetap `missing_data`,
  bukan ditebak.
- Model bahan tetap **overconfident pada OOV**; flag risiko hanya berasal dari
  KB, bukan prediksi model.
- Compare baru tersedia di **CLI/JSON**, belum ada UI khusus.
- Tidak ada LLM API dan tidak ada klaim "haram", "aman", atau jaminan
  hukum/medis.
