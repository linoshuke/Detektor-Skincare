# 03 — Design Specification: AReal: Skincare Detector

Versi 1.5 (30 Des 2026) · Figma node `24:8` (`UI/UX Detector`)

> **AI agent:** baca `01` → `02` → file ini → `04` → `05` (jika ada).

**Urutan otoritas:** dokumen ini menstabilkan desain Figma. Jika berbeda (font, warna teks, radius, layout desktop/iPad), **ikuti dokumen ini**.
**Label:** ✔ terbaca dari Figma · ◆ keputusan stabilisasi/usulan · `*[...]*` belum terbaca, jangan dikarang.

**Token mesin:** `../../fe-dev/src/style/design-tokens.json` (dari `docs/fe-dev/`; dari root `docs/` → `../fe-dev/src/style/design-tokens.json`) berisi nilai yang sama. Referensi visual ada di `../../fe-dev/src/style/reference/*.png`. Jika berbeda, dokumen ini yang berlaku; perbaiki JSON dan catat di `05_BACKLOGS.md`.

## 1. Nuansa visual
Bersih, tenang, klinis-ramah: latar terang, teal utama, aksen mint dan coral, gradasi mint ke peach, kartu bergaris tipis, hampir tanpa shadow.

## 2. Warna

### 2.1 Token dasar
| Token | Hex | Kegunaan | Label |
|---|---|---|---|
| `primary` | `#0F7D74` | Tombol utama, link, fokus, tombol kirim | ✔ |
| `primary-strong` | `#0A5F58` | Hover, teks di atas tint | ✔ |
| `accent` | `#5CE1CE` | Dekoratif, avatar | ✔ |
| `coral` | `#FF8A7A` | Dekoratif, progress, dot | ✔ |
| `ink` | `#12302D` | Teks utama | ✔ |
| `ink-deep` | `#0F3D3E` | Heading dan ikon sisi user | ✔ |
| `muted` | `#5E7A76` | Teks sekunder di putih | ✔ |
| `muted-strong` | `#54706C` | Teks sekunder di latar berwarna | ◆ |
| `subtle` | `#93A7A4` | Dekoratif saja, bukan teks | ✔ |
| `line` | `#DCE6E4` | Border input | ✔ |
| `line-soft` | `#E2EAE8` | Border kartu | ✔ |
| `bg` | `#F8FAF9` | Latar user | ✔ |
| `bg-admin` | `#F4F8F7` | Latar admin | ✔ |
| `surface` | `#FFFFFF` | Kartu, modal | ✔ |
| `tint` | `#EBF7F5` | Item aktif, lingkaran ikon | ✔ |
| `tint-strong` | `#BFEDE7` | Batang grafik non-aktif | ✔ |

Warna Figma yang nyaris kembar (mis. `#5A7575`) dilebur ke token di atas. `primary-bright` `#14B6A5` tidak dipakai untuk tombol karena kontras ikon putih hanya 2.5 ◆.

### 2.2 Status (teks sudah diperbaiki agar lulus AA)
| Varian | Latar | Teks | Label / pemetaan backend |
|---|---|---|---|
| success | `#DDF5F1` | `#0A5F58` | `verified` (Halal / BPOM), `ok` (Expiry), Selesai |
| danger | `#FFE6E1` | `#A93F30` | `expired`, `cert_expired` (dengan penjelasan), flag berisiko tinggi (derived UI), Terbuka *(gap v1)* |
| warning | `#FFF1D6` | `#805800` | `label_only`, `not_found`, `unknown`, `needs_review`, `per_side`, flag perlu perhatian (derived UI), Diproses *(gap v1)* |
| neutral | `#EDF1F0` | `#54706C` | Nonaktif, tanpa data; **`families=[]` = abstain, jangan label "No known flags" hijau** |

Status selalu memakai teks, tidak hanya warna.

### 2.3 Gradasi
| Token | Stop | Pemakaian |
|---|---|---|
| `grad-soft` | `#E4F8F3` → `#FFEFEA` | Kartu Scan, opener |
| `grad-admin` | `#0F7D74` → `#0A4F4A` | Panel brand login admin |
| `grad-brand` | `#0F766E` → `#14B8A6` | `*[fungsi: inspeksi node-id=24-8]*` |

## 3. Tipografi: hanya Merriweather Sans dan Inter

**Satu aturan untuk user dan admin ◆**
- **Merriweather Sans:** heading, judul kartu/modal, dan teks bacaan panjang (jawaban chat, consent, insight).
- **Inter:** UI: tombol, input, label, tabel, navigasi, badge, meta, angka.

Montserrat di Figma diganti Merriweather Sans. Jangan impor Montserrat, SF Pro, Google Sans Flex, atau JetBrains Mono.

| Token | Font / berat | Mobile (size/lh) | ≥744px (size/lh) |
|---|---|---|---|
| `display` | Merriweather 700 | 28/36 | 36/44 |
| `h1` | Merriweather 700 | 24/32 | 28/36 |
| `h2` | Merriweather 700 | 20/28 | 22/30 |
| `h3` | Merriweather 700 | 18/26 | 18/26 |
| `title` | Merriweather 700 | 14/20 | 14/20 |
| `reading` | Merriweather 400 | 15/24 | 16/26 |
| `body` | Inter 400 | 14/20 | 14/20 |
| `button` | Inter 600 | 14/20 | 14/20 |
| `label` | Inter 600 | 13/18 | 13/18 |
| `caption` | Inter 400 | 12/16 | 12/16 |
| `badge` | Inter 700 | 11/14 | 11/14 |
| `stat` | Inter 700 | 28/36 | 32/40 |

- Ukuran minimum teks 11px. Input di mobile memakai 16px agar iOS tidak auto-zoom.
- Gunakan satuan `rem`. Angka tabel dan KPI memakai `tabular-nums`.

## 4. Spasi, radius, border, shadow
- **Spasi ◆:** 4, 8, 12, 16, 24, 32, 48. Tidak ada nilai lain.
- **Radius:** `sm` 6, `md` 12, `lg` 16 (kartu, modal, sheet), `pill` 9999. Nilai 19 dihapus ◆.
- **Bentuk kontrol:** `--radius-control` = `pill` di area user, `md` di area admin (diatur oleh layout, bukan logika role di komponen).
- **Tinggi kontrol:** 44 default, 48 untuk CTA utama dan login. Target sentuh minimal 44×44.
- **Border:** 1px; outline button 1.5px.
- **Ikon:** outline 24px, stroke 1.8.
- **Shadow:** `shadow-primary` `0 8px 24px rgb(15 125 116 / .30)`; `glow-accent` `0 0 12px rgb(92 224 207 / .70)`; elemen pemakainya `*[inspeksi node-id=24-8]*`. Kartu tanpa shadow.
- **Overlay modal:** `rgb(18 48 45 / .45)` ◆.

## 5. Responsive design

### 5.1 Breakpoint ◆
| Nama | Lebar | Padding halaman |
|---|---|---|
| mobile | < 744 | 16 |
| `tablet` | 744–1279 | 24 |
| `desktop` | ≥ 1280 | 32 |

Frame uji: 390, 834, 1440. Mobile-first, layout fluid (flex/grid, `minmax`), bukan posisi absolut. Tinggi layar memakai `dvh`. Hormati `safe-area-inset`.

### 5.2 User
| Area | Mobile | Tablet | Desktop |
|---|---|---|---|
| Header | 56 | 64 | 64 |
| Navigasi | Drawer 280 | Rail 92, meluas jadi overlay 280 | Sidebar tetap 280, bisa diciutkan ke 92 |
| Konten | Penuh | Maks 720, tengah | Maks 880, tengah |
| Saran chat | 1 kolom | 2 kolom | 2 kolom |
| Composer | Menempel bawah | Selebar konten | Selebar konten |
| Lampiran | Bottom sheet | Bottom sheet, maks 640 | Popover 360 di tombol + |
| Hasil analisis | 1 kolom | 1 kolom, kartu insight 2 kolom | Chat + panel insight 360 |
| Library/Favorit | 1 kolom | 2 kolom | 3 kolom |
| Settings, lapor error | Layar penuh | Dialog 520 | Dialog 520 |

```
User desktop (≥1280)
+-----------+---------------------------------------------+
| Sidebar   | Header 64: logo                   Akun      |
| 280       +------------------------------+--------------+
| New chat  |   Chat / hero (maks 880)     | Insight 360  |
| Library   |   [saran]  [saran]           | (hanya saat  |
| Favorite  |   [ Scan a product   Open ]  |  ada hasil)  |
| Recent    |   ( + input            > )   |              |
| Settings  |   disclaimer                 |              |
+-----------+------------------------------+--------------+
```
Tanpa hasil analisis, panel insight disembunyikan dan konten tetap di tengah.

**Scan (✔ dari data layer dan tangkapan layar frame 1440×1008):** layar penuh **tanpa sidebar**, di semua ukuran. Auto layout vertikal, padding 16, gap 16.

| Urutan | Elemen | Ukuran / posisi |
|---|---|---|
| 1 | Header: back, "Scan product", close | tinggi 44; tombol 44×44, ikon 20; judul di tengah |
| 2 | Banner "MVP checks: Ingredients · BPOM · Halal · Expiry" | tinggi 33, latar `tint`, dot 8 |
| 3 | Toggle Photo / Barcode | 215×46, tengah, pil; segmen tinggi 36, aktif `primary` |
| 4 | Viewfinder | lebar penuh, tinggi fleksibel (657 pada 1440×1008); latar `grad-soft` |
| 4a | Sudut pemindai + garis | 240×240 di tengah; garis 200×3 `accent`; label "Camera preview" |
| 5 | Teks bantuan | tengah, tinggi 21 |
| 6 | Kontrol kamera | tinggi 95; shutter 84×84 di tengah; tombol galeri 44×44 di kiri (x 24) |

| Frame | Ukuran | Viewfinder |
|---|---|---|
| Mobile | 390×844 | 358×493 |
| iPad | 834×844 | 802×493 |
| Desktop | 1440×1008 | 1408×657 |

- Container `min-height: 100dvh`; hanya viewfinder yang `flex: 1` (min 280) agar shutter tetap terlihat di layar pendek.
- Area sentuh segmen toggle diperluas menjadi 44.
- Back dan close harus punya `aria-label`.

#### Kontrol kamera (Mobile, iPad)
- Susunan scan di atas dipakai. Kontrol bawah: **galeri** (kiri, x 24), **shutter** 84 (tengah), **Switch camera** (kanan, 24 dari tepi, 44×44, ikon 20, `aria-label="Switch camera"`).
- Saat berganti kamera: overlay spinner, shutter dan tombol ganti dinonaktifkan.
- Preview `object-fit: cover`, radius `lg`; pemindai 240×240 tetap di tengah. Hasil potongan harus sesuai area yang terlihat.

| State di viewfinder | Teks UI | Aksi |
|---|---|---|
| Meminta izin | "Allow camera access to scan a label" | Allow camera |
| Ditolak | "Camera access is blocked. Enable it in your browser settings." | Try again, Upload image |
| Tidak ada / dipakai | "Camera is unavailable" | Try again, Upload image |
| Memuat | Skeleton/spinner | tidak ada |
| Pratinjau hasil | Foto diam | Retake, Use photo |

#### Desktop: upload menggantikan kamera
Header, banner, dan toggle tetap seperti frame 1440×1008. Perbedaan (◆, **menyimpang dari frame Figma** yang masih menampilkan preview kamera dan shutter):
- Viewfinder menjadi **dropzone**: border putus-putus 1.5px `primary`, latar `grad-soft`, ikon unggah, "Drop an image or paste a screenshot".
- Di dalam dropzone: tombol utama **Choose file** dan outline **Capture screen**, tinggi 44.
- Tidak ada shutter, tombol ganti kamera, atau sudut pemindai.
- Teks bantuan: "Upload a clear image of the ingredient list or barcode."
- Setelah ada gambar: pratinjau `object-fit: contain`, tombol **Change image** dan **Use image**.
- Pada lampiran desktop, "OCR Camera" dan "Photos" digabung menjadi "Upload image".

### 5.2.1 Consent dan sinkronisasi (teks baru adalah usulan ◆)
| Elemen | Tampilan |
|---|---|
| C1 (modal) | "I understand this is not medical advice." |
| C2 (modal) | "I accept the BPOM and BPJPH data sources and the data license (ODbL / OBF)." |
| C3 (opener) | Read-only secara nilai; tercentang hanya jika C1 dan C2 disetujui; tap membuka modal |
| Agree and continue | Nonaktif (opacity .5) sampai C1 dan C2 dicentang |
| Tombol Google / guest | Nonaktif sampai C3 tercentang, dengan teks bantuan "Accept both consents to continue"; memakai Firebase JS SDK + verifikasi email |
| Info sebelum login | "Your guest history will be added to this account." |
| Sinkronisasi | `POST /api/v1/auth/guest/claim`, spinner + "Syncing your history…" tanpa memblokir chat |
| Hasil | Toast "History synced" bila `guest_account_deleted:true`; bila `false`/`429`/`5xx` tampilkan Retry; `401 claimed` → `signOutGuest` |
| Penyimpanan consent | Lokal perangkat beserta versi teks (belum ada sync server, CR-024) |

Checkbox 20×20 dengan area sentuh baris minimal 44. Modal: lebar `min(520px, 100% - 32px)`, isi scroll, tombol tetap terlihat.

### 5.3 Admin
| Area | Tablet 744–1023 | Tablet 1024–1279 | Desktop ≥1280 |
|---|---|---|---|
| Navigasi | Rail 92 + overlay 260 | Rail 92 + overlay 260 | Sidebar 260 |
| Header | Judul; search di baris kedua | Judul + search | Judul + search |
| KPI | `auto-fit, minmax(200px,1fr)` | 3 kolom | 3 kolom |
| Grafik + status | Bertumpuk | 2fr / 1fr | 2fr / 1fr |
| Laporan terbaru + riwayat impor | Bertumpuk | 2fr / 1fr | 2fr / 1fr |
| Tabel produk | Nama+brand, BPOM, Status, Aksi | + Komposisi terpotong | Semua kolom, brand terpisah |
| Laporan sistem | List; detail di sheet kanan | List 360 + detail | List 520 + detail |
| Login | 1 kolom, banner brand di atas | 2 kolom 44/56 | 2 kolom (640 + sisa) |
| Modal | `min(520px, 100% - 48px)` | sama | sama |

```
Admin iPad portrait (834)
+------+------------------------------------------+
| Rail | Dashboard                     [notif] AU |
|  92  | [ cari data...                         ] |
|  []  | [KPI]        [KPI]        [KPI]          |
|  []  | [ Produk per minggu                    ] |
|  []  | [ Status laporan                       ] |
|      | [ Laporan terbaru                      ] |
|  AU  | [ Riwayat impor CSV                    ] |
+------+------------------------------------------+
```
- Modal: tinggi maks `90dvh`, isi scroll, header dan footer tetap.
- Kolom tabel yang disembunyikan tetap dapat dilihat di modal edit.
- Badge KPI boleh turun baris jika sempit.
- Tidak boleh ada scroll horizontal pada halaman; hanya di dalam wadah tabel jika terpaksa.
- Ponsel tetap diblokir untuk admin (`01` bagian 5).

## 6. Token implementasi
```css
/* fe-dev/src/shared/styles/tokens.css — dari fe-dev/src/style/design-tokens.json */
:root {
  --primary:#0F7D74; --primary-strong:#0A5F58;
  --brand-accent:#5CE1CE; --coral:#FF8A7A;
  --ink:#12302D; --ink-deep:#0F3D3E;
  --text-muted:#5E7A76; --text-muted-strong:#54706C; --subtle:#93A7A4;
  --line:#DCE6E4; --line-soft:#E2EAE8;
  --bg:#F8FAF9; --bg-admin:#F4F8F7; --surface:#FFFFFF;
  --tint:#EBF7F5; --tint-strong:#BFEDE7;
  --radius-sm:6px; --radius-md:12px; --radius-lg:16px; --radius-pill:9999px;
  --radius-control:var(--radius-pill);
  --font-heading:"Merriweather Sans",system-ui,sans-serif;
  --font-ui:"Inter",system-ui,sans-serif;
}
[data-area="admin"] { --radius-control:var(--radius-md); }
```
- Tailwind: `screens: { tablet: '744px', desktop: '1280px' }`, `fontFamily: { heading, ui }`.
- Dialog/popover yang di-*teleport* ke `body` harus tetap mendapat `data-area` (pasang pada `body` dari layout).
- shadcn-vue: `--background`←`--bg`, `--foreground`←`--ink`, `--card`←`--surface`, `--primary`←`--primary`, `--border`←`--line`, `--ring`←`--primary`, `--destructive`←`#A93F30`, `--accent`←`--tint`, `--muted`←`--bg`, `--muted-foreground`←`--text-muted`. Sesuaikan format warna dengan versi Tailwind.

## 7. Komponen shadcn-vue
Button, Input, Textarea, Checkbox, Select, Dialog, Sheet, Popover, DropdownMenu, Badge, Card, Table, Pagination, Tabs, Progress, Skeleton, Sonner (`vue-sonner`). Pasang saat dibutuhkan.

## 8. Matriks komponen
| Shared (`shared/`) | Khusus User (`user/`) | Khusus Admin (`admin/`) |
|---|---|---|
| Button, IconButton | ChatComposer, SendButton | AdminSidebar, AdminHeader |
| Input, Textarea, Checkbox | SuggestionCard, ScanPromoCard | KpiCard, WeeklyChart |
| Dialog, Sheet | ChatSidebar, InsightPanel | ProductTable, ProductForm |
| BrandLogo | AttachmentSheet, ScannerView, CameraView, ImageUploadView | CsvImportWizard, Dropzone |
| StatusBadge, FlagChip | AnalysisResult, IngredientCard, ProductRequestNote | ReportList, ReportDetail |
| EmptyState, ErrorState, Skeleton, Toast | FavoriteCard, LibraryItem | StatusSwitcher, FilterTabs, FlagPicker, RequestList |
| Avatar | ConsentDialog, ReportErrorForm | AdminLoginForm |
| Store auth, router guard (non-visual) | GoogleButton, AccountMenu | MobileBlockedScreen |

Komponen shared dipakai kedua sisi dan tidak berisi pengecekan role.

### 8.1 Daftar komponen percakapan
| Komponen Vue | Frame/symbol Figma | Isi |
|---|---|---|
| `UserMessage` `variant="product-fav"` | `user-send-products-fav` | Kartu produk + bintang + teks |
| `UserMessage` `variant="product"` | `user-send-products` | Kartu produk + teks |
| `UserMessage` `variant="scan"` | `user-send-products-manual-ocr` | "Scanned label" tanpa nama produk + teks |
| `UserMessage` `variant="text"` | `user-non-pict-bbc` | Teks saja |
| `AiAnswer` | `ai-agentic-short-answer` | Ringkasan, daftar bahan, pertanyaan lanjutan, FlagChip |
| `AiRegistrationCheck` | `ai-agentic-for bpjh-bpom` | Nama produk, nomor BPOM dan BPJPH, badge status |
| `MessageActions` | ikon di bawah gelembung | User: copy, edit. AI: copy, regenerate |
| `ChatComposer` | `user-typing-short` | Satu baris |
| `ChatComposer` (multiline) | `user-typing-long products` | Tumbuh sampai 5 baris, lalu scroll |
| `ChatComposer` + `AttachmentChip` | `user-typing-products` | Lampiran produk dengan tombol hapus |
| `IngredientsToWatch` | "Ingredients to watch · 3 flagged" | Judul + jumlah flag merah/kuning |
| `IngredientCard` | "Fragrance (Parfum)" | Nama, fungsi, FlagChip |
| `ShowAllIngredients` | "Show all 18 ingredients" | Buka/tutup, `aria-expanded` |
| `GoodToKnow` | "Good to know" | Latar `tint`, garis kiri `primary` |
| `ProductRequestNote` | "Your note" (diubah fungsi) | Permintaan produk |
| `AskNext` | "Ask next" | Chip saran, wrap ke baris baru |

- **Pemetaan ke API aktif (Opsi A):** `UserMessage` ← `turn.query` + `turn.source` + `report.product`; `AiAnswer` ← `turn.reply`, `report.reply_source`, `verdict.reasons`; `AiRegistrationCheck` ← `report.halal.certificate_no` / `report.bpom.notification_no` (bisa `null`); `IngredientsToWatch` / `IngredientCard` ← `report.ingredients[]` + `verdict.ingredient_flags`; `GoodToKnow` ← `verdict.reasons` / `verdict.note`; `AskNext` ← `turn.follow_ups` (maks 3); `ProductRequestNote` = **gap v1 (CR-024)**. Satu pesan user = satu `Check`/turn; `report` penuh hanya di `POST /chats`, `POST /chats/{id}/messages`, `GET /checks/{id}`, dan `POST /checks/ocr-scans/{id}/checks`.
- Gelembung user rata kanan, latar `tint`. Jawaban AI rata kiri, latar `surface`.
- Lebar maks pesan: 90% di mobile, 640 di tablet/desktop.
- Nomor BPOM dan BPJPH memakai Inter `tabular-nums`, bukan font monospace.
- Ikon aksi 16–20px dengan area sentuh 44 dan `aria-label`.

### 8.2 Flag dan badge (shared, user dan admin)
| Komponen | Pemakaian |
|---|---|
| `FlagChip` | Efek bahan; dot 8 + label string dari `report.ingredients[].flags` / `.families`; tinggi 26; pil. `level` **bukan** field backend — severity turunan UI (CR-022) |
| `StatusBadge` `type="halal\|bpom"` | Status produk dari `verdict.halal` / `verdict.bpom` (`verified\|label_only\|not_found\|unknown\|needs_review\|cert_expired`, BPOM `verified\|not_found\|unknown\|needs_review`, atau `per_side`) |

Warna memakai pasangan di 2.2 (bukan warna chip Figma, agar kontras lulus). Chip selalu berlabel teks. Backend **tidak** mengirim `level`, `reason`, atau `source` per flag; `families=[]` + `family_source="unknown"` adalah abstain, **jangan** dirender hijau "No known flags". Daftar string flag aktual ada di `01` 6.4.

### 8.3 Form permintaan produk dan admin
- **Gap v1 (CR-024):** ketiga item di bawah tidak memiliki endpoint backend; pada Opsi A **tidak diimplementasikan** dengan mock, dicatat untuk v1.1.
- **Note (user):** judul "Can't verify this product?", field nama (terisi dari hasil pindai), brand, nomor BPOM, catatan, foto; tombol "Request this product".
- **Admin:** menu sidebar "Permintaan Produk" + badge jumlah `Baru`. Tabel: nama, brand, jumlah peminta, tanggal, status. Detail memakai pola responsif Laporan Sistem (`03` 5.3); tombol "Tambah ke database" dan "Tolak".
- **Admin, flag:** `FlagPicker` di form produk, per bahan, dengan field alasan dan sumber.

## 9. State interaksi ◆
| State | Aturan |
|---|---|
| Hover | Tombol utama `primary-strong`; item `tint` |
| Focus | Ring 2px `primary`, offset 2px |
| Disabled | Opacity .5, tidak bisa diklik |
| Loading | Spinner dalam tombol atau skeleton |
| Error input | Border `#A93F30` + pesan teks |

Transisi 150–200ms; hormati `prefers-reduced-motion`.