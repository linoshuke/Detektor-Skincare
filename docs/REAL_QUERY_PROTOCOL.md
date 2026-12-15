# Protokol Query Nyata (Blind Set)

Tujuan: mengukur generalisasi di luar data sintetis. Set ini ditulis dari
interaksi nyata, bukan dari template `data/intent_dataset.csv`, lalu dibekukan
sebelum ada tuning.

Dokumen terkait: `docs/LABEL_SPEC.md` (arti label), `docs/DATASETS.md`
(inventaris data), `eval/frozen/real_queries_manifest.json` (checksum).

## 1. Pengumpulan

- Target 50–100 query. Sumber: percakapan nyata, chat, atau catatan pribadi.
- Jangan membuat query baru khusus agar model lulus. Parafrase buatan sendiri
  boleh, tetapi tandai di `notes` sebagai `paraphrase` dan jangan mengklaimnya
  sebagai query pengguna nyata.
- Satu baris = satu query apa adanya. Jangan perbaiki ejaan, jangan tambahkan
  konteks yang tidak ada di percakapan asli.

## 2. Anonimisasi (wajib sebelum anotasi)

Jalankan:

```bash
uv run python scripts/scrub_real_queries.py \
  --input raw_queries.csv --output data/real_queries.csv
```

Yang dihapus: email, nomor HP, NIK 16 digit, URL, @handle, nama yang
diperkenalkan eksplisit, nomor pesanan. Yang **dipertahankan**: barcode dan
nomor BPOM, karena itu identitas produk yang ditanyakan.

Validator menjalankan ulang scrubber; jika masih ada yang bisa diredaksi,
baris itu ditolak. Ini sengaja ketat supaya data mentah tidak bocor ke repo.

## 3. Skema

Header harus persis:

```csv
query,expected_intents,expected_brand,expected_product,expected_behavior,notes,labeler,split
```

| Kolom | Isi |
|---|---|
| `query` | Teks setelah scrub, apa adanya (lowercase tidak wajib). |
| `expected_intents` | Label dipisah `|`, urutan bebas. Kosakata tertutup: `check_product`, `check_ingredients`, `check_halal`, `check_expiry`, `check_bpom`, `compare`, `clarify`. |
| `expected_brand` | Nama brand kanonik, atau kosong jika query tidak menyebut brand. |
| `expected_product` | Nama produk/varian yang dimaksud, atau kosong. |
| `expected_behavior` | `resolve`, `ambiguous`, `insufficient_data`, `compare`, `clarify`. |
| `notes` | Alasan label, kasus sulit, atau `paraphrase`. |
| `labeler` | Inisial anotator (satu-analis). |
| `split` | `dev` atau `test`. |

Aturan label mengikuti `docs/LABEL_SPEC.md`:

- `compare` berdiri sendiri; `clarify` berdiri sendiri.
- `check_product` ditambahkan hanya jika ada domain check + produk spesifik.
- Query konsep ("apa itu PAO") bukan `check_expiry` produk.
- Label menggambarkan niat pengguna, bukan kemampuan sistem saat ini.

## 4. Split dan pembekuan

- Bagi 50/50 menjadi `dev` dan `test`. Dev boleh dipakai untuk analisis error;
  **test tidak boleh dipakai untuk tuning threshold/rule**.
- Setelah selesai: bekukan.

```bash
uv run python scripts/validate_real_queries.py \
  --input data/real_queries.csv --freeze --strict
```

Manifest mencatat SHA-256, distribusi label, split, labeler, dan waktu. Setelah
dibekukan, mengubah satu karakter akan membuat `eval_real_queries.py` menolak
menilai file itu.

## 5. Penilaian

```bash
uv run python scripts/eval_real_queries.py --input data/real_queries.csv --split test
```

Yang dilaporkan: exact-set match, micro P/R/F1 + Wilson 95% CI, akurasi brand
pada baris yang menyebut brand, dan false-brand rate pada baris yang tidak
menyebut brand. `expected_behavior` **tidak** dinilai di sini karena butuh agent
penuh; gunakan `scripts/eval_agent.py` dengan cassette.

## 6. Batas yang harus disebut di laporan

- Satu anotator, bukan studi dua-anotator. Tidak ada inter-annotator agreement.
- 50–100 baris: CI lebar. Laporkan interval, bukan hanya titik.
- Query nyata pengguna Indonesia tetap condong ke brand/kategori populer.
- Hasil test set tidak boleh dipakai untuk memilih model; itu tugas dev set.
