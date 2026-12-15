# Batas Open Beauty Facts (dan cara agent menanganinya)

Dokumen ini menjelaskan **mengapa** kelengkapan data OBF untuk produk Indonesia
tidak bisa dijadikan target perbaikan MVP, dan **apa** yang dilakukan agent saat
data tidak lengkap. Angka diambil dari `eval/reports/obf_audit.json`, yang
dihasilkan `scripts/audit_obf.py` dari cache respons nyata di
`data/cache/http_cache.db`.

## Sampel yang diaudit

- 16 query pencarian bebas (development-time), 27 produk unik.
- Cache adalah **convenience sample**, bukan sampel acak OBF. Angka di bawah
  menggambarkan apa yang dilihat agent saat diuji, bukan kelengkapan seluruh
  basis data OBF.

## Temuan

| Metrik | Nilai | Arti |
|---|---|---|
| Query tanpa hasil | 31,2% (5/16) | Pencarian teks bebas Indonesia sering gagal menemukan apa pun. |
| `ingredients_text` kosong | 44,4% | Hampir separuh produk tidak punya komposisi. |
| `ingredients_text` hanya placeholder | 2 produk | Contoh nyata: `"RH 180"` — bukan daftar bahan. |
| `ingredients_text` tanpa pemisah | 1 produk | Satu blok teks, tidak bisa dipecah per bahan. |
| Komposisi yang bisa dipakai | 12/27 (44,4%) | Minoritas record bisa dianalisis bahan. |
| `expiration_date` kosong | 96,3% | Tanggal kedaluwarsa hampir selalu tidak ada. |
| `labels_tags` kosong | 88,9% | Label (termasuk halal) hampir tidak pernah terisi. |
| `labels_tags` mengandung "halal" | 0 produk | Tidak ada satu pun record cache yang bisa dipakai sebagai bukti halal. |
| `brands` kosong | 37,0% | Brand sering hilang, mempersulit pencocokan produk. |
| `product_name` kosong | 11,1% | Sebagian record bahkan tidak punya nama. |

Kesimpulan: kelengkapan OBF Indonesia **memang rendah**. Menambah scraper atau
menganggap OBF sebagai sumber kebenaran tidak akan memperbaiki ini; yang bisa
dikendalikan adalah bagaimana agent melaporkan ketiadaan data.

## Perilaku agent (degradasi jujur)

1. **Data hilang dicatat, bukan ditebak.**
   `missing_data` memuat alasan konkret seperti
   `komposisi_tidak_tersedia`, `tanggal_expired_tidak_tersedia`, dan
   `produk_tidak_ditemukan_di_openbeautyfacts`.

2. **Kegagalan API dibedakan dari data kosong.**
   Timeout/HTTP error → `openbeautyfacts_error` + status `unknown`; respons
   sukses tanpa produk → `not_found`. Keduanya tidak pernah menjadi `verified`.

3. **Placeholder tidak dianggap komposisi.**
   String pendek tanpa pemisah (mis. `"RH 180"`) tetap diproses sebagai teks,
   tetapi status evidence bahan menjadi `insufficient_data`/`needs_review`,
   bukan `verified`.

4. **Label halal saja bukan bukti sertifikat.**
   Jika OBF hanya punya label (dan bukan record sertifikat), status halal
   dilaporkan `label_only` dengan risiko `medium`. `verified` hanya diberikan
   bila ada record sumber dengan URL publik yang bisa diperiksa.

5. **Fallback ke input user, dengan status berbeda.**
   User boleh mengetik tanggal kedaluwarsa atau komposisi sendiri. Evidence-nya
   diberi `url_kind=user_input` dan `status=label_only`; sistem menyatakan data
   belum diverifikasi terhadap kemasan fisik.

6. **Tidak ada penilaian "aman" dari data yang tidak ada.**
   Verdict `low` hanya muncul jika semua pemeriksaan yang diminta benar-benar
   tersedia. Data hilang menghasilkan `unknown`/`insufficient_data`, bukan
   `low`.

## Batas yang tersisa

- Cakupan merek/produk Indonesia di OBF tetap tidak bisa dijamin; agent bisa
  gagal menemukan produk yang jelas ada di pasaran.
- Pencocokan produk bergantung pada nama/brand yang sering tidak lengkap;
  kandidat ambigu diserahkan ke manusia (HITL), bukan dipilih otomatis.
- Audit ini tidak mengukur akurasi data OBF yang ada, hanya keberadaannya.
- Cache berisi query pengembangan, jadi angka bisa berubah bila query diulang
  di waktu lain.
