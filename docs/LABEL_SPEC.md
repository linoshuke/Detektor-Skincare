# Label Specification — Detektor Skincare

Versi: 2.0 (2026-12-13)
Berlaku untuk: `eval/golden_intents_v2.csv`, `eval/golden_entities.csv`,
`eval/golden_scenarios.jsonl`, dan evaluasi model.

Dokumen ini mendefinisikan **apa yang diukur**. Tanpa definisi yang stabil,
angka evaluasi tidak bisa dibandingkan antar-percobaan.

## 1. Prinsip umum

1. Label menggambarkan **niat pengguna**, bukan kemampuan sistem saat ini.
   Query yang menyebut produk + "halal" tetap berlabel `check_halal` walaupun
   entity extractor sedang gagal menemukan brand.
2. Satu query boleh punya **lebih dari satu intent**. Urutan label tidak
   bermakna; evaluasi memakai himpunan (set).
3. Jangan menambah label yang tidak ada di daftar. Jika niat tidak tercakup,
   pakai `clarify` dan catat di `notes`.
4. Evaluasi intent memakai teks query **apa adanya** (setelah normalisasi
   whitespace + lowercase). Tidak ada penghapusan kata kunci manual.
5. Data uji tidak boleh dibuat dari template yang sama dengan data latih.
   Setiap baris punya `source` dan `split` yang jujur.

## 2. Label intent

| Label | Definisi | Contoh pemicu |
|---|---|---|
| `check_product` | Pengguna ingin mengetahui/mengidentifikasi produk tertentu (nama, brand, barcode, keberadaan di database). | "cek wardah sunscreen", "barcode 899... ini produk apa" |
| `check_halal` | Pengguna menanyakan status sertifikat/label halal. | "sudah halal belum", "nomor sertifikat BPJPH" |
| `check_bpom` | Pengguna menanyakan izin edar/notifikasi BPOM. | "nomor bpom", "terdaftar bpom ga" |
| `check_expiry` | Pengguna menanyakan tanggal kedaluwarsa, PAO, atau masa pakai setelah dibuka. Termasuk pertanyaan konsep PAO. | "expired kapan", "PAO 12M artinya apa" |
| `check_ingredients` | Pengguna menanyakan komposisi/fungsi bahan, kandungan aktif, atau bahan yang perlu diwaspadai. | "kandungannya apa", "ada parfum ga" |
| `compare` | Pengguna meminta perbandingan **dua atau lebih produk**. | "bandingin A dan B", "A vs B" |
| `clarify` | Tidak ada produk spesifik dan bukan pertanyaan konsep yang bisa dijawab tool. Sistem harus bertanya balik. | "cek dong", "aman ga", "bpom?" |

### 2.1 Aturan `check_product`

- Tambahkan `check_product` jika query menyebut produk/brand/barcode **dan**
  meminta pemeriksaan apa pun.
- Jangan tambahkan `check_product` untuk pertanyaan konsep murni tanpa produk:
  "apa itu PAO" → `check_expiry`; "apa bedanya BPJPH dan MUI" → `clarify`.
- Query yang hanya berisi barcode → `check_product`.

### 2.2 Aturan `clarify`

`clarify` dipakai jika **semua** kondisi berikut benar:

- tidak ada brand, barcode, atau nama produk yang cukup spesifik;
- **tidak ada domain** yang jelas (halal/BPOM/expired/bahan/compare);
- bukan pertanyaan konsep yang bisa dijawab tool.

Pertanyaan konsep yang masih punya domain tetap diberi label domainnya, bukan
`clarify`. Contoh: "apa bedanya BPJPH dan MUI" → `check_halal`;
"apakah BPOM mengatur klaim non comedogenic" → `check_bpom`; "apa itu PAO" →
`check_expiry`. Planner boleh memilih langkah klarifikasi saat runtime karena
tidak ada produk, tetapi label intent tetap menggambarkan domain pertanyaan.

`clarify` tidak boleh digabung dengan label lain. Jika ragu antara
`check_product` dan `clarify`, pilih `clarify` hanya ketika tidak ada petunjuk
produk sama sekali.

### 2.3 Aturan `compare`

- `compare` berdiri sendiri; tidak perlu `check_product`.
- Baris seed lama yang menggabungkan `compare` dengan label lain dinormalisasi
  ke `compare` saja di v2 agar konsisten dengan aturan ini. Perubahan ini
  definisional, bukan penyesuaian terhadap prediksi model.
- Minimal dua produk harus bisa diidentifikasi dari teks. Jika hanya satu,
  label tetap `compare` (niat pengguna), tetapi skenario E2E harus mengharapkan
  klarifikasi.
- Perbandingan konsep ("bedanya niacinamide dan vitamin C") tetap `compare`
  secara niat, tetapi sistem boleh menjawab dengan klarifikasi bahwa yang bisa
  dibandingkan adalah produk.

### 2.4 Multi-intent

Contoh:

| Query | Label |
|---|---|
| "cek halal dan bpom wardah sunscreen" | `check_product`, `check_halal`, `check_bpom` |
| "kandungan, expired, halal somethinc" | `check_product`, `check_ingredients`, `check_expiry`, `check_halal` |
| "bandingin azarine dan carasun" | `compare` |

## 3. Slice evaluasi

Setiap baris golden set boleh punya `tags` (dipisah `|`). Slice minimal:

- `source`: `manual` (seed), `paraphrase` (seed), `analyst_holdout` (v2).
- `split`: `seed` (data lama) atau `holdout` (data v2 independen).
- `tag:typo` — ada typo/penulisan brand tidak baku.
- `tag:code_switch` — campur Indonesia–Inggris.
- `tag:generic` — pertanyaan konsep tanpa produk.
- `tag:compare` — query perbandingan.
- `tag:multi` — lebih dari satu intent pemeriksaan.

Metrik wajib dilaporkan untuk: keseluruhan, `split=holdout`, `source`, dan
`tag=generic`.

## 4. Audit leakage

Leakage didefinisikan sebagai:

1. **Exact duplicate** setelah normalisasi (lowercase, whitespace, tanda baca
   dirapikan) antara golden set dan `data/intent_dataset.csv`.
2. **Near duplicate** dengan rasio kemiripan `difflib.SequenceMatcher >= 0.90`.

Aturan:

- Baris yang leakage **tetap dilaporkan** di metrik penuh.
- Metrik utama untuk klaim kesiapan adalah **clean metrics** (tanpa leakage).
- Jika satu baris holdout leakage, baris itu harus diganti, bukan dihapus diam-diam.

## 5. Status bukti (evidence)

Setiap klaim material harus punya `Evidence` dengan field:
`id, claim, value, source, url, url_kind, fetched_at, cache_age_s, confidence,
status`.

| Status | Arti |
|---|---|
| `verified` | Ada record sumber yang secara eksplisit mendukung klaim (mis. nomor sertifikat). |
| `label_only` | Hanya ada label di kemasan/data produk; bukan bukti sertifikat. |
| `not_found` | Sumber dicek, record tidak ditemukan. Bukan berarti "tidak halal". |
| `unknown` | Sumber tidak bisa dicek (tanpa key, timeout, error). |
| `needs_review` | Ada record tetapi tidak cocok/butuh verifikasi manusia. |
| `expired` | Tanggal kedaluwarsa sudah lewat. |
| `ok` | Tanggal masih berlaku. |
| `insufficient_data` | Data yang dibutuhkan tidak tersedia. |

Aturan aman:

- Jangan pernah memakai `verified` jika `url` kosong dan `url_kind` bukan
  `public_record`.
- `api_endpoint` hanya boleh untuk bukti bahwa pencarian dilakukan, bukan bukti
  isi record.
- Klaim "halal" tidak boleh diturunkan dari label saja tanpa status
  `label_only`.

## 6. Kelas risiko verdict

| Risiko | Arti |
|---|---|
| `low` | Semua pemeriksaan yang diminta tersedia dan tidak ada flag. |
| `medium` | Ada flag bahan, `label_only`, `not_found`, atau `needs_review`. |
| `high` | Produk terindikasi kedaluwarsa. |
| `unknown` | Sebagian pemeriksaan yang diminta tidak bisa diverifikasi. |
| `insufficient_data` | Produk tidak teridentifikasi atau data kritis tidak tersedia. |
| `mixed` | Hanya untuk perbandingan: sisi-sisi punya kelas risiko berbeda. |

`unknown` dan `insufficient_data` **bukan** `low`. Verdict tidak boleh
menyimpulkan "aman" dari data yang tidak lengkap.

## 7. Prosedur anotasi

1. Dua anotator independen memberi label pada query yang sama.
2. Perbedaan didiskusikan; jika tetap berbeda, buang baris atau tandai
   `needs_adjudication`.
3. Simpan `annotator_a`, `annotator_b` (opsional) dan `source` di CSV.
4. Jangan melihat prediksi model sebelum memberi label.
5. Setiap perubahan definisi label menaikkan versi dokumen dan memicu
   evaluasi ulang penuh.

## 8. Batasan versi ini

- Golden set v2 disusun oleh satu analis secara independen dari template latih.
  Ini lebih baik daripada paraphrase template, tetapi **belum** memenuhi syarat
  dua anotator independen.
- Angka pada `docs/GAP_CLOSURE_REPORT.md` harus dibaca dengan batasan ini.
- Penggantian dengan 2 anotator adalah pekerjaan validasi berikutnya, bukan
  sesuatu yang bisa diklaim sudah selesai.
