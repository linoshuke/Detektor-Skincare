# 05 — Backlog, Change Requests & Log Perubahan: AReal: Skincare Detector

> **Source of truth** untuk seluruh perubahan dokumen `01`–`04`, hasil audit
> kesesuaian terhadap backend, dan catatan pengerjaan setiap task.
> `04_TASK_BUGS_FIX.md` bagian 8 hanya ringkasan/pointer ke file ini.
>
> **Aturan timestamp (wajib):** selalu gunakan format
> `YYYY-MM-DD | Hari (en-US) | HH:MM WIB`, diambil dari jam sistem
> (`date '+%Y-%m-%d %A %H:%M %Z'`). Dilarang mengarang atau memperkirakan waktu.
> Entri bersifat **append-only**: koreksi ditambah sebagai baris baru bertanda
> `CORRECTION`, tidak pernah menimpa baris lama; urutan kronologis.

---

## 1. Ringkasan Audit Kesesuaian Dokumen ↔ Backend

| Waktu | Pemeriksa | Hasil | Batasan | Bukti |
|---|---|---|---|---|
| 2026-12-30 \| Wednesday \| 15:30 WIB | Big Pickle Open Code | **TIDAK SESUAI** | Backend **tidak diubah**; audit membaca saja | `backend/API.md`, `backend/app/main.py`, `backend/app/auth.py`, `backend/app/db/models.py`, `backend/app/routers/*.py`, `backend/app/services/*.py`, `backend/agent/schemas.py`, `backend/agent/verdict.py`, `backend/agent/tools/ingredients.py`, `backend/data/*.json`, `backend/app/config.py`, `docs/FIREBASE_AUTH.md`, `apps/web/` |

**Akar masalah:** dokumen v1.5 (30 Des 2026) ditulis dengan asumsi
"backend ditunda, tahap ini UI saja dengan mock" (`01:33`, `01:204`, `04:18`,
CR-009), sementara backend di repo sudah aktif penuh (~22 endpoint: auth
Firebase, guest claim, checks, OCR + Tesseract, chats, admin LLM/users) dan
sudah dikonsumsi oleh `apps/web`.

**Yang sudah sesuai:**
- Konsep auth tunggal + role dari server (`GET /api/v1/me` → `is_admin`, `is_guest`, `claims`).
- Pemisahan sisi user vs admin dan guard screen-size admin (murni frontend, tidak bertentangan dengan backend).
- Format gambar JPG/PNG/WEBP; backend hanya menerima file gambar sehingga kebijakan kamera vs upload di perangkat tetap valid.
- Session chat dibuat bersama turn pertama (`POST /api/v1/chats`), tidak ada session kosong.

**Keputusan Product Owner — 2026-12-30 \| Wednesday \| 15:42 WIB: Opsi A**
- `docs/fe-dev` menjadi spesifikasi UI yang **mengonsumsi API backend yang sudah ada**
  (`../backend/API.md`), **backend tidak diubah**, dan **tidak memakai mock**.
- Fitur tanpa endpoint dicatat sebagai gap v1 (`CR-024`), tidak diimplementasikan
  dengan mock.
- Alur pengerjaan task wajib mengacu ke `../fe-dev/src/style` (tokens + reference)
  — `CR-026`.

---

## 2. Daftar Change Request (Audit 2026-12-30)

Status: `Open` · `Approved` · `In Progress` · `Done` · `Rejected` · `Blocked`

| ID | Waktu | Dokumen | Ringkasan perubahan | Alasan / Bukti backend | Dampak Fase | Status |
|---|---|---|---|---|---|---|
| CR-015 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `04` | Hapus asumsi "backend ditunda / UI mock saja"; nyatakan integrasi ke API aktif atau tandai gap | `backend/app/main.py:67-71`, `backend/API.md:30-59` (~22 endpoint aktif); `01:33`, `01:204`, `04:18`, CR-009 usang | 1–6 | Done (dokumen, 15:42) |
| CR-016 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `04` | Login Google/admin/guest → Firebase JS SDK; tambah registrasi + verifikasi email; hapus "akun undangan" | `API.md:64-67` (API tanpa endpoint login), `auth.py:174-175` (`403` belum terverifikasi), `docs/FIREBASE_AUTH.md:17-38,110-115`, `apps/web/src/lib/firebase.ts` | 2, 5 | Done (dokumen, 15:42) |
| CR-017 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `04` | Idle timeout admin 30 menit dinyatakan frontend-only / gap server; logout antar-tab gap | Tidak ada session registry/revoke; token Firebase ~1 jam, `FIREBASE_CHECK_REVOKED=false` default (`FIREBASE_AUTH.md:82-83`) | 2 | Done (dokumen, 15:42) |
| CR-018 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `04` | Sinkronisasi guest → akun memakai `POST /api/v1/auth/guest/claim`, bukan simulasi IndexedDB | `API.md:70-108`: transaksi `checks`/`chat_sessions`/`ocr_scans`, tombstone `claimed_guest_uids`, `guest_account_deleted`, `401 "Guest session has already been claimed"` | 4 | Done (dokumen, 15:42) |
| CR-019 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `03`, `04` | Alur OCR tambah langkah koreksi field + HITL `select-candidate` + `needs_clarification` + `pending_hitl` | `API.md:39,47,199`, `routers/checks.py:53-65,143-168,196-214`, `services/checks.py:54-60` | 4 | Done (dokumen, 15:42) |
| CR-020 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `03`, `04` | Isi placeholder `*[tim backend]*`: 8 MB / 20 MP / 20 detik / 2048 px / JPEG q85 / stored ≤1,5 MB / kuota 10 upload per hari WIB; gambar tidak disajikan ulang; retensi 30 hari | `API.md:199-203`, `config.py:55-63`, `services/ocr_storage.py:64-74` | 3, 4 | Done (dokumen, 15:42) |
| CR-021 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `03`, `04` | Enum status Halal/BPOM diganti: Halal `verified\|label_only\|not_found\|unknown\|needs_review\|cert_expired`, BPOM `verified\|not_found\|unknown\|needs_review`, tambah `per_side` | `agent/schemas.py:56-87`, `routers/checks.py:89-91`, `API.md:180`, `agent/verdict.py:218-219`; tidak ada `haram`, `revoked`, `registered`, `unverified` | 3, 4, 5 | Done (dokumen, 15:42) |
| CR-022 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `03`, `04` | Katalog flag diganti ke string aktual; hapus konsep level `red\|yellow\|green`, alasan/sumber per flag, dan `no-flags` hijau | `agent/tools/ingredients.py:364-381`, `agent/tools/ingredient_overlays.py:76-78`, `backend/data/ingredient_flags_cureskin.json`, `backend/data/ingredient_families.json`, `agent/schemas.py:90-99` | 3, 4, 5 | Done (dokumen, 15:42) |
| CR-023 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `03`, `04` | Model chat: 1 pesan = 1 `Check`/turn; `report` penuh hanya di POST/GET detail check; petakan komponen `03:8.1`; tambah error envelope & `X-Request-ID`/`Retry-After` | `API.md:119-158,182-192`, `services/checks.py:452-491`, `services/chats.py:35-69,118-129`, `app/errors.py` | 3, 4 | Done (dokumen, 15:42) |
| CR-024 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `02`, `03`, `04` | Tandai gap tanpa backend: favorit, foto di Library, Settings akun, consent server, laporan error, dashboard/CRUD produk, CSV impor, permintaan produk, FlagPicker admin, admin `llm/*` & `users` | `backend/app/db/models.py` (8 tabel: `chat_sessions`, `checks`, `check_events`, `ocr_scans`, `external_cache`, `llm_calls`, `claimed_guest_uids`, `rate_limit_buckets`), `routers/admin.py` (5 endpoint diagnostik) | 2, 4, 5 | Done (dokumen, 15:42) |
| CR-025 | 2026-12-30 \| Wednesday \| 15:30 WIB | `01`, `04` | Tutup Q-06 (lupa kata sandi → Firebase reset password) dan perbaiki nama file pada reading order `04:9-13`, `01:10` | `apps/web/src/pages/ForgotPasswordPage.tsx`, `FIREBASE_AUTH.md:17-25`; file aktual berakhiran `_*.md` bukan `-*.md` | 1, 5 | Done (dokumen, 15:42) |
| CR-026 | 2026-12-30 \| Wednesday \| 15:42 WIB | `01`, `03`, `04` | Tambah flow wajib pengerjaan task mengacu `../fe-dev/src/style`: `design-tokens.json` + `reference/*.png` (baca di START, pakai token saat implementasi, cek visual pada frame uji, catat acuan di DONE) | `fe-dev/src/style/design-tokens.json`, `fe-dev/src/style/reference/{mobile-user-opener,mobile-user,ipad-user,mobile-ipad-ocr,desktop-user-ocr,admin-dashboard,admin-crud}.png`; dari `docs/fe-dev/` → `../../fe-dev/src/style/` | 1–6 | Done (dokumen, 15:42) |
| CR-027 | 2026-12-30 \| Wednesday \| 15:56 WIB | `04`, `05`, `fe-dev/.env.example`, `fe-dev/src/vite-env.d.ts`, `fe-dev/src/shared/lib/env.ts` | Kontrak env + mock sementara **berpenanda** (`MOCK · CR-024`, banner `DEMO`/`DEV AUTH`) hanya untuk gap CR-024; endpoint yang sudah ada wajib API nyata via env; mock diblokir di produksi; D-03 & gate Fase 1 | `fe-dev/.env.example`, `fe-dev/.env.local`, `backend/API.md`, `docs/FIREBASE_AUTH.md:120-137`, `backend/app/config.py:72-82,102`; verifikasi `npm run build` lulus | 1–6 | Done (dokumen & env) |
| CR-028 | 2026-12-30 \| Wednesday \| 16:03 WIB | `04`, `05`, `fe-dev/.env.local`, `fe-dev/src/shared/services/api.ts` | **Jalur A sementara** karena env Firebase belum tersedia: `VITE_AUTH_MODE=dev` + bearer `local-dev-token` + backend `ALLOW_DEV_AUTH=true` (`ENVIRONMENT=dev`); banner `DEV AUTH`; Fase 2 pasang provider Firebase via `setTokenProvider`, lalu beralih ke Jalur B (emulator) atau C (Firebase asli) | `backend/app/auth.py:140-144`, `backend/API.md:26`, `backend/app/config.py:81-82,130-133`; env Firebase asli belum diberikan; `firebase` CLI & Postgres belum terpasang | 1, 2 | Open (sementara; wajib diganti sebelum produksi) |

---

## 3. Pemetaan Field-by-Field (Detail Audit)

### 3.1 Auth, sesi, dan error

| Aspek di dokumen | Field/perilaku backend aktual | Status / alasan |
|---|---|---|
| `01:41-47` "Continue with Google", `U-02` | Firebase JS SDK Google sign-in → `Authorization: Bearer <Firebase ID token>`; `GET /api/v1/me` → `{uid, email, email_verified, is_admin, is_guest, claims}` | **Sebagian**: role dari server sesuai, tetapi client wajib memakai Firebase SDK (`FIREBASE_AUTH.md:5-20`) |
| `01:45`, `A-01` login admin email+sandi, "Ingat perangkat ini", "Lupa kata sandi?" | Tidak ada endpoint login/register/reset (`API.md:64-67`); email/password + `sendPasswordResetEmail` di Firebase; `AUTH_REQUIRE_VERIFIED_EMAIL=true` → `403` bila belum verifikasi | **Tidak sesuai**: doc tidak memuat registrasi & verifikasi email |
| `01:43` "Continue as guest" | `signInAnonymously` lazy (2 app Firebase terpisah), token guest diterima tanpa verifikasi email, `is_guest=true`, `is_admin=false`; `ALLOW_DEV_AUTH` hanya dev | **Tidak sesuai**: guest membutuhkan sesi Firebase, bukan pilihan UI |
| `01:48`, `02:191`, `04:121` idle admin 30 menit | Tidak ada idle timeout/revocation; token Firebase ~1 jam, `FIREBASE_CHECK_REVOKED=false` default | **Gap**: hanya bisa di frontend |
| `01:50` "backend cek role di setiap endpoint" | `require_admin` hanya di `/api/v1/admin/*`; `/checks/{id}`, `/checks/{id}/events`, `/checks/{id}/select-candidate` mengizinkan `is_admin` membaca check user lain (`routers/checks.py:179,191,208`) | **Tidak sesuai**: matriks "Admin ❌ chat/pindai" tidak ditegakkan server |
| `01:6.3`, `02:3.1.1` sinkron guest via IndexedDB (mock) | `POST /api/v1/auth/guest/claim` req `{guest_token}` → resp `{claimed:{checks,chat_sessions,ocr_scans}, guest_account_deleted: bool}`; tombstone `claimed_guest_uids`; token lama → `401 "Guest session has already been claimed"`; bukan anonymous → `403` | **Tidak sesuai**: transaksi server sudah ada |
| `02:192` logout di tab lain ikut keluar | Tidak ada session registry/endpoint logout; murni `signOut` pada client | **Gap** |
| (tidak ada di doc) | `DELETE /api/v1/me/data` → `{deleted:{checks,check_events,chat_sessions,ocr_scans,ocr_files}}`; `DELETE /api/v1/chats/{id}` → `{deleted:{chat_sessions,checks,check_events}}` | **Perlu ditambah** ("Reset semua data") |
| `02:212` "Error state dengan retry" | Semua error API: `{detail: string, error:{code, request_id, fields?}}`, header `X-Request-ID`, `Retry-After` pada 429; kode `BAD_REQUEST` … `SERVICE_UNAVAILABLE` (`API.md:119-158`) | **Perlu ditambah** ke kontrak UI |

### 3.2 Chat dan Check

| Field/konsep di dokumen | Field backend aktual | Status |
|---|---|---|
| "Riwayat chat", "pesan" (`01:U-09`, `03:8.1`) | `ChatSession {id, title, created_at, updated_at}`; **1 pesan user = 1 `Check` (turn)**, tanpa tabel `chat_messages` (`API.md:182-186`) | **Tidak sesuai** model |
| `POST /chats` (usulan) | `POST /api/v1/chats`, body `CheckCreateRequest {query: string(1..1000), user_data?: {expiry?, pao?, ingredients_text?}}` (`extra="forbid"`) → `201 {session, turn}` dengan `report` lengkap | **Perlu disesuaikan** |
| `GET /chats` | `GET /api/v1/chats?limit=20&offset=0` → `{items:[{id,title,created_at,updated_at,last_turn?}], limit, offset, next_offset}` | **Perlu disesuaikan** |
| `GET /chats/:id` | `GET /api/v1/chats/{id}` → `{id,title,created_at,updated_at,turns:[ringkasan tanpa report]}`; `report` penuh via `GET /checks/{turn.id}` | **Tidak sesuai** bila doc mengira detail memuat `report` |
| `POST /chats/:id/messages` | body sama → `201 {session, turn}` dengan `report` | **Sesuai secara umum** |
| (tidak ada) | `DELETE /api/v1/chats/{id}` | **Perlu ditambah** |
| Turn/Check serializer | `{id, session_id, context_check_id, status, source, query, intents, verdict, missing_data, hitl, error, reply, follow_ups, created_at, updated_at, completed_at, report?}` (`services/checks.py:452-474`, `services/chats.py:47-69`) | **Belum ada di doc** |
| Status | `running`, `completed`, `needs_clarification`, `pending_hitl`, `failed` (`services/checks.py:54-60,88,191,431`) | **Belum ada di doc** |
| Sumber | `source: "scanned" \| "searched"` (server-injected `ocr_scan_id`; klien tidak bisa mengirimnya) (`API.md:178`) | **Belum ada di doc** |
| Follow-up konteks | `context_check_id`, `report.inherited_context`, `entities.product_identity_source = "conversation_context"` (`API.md:188`) | **Belum ada di doc** |

### 3.3 Report dan Verdict

| Field di dokumen | Field backend aktual | Status |
|---|---|---|
| `AiRegistrationCheck` "nomor BPOM dan BPJPH" (`03:8.1`) | `report.halal.certificate_no`, `report.bpom.notification_no` (keduanya opsional), `issuer`, `valid_until`, `registrant` (`agent/schemas.py:56-87`) | **Tidak bisa diasumsikan selalu ada** |
| Status Halal `Halal / Unverified / Haram` (`01:174-177`) | `HalalResult.status`: `verified \| label_only \| not_found \| unknown \| needs_review \| cert_expired`; filter `GET /checks?halal_status=` hanya 6 nilai ini | **Tidak sesuai** (tidak ada `haram`/`unverified`) |
| Status BPOM `Registered / Unverified / Revoked / Not valid` (`01:178`) | `BpomResult.status`: `verified \| not_found \| unknown \| needs_review` | **Tidak sesuai** (tidak ada `registered`/`revoked`) |
| PAO / Expiry (`U-04`, `U-05`) | `ExpiryResult {status: ok\|expired\|unknown\|needs_review, expiration_date, period_after_opening, note, evidence}` | **Sesuai konsep**, nama field perlu disebut |
| `IngredientCard` nama/fungsi/flag | `IngredientAnalysis {name, functions[], confidence, flags: string[], source, families: string[], family_source}` | **Sebagian** |
| 12 ID flag + level merah/kuning/hijau + alasan & sumber (`01:158-183`, `03:8.2`, `A-08`) | String aktual: `fragrance/perfuming`, `alcohol_check`, `peg`, `paraben`, `sulfate`, `formaldehyde_releaser_check`, `comedogenic_N/5` (`ingredients.py:364-381`); `fungal-acne`, `pregnancy-caution`, `eu-allergens` (`ingredient_flags_cureskin.json`, `ingredient_families.json`); 14 ID `families` (`fragrance`, `essential-oils`, `eu-allergens`, `drying-alcohol`, `sulfates`, `silicones`, `parabens`, `mi-mci`, `formaldehyde-releasers`, `mineral-oil`, `lanolin`, `chemical-uv-filters`, `fungal-acne`, `pregnancy-caution`). **Tidak ada** `level`, `reason`, `source` per flag | **Tidak sesuai** |
| "No known flags" = hijau & urutan merah→kuning→hijau (`01:156,185`) | `families=[]` + `family_source="unknown"` = **abstain, bukan aman** (`agent/schemas.py:96-99`) | **Bertentangan** |
| `IngredientsToWatch` "3 flagged" merah/kuning | `verdict.ingredient_flags: string[]`, `report.ingredients[]` tanpa level warna | **Tidak ada agregat warna** |
| `GoodToKnow`, disclaimer | `verdict.reasons[]`, `verdict.note`, `report.evidence[]`, `report.data_quality` | **Perlu pemetaan ulang** |
| `verdict` (doc belum mendefinisikan) | `{scope, overall_risk, halal, bpom, expiry, ingredient_flags, reasons, confidence, claims, critical_unknown, requested, not_requested, note, comparison?}`; `overall_risk`: `low\|medium\|high\|unknown\|insufficient_data\|mixed` (`agent/verdict.py:34-150,153-241`) | **Perlu ditambah** |
| `StatusBadge type=halal\|bpom` (`03:8.2`) | `verdict.halal` / `verdict.bpom` (atau `per_side` untuk compare) | **Perlu 6/4 varian + `per_side`** |
| `AgentReport` (acuan serialisasi) | `query, intents, entities, candidates, product, halal, bpom, expiry, ingredients, verdict, missing_data, steps, clarifications, evidence, hitl, comparison, inherited_context, data_quality, reply, reply_source, follow_ups, created_at` | **Belum ada di doc** |

### 3.4 OCR

| Dokumen | Backend aktual | Status |
|---|---|---|
| `*[tim backend]*` ukuran maks (`01:123`, `02:214`) | 8 MB, 20 MP, 20 detik, JPG/PNG/WEBP; resize sisi terpanjang 2048 px, flatten alpha, JPEG q85, stored ≤1,5 MB (`API.md:199`, `config.py:55-63`) | **Placeholder terjawab** |
| `02:3.2` pratinjau → "Terbaca?" → Hasil | `POST /checks/ocr-scans` (multipart `image`) → `{id, check_id, media_type, sha256, ocr_text, extracted, corrections, image:{width,height,original_bytes,stored_bytes}, quota, created_at, updated_at}` → **`PATCH /checks/ocr-scans/{id}`** (`brand, product_name, ingredients_text, bpom_number, expiry, pao_months 1..36`) → `POST /checks/ocr-scans/{id}/checks` → `Check` dengan `source="scanned"` | **Alur hilang: koreksi OCR wajib** |
| (tidak ada) | `GET /checks/ocr-scans/quota` → `{limit:10, used, remaining, reset_at}`; upload ke-(limit+1) → `429 + Retry-After` menuju 00:00 WIB; file >30 hari dihapus (`storage_path` dikosongkan), scan tanpa `check_id` >7 hari dihapus; **API tidak menyajikan file gambar kembali** | **Perlu ditambah** |
| `GET /checks?limit=20&offset=0&halal_status=...` | `{items:[ringkasan tanpa report], limit, offset, next_offset}` | **Perlu disesuaikan** |
| `POST /checks/{id}/select-candidate` | req `{selected_barcode: string(1..64), pattern ^[A-Za-z0-9_-]+$}` → `Check` + `report` | **Perlu ditambah** |

### 3.5 Admin

| Fitur dokumen | Backend aktual | Status |
|---|---|---|
| (tidak ada di doc) | `GET /api/v1/admin/llm/status`, `POST /llm/ping`, `POST /llm/models`, `GET /llm/calls?limit=50`, `GET /users?limit=50&page_token=...` → `{items:[{uid,email,method,created_at_ms,last_sign_in_at_ms}], next_page_token}`; `require_admin` | **Tidak terdokumentasi** |
| `A-01` login admin, `A-02` dashboard KPI/grafik 8 minggu/riwayat impor, `A-03/04` tabel & CRUD produk, `A-05` CSV ≤5 MB upsert BPOM, `A-06` laporan sistem, `A-07` permintaan produk, `A-08` FlagPicker | Tidak ada tabel/endpoint (`backend/app/db/models.py` hanya 8 tabel; `routers/admin.py` hanya 5 endpoint diagnostik). Data produk berasal dari katalog eksternal (`external_cache`, `bpom_cosmetics.jsonl.gz`, OBF, API halal) | **Gap penuh** |

### 3.6 Pemetaan komponen `03` bagian 8.1 ke field backend

| Komponen UI | Sumber field backend | Catatan |
|---|---|---|
| `UserMessage` `variant=product\|product-fav\|scan\|text` | `turn.query`, `turn.source`, `report.product.{name,brand,barcode}`, `report.candidates[]` | `product-fav` tidak ada di backend |
| `AiAnswer` | `turn.reply`, `report.reply_source`, `report.verdict.reasons`, `report.ingredients[]` | |
| `AiRegistrationCheck` | `report.halal.{status,certificate_no,issuer,valid_until}`, `report.bpom.{status,notification_no,registrant}` | Nomor bisa `null` |
| `IngredientsToWatch` | `report.ingredients[]`, `verdict.ingredient_flags[]` | Tidak ada hitungan merah/kuning |
| `IngredientCard` | `IngredientAnalysis.{name,functions,flags,families,family_source,source}` | |
| `ShowAllIngredients` | `report.ingredients.length` | |
| `GoodToKnow` | `verdict.reasons[]`, `verdict.note`, `report.evidence[]` | |
| `AskNext` | `turn.follow_ups` (maks. 3) | |
| `ProductRequestNote` | — | Gap (`CR-024`) |
| `StatusBadge` | `verdict.halal`, `verdict.bpom` | 6 / 4 nilai + `per_side` |
| `FlagChip` | — | Tidak ada `level`; perlu derived severity baru (`CR-022`) |

---

## 4. Placeholder & Pertanyaan Terbuka yang Sudah Terjawab

| ID | Sumber | Jawaban dari backend | Tindakan |
|---|---|---|---|
| `*[tim backend]*` (`01:123`, `02:214`) | `config.py:55-63`, `API.md:199-203` | 8 MB, 20 MP, 20 detik, JPG/PNG/WEBP, kuota 10/hari WIB, resize 2048 px, stored ≤1,5 MB, retensi 30 hari | CR-020 |
| Q-06 (`01:213`) | `FIREBASE_AUTH.md:17-25`, `apps/web/src/pages/ForgotPasswordPage.tsx` | Firebase `sendPasswordResetEmail`, bukan "Hubungi Super Admin" | CR-025 |
| `*[Isi dari inspeksi Figma node-id=24-8]*` (`01:93`, `02:16,166`, `03:54,89`) | Figma | Masih membutuhkan inspeksi desain | Tetap placeholder |

---

## 5. Log Pengerjaan Task (append-only)

| ID | Waktu | Task / Fase | File | Jenis | Detail Sebelum → Sesudah | Alasan | Dampak Fase | Status |
|---|---|---|---|---|---|---|---|---|
| LOG-001 | 2026-12-30 \| Wednesday \| 15:30 WIB | Audit + inisialisasi backlog | `docs/fe-dev/05_BACKLOGS.md`, `docs/fe-dev/04_TASK_BUGS_FIX.md` | CHANGE | `05_BACKLOGS.md` kosong → berisi audit, CR-015..CR-025, pemetaan field, aturan log; `04` → tambah aturan logging wajib | Backend sudah aktif; dokumen v1.5 berasumsi mock; backend tidak diubah | 1–6 → Needs Review saat CR diimplementasi | Done |
| LOG-002 | 2026-12-30 \| Wednesday \| 15:42 WIB | Keputusan Opsi A + penyelarasan dokumen | `docs/fe-dev/01_PRODUCT_REQUIREMENT.md`, `02_USER_FLOW.md`, `03_DESIGN_SPEC.md`, `04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md` | DECISION | Asumsi "backend ditunda / mock" (CR-009) → integrasi ke `/api/v1` aktif, backend tidak diubah, fitur tanpa endpoint = gap v1 (CR-024); auth Firebase, guest claim, koreksi OCR + HITL, enum status & flag, model chat 1 pesan = 1 `Check`, placeholder batas/kuota diisi, Q-06 ditutup | Keputusan Product Owner Opsi A; bukti `backend/API.md`, `agent/schemas.py`, `docs/FIREBASE_AUTH.md`, `config.py` | 1–6 | Done |
| LOG-003 | 2026-12-30 \| Wednesday \| 15:42 WIB | Tambah flow acuan `../fe-dev/src/style` | `docs/fe-dev/04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md`, `01_PRODUCT_REQUIREMENT.md`, `03_DESIGN_SPEC.md` | CHANGE | Reading order & prompt tiap fase → wajib baca `design-tokens.json` + `reference/*.png`; tambah peta acuan per fase (frame uji 390/744/834/1024/1440), langkah START→IMPLEMENTASI→CEK VISUAL→DONE, dan kolom acuan di entri log | CR-026; acuan visual `fe-dev/src/style/reference/*.png` & token mesin `fe-dev/src/style/design-tokens.json` | 1–6 | Done |
| LOG-004 | 2026-12-30 \| Wednesday \| 15:44 WIB | Koreksi tabel markup | `docs/fe-dev/03_DESIGN_SPEC.md` | CORRECTION | Pipa pada `StatusBadge type=halal bpom` tidak dieskap → dieskap sebagai `halal\|bpom` di dalam sel tabel | Validasi tabel Markdown | 3 | Done |
| LOG-005 | 2026-12-30 \| Wednesday \| 15:56 WIB | Gate pra-Fase 1 / D-03 + CR-027 | `docs/fe-dev/04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md`, `fe-dev/.env.example`, `fe-dev/.env.local`, `fe-dev/src/vite-env.d.ts`, `fe-dev/src/shared/lib/env.ts` | CHANGE | D-03 unchecked → checked (`npm` + `package-lock.json`, inventarisasi `fe-dev/src/style` & `App.vue`); "tanpa mock" → real API via env + mock sementara berpenanda `MOCK · CR-024` hanya untuk gap CR-024; `04` List Feature 10 gap → ⛔, progres `0/20 aktif`; tambah G-1..G-5 | CR-027; permintaan tambahan mock/env per fase; backend tidak diubah | 1–6 | Done (dokumen & env) |
| LOG-006 | 2026-12-30 \| Wednesday \| 15:56 WIB | Verifikasi gate Fase 1 | `fe-dev/` | BLOCKED | `npm run build` → **sukses** (`vue-tsc -b && vite build`), `.env.local` terisi emulator, docs/env selaras; namun `http://localhost:8000/docs` & `/api/v1/me` → `connection refused` (backend & Postgres belum berjalan), emulator `127.0.0.1:9099` belum berjalan | G-4 & G-5 belum terpenuhi; jangan menulis `✅ GATE FASE 1 = READY` sebelum keduanya ✅ | 1 → Gate | Blocked |
| LOG-007 | 2026-12-30 \| Wednesday \| 16:05 WIB | **✅ GATE FASE 1 = READY** — Jalur A (dev auth sementara) | `docs/fe-dev/04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md`, `fe-dev/.env.local`, `fe-dev/src/shared/services/api.ts` | DONE | `VITE_AUTH_MODE=dev` + `DEV_AUTH_TOKEN=local-dev-token` + `apiFetch` (error envelope/request_id/Retry-After); backend dijalankan dengan `GOOGLE_APPLICATION_CREDENTIALS= FIREBASE_PROJECT_ID= ALLOW_DEV_AUTH=true ENVIRONMENT=dev .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`; cek: `docs=200`, `me_no_token=401`, `healthz=200`, `me_dev_token` lolos auth (mencapai DB layer); `npm run build` sukses | CR-028; env Firebase belum tersedia; `uv run` gagal (pre-existing UTF-16 di `backend/pyproject.toml`), `backend/.env` merujuk `firebase-adminsdk.json` yang tidak ada → override env saat launch, backend tidak diubah | 1 → Gate | Done |
| LOG-008 | 2026-12-30 \| Wednesday \| 21:16 WIB | Fase 1 / F-01 — Fondasi, tokens, struktur `fe-dev` | `docs/fe-dev/05_BACKLOGS.md`; scope: `fe-dev/package.json`, `package-lock.json`, `vite.config.ts`, `tsconfig.app.json`, `eslint.config.js` (baru), `components.json` (baru), `index.html`, `src/main.ts`, `src/App.vue`, `src/vite-env.d.ts`, `src/shared/lib/{env.ts,utils.ts}`, `src/shared/services/{api.ts,mock/index.ts}`, `src/shared/styles/{tokens.css,main.css,typography.css,base.css}`, `src/shared/components/EnvironmentNotice.vue`, `src/app/router/index.ts`, `src/app/pages/FoundationPreviewPage.vue`, kerangka `src/{app,shared,user,admin}/**`, `src/style/design-tokens.json`; hapus scaffold `src/components/{HelloWorld,Layout}.vue` + `src/style.css` | START | Baseline: tabel status Fase 1 = `Not Started`, F-01 ⬜; GATE FASE 1 READY (LOG-007); `env.ts`/`api.ts`/`vite-env.d.ts`/`.env.local` Jalur A (CR-028) sudah ada & build lulus; proyek Vite 8 + Vue 3.5 + Tailwind 4 sudah ada tetapi vue-router, pinia, firebase, ESLint, vue-sonner, shadcn-vue belum terpasang; `components.json` + alias `@` belum ada; `src/style.css` hanya `@import "tailwindcss"`; `index.html:6` tag `<link>` tidak lengkap; acuan Fase 1 = `fe-dev/src/style/design-tokens.json` (peta acuan `04:89`, tanpa PNG); sudah baca `01`–`05` + `backend/API.md` | Perintah Fase 1 (`04:206-230`), CR-026; nilai token mengacu `design-tokens.json` + `03` §2/3/4/6; backend tidak diubah; seluruh instalasi npm menunggu persetujuan user (instruksi khusus prompt) | 1 | In Progress |
| LOG-009 | 2026-12-30 \| Wednesday \| 21:24 WIB | Fase 1 / F-01 — instalasi dependensi | `fe-dev/package.json`, `fe-dev/package-lock.json` | CHANGE | Sebelum: hanya `vue@3.5`, `lucide-vue-next`, `tailwindcss@4`, `@tailwindcss/vite`, `vite@8`, `vue-tsc`, `typescript` → Sesudah runtime: `vue-router@5.7.7`, `pinia@4.1.1`, `firebase@13.5.1`, `vue-sonner@2.1.0`, `reka-ui@2.13.1`, `class-variance-authority@0.7.1`, `clsx@2.1.1`, `tailwind-merge@3.7.3`, `tw-animate-css@1.5.0`, `@vueuse/core@15.1.0`; dev: `eslint@10.17`, `@eslint/js@10.0.1`, `typescript-eslint@8.79.0`, `eslint-plugin-vue@10.14.0`, `vue-eslint-parser@10.5.1`, `globals@17.15.1`, `eslint-plugin-import-x@4.20.5`, `eslint-import-resolver-typescript@4.4.6`; +script `lint`/`lint:fix` | Checklist `04:222`; persetujuan user via dialog ask (opsi: install semua, font via Google Fonts); peer deps diverifikasi (`vue-router` butuh vue ^3.5.34 & vite ^7/8; `typescript-eslint` dukung TS <6.1 & eslint 8/9/10; `eslint-plugin-vue` dukung eslint 10). Warning EBADENGINE sebagian paket firebase minta node >=24.12 (aktual Node 22.23.5) — hanya warning; `firebase` belum diimpor Fase 1 sehingga tidak masuk bundle | 1 | Done |
| LOG-010 | 2026-12-30 \| Wednesday \| 21:34 WIB | Fase 1 / F-01 — koreksi token gradien | `fe-dev/src/style/design-tokens.json` | CORRECTION | `gradient` hanya `soft` + `admin` → tambah `gradient.brand` (`#0F766E` → `#14B8A6`, posisi 0/1) dengan `$description` bahwa fungsi final menunggu inspeksi node-id=24-8 | `03` §2.3 mendefinisikan `grad-brand` tetapi JSON menghilangkannya; aturan `04:81-82` & `03:10`: bila JSON vs 03 beda, ikuti 03 → perbaiki JSON → catat CHANGE+CORRECTION. Bukti `03_DESIGN_SPEC.md:54` | 1 | Done |
| LOG-011 | 2026-12-30 \| Wednesday \| 21:36 WIB | Fase 1 / F-01 — layer token & gaya | `fe-dev/src/shared/styles/tokens.css` (baru), `typography.css` (baru), `base.css` (baru), `main.css` (baru), `fe-dev/src/style.css` (dihapus) | CHANGE | `src/style.css` hanya `@import "tailwindcss"` → sistem token lengkap: (1) `:root` token mentah 16 warna dasar + 4 pasang status + 3 gradien + overlay + 7 langkah spasi (rem) + kontrol 44/48 + ukuran layout/scan + bridge semantik shadcn (`--background/--foreground/--card/--primary/--muted/--accent/--destructive/--border/--ring/--sidebar-*`); (2) `[data-area='admin']` override `--radius-control` ke md; (3) `@theme`: reset `--breakpoint-*: initial` lalu `tablet:46.5rem` (744) & `desktop:80rem` (1280), `--font-heading/--font-ui`, radius sm6/md12/lg16/pill, shadow primary/glow; (4) `@theme inline` memetakan warna ke utilitas Tailwind; (5) 12 kelas `.type-*` responsif (mobile default → ≥744) + `.nums-tabular`; (6) base focus-visible 2px, reduced-motion, selection, `.rounded-control`, `.page-container` 16/24/32 | `03` §2/3/4/5.1/6 + `design-tokens.json`; CR-026. Keputusan penamaan: mint dekoratif memakai `brand-accent` (nama JSON/`03:225`) karena `accent` semantik shadcn = `tint` (`03:240`); `text-muted` dipetakan ke `muted-foreground` + `muted-strong`, var mentah `--text-muted*` tetap ada. Bukti build: CSS 35.97 kB; `grep` utilitas `.bg-brand-accent`, `.bg-warning-soft`, `.text-warning`, `.shadow-primary`, `.rounded-pill`, `.tablet\:grid-cols-4`, `.desktop\:grid-cols-8` semuanya ada; breakpoint default hilang (`--breakpoint-sm/md/lg` = 0), hanya `@media (width>=46.5rem)` & `(width>=80rem)` (+ `width<=600px` bawaan `vue-sonner/style.css`) | 1 | Done |
| LOG-012 | 2026-12-30 \| Wednesday \| 21:36 WIB | Fase 1 / F-01 — util shadcn & kerangka mock | `fe-dev/src/shared/lib/utils.ts`, `fe-dev/src/shared/services/mock/index.ts`, `fe-dev/src/shared/services/mock/README.md` | CHANGE | Belum ada → `cn()` (clsx + tailwind-merge, helper standar shadcn-vue); kerangka mock CR-024: `MOCKABLE_FEATURES` (favorites/reports/product_requests/admin_catalog/profile_edit), `assertMockEnabled(feature)` yang throw bila `isMockEnabled` false, `mockBadgeLabel()` = `MOCK · CR-024`, plus README aturan boleh/larang; TANPA data palsu | Checklist `04:224`; CR-027 (`04:114-129`); mock auth/chat/OCR/claim/admin dilarang | 1 | Done |
| LOG-013 | 2026-12-30 \| Wednesday \| 21:37 WIB | Fase 1 / F-01 — router minimal | `fe-dev/src/app/router/index.ts` | CHANGE | Belum ada router → `createWebHistory(import.meta.env.BASE_URL)` + satu rute `/` (name `foundation-preview`, lazy import `FoundationPreviewPage`) + catch-all redirect `/`; guard sesi→role→screen-size, rute `/welcome`, `/admin/*`, `/forbidden` sengaja belum dibuat (Fase 2/4/5) | Scope `src/app/` (`04:212`); peta rute final `02` §1 tidak didahului agar tidak melanggar scope fase | 1 | Done |
| LOG-014 | 2026-12-30 \| Wednesday \| 21:40 WIB | Fase 1 / F-01 — shell aplikasi, entry, HTML, alias | `fe-dev/src/main.ts`, `fe-dev/src/App.vue`, `fe-dev/index.html`, `fe-dev/vite.config.ts` | CHANGE | `main.ts` lama hanya `createApp(App)` + `./style.css` → pasang Pinia + router + `vue-sonner/style.css` + `@/shared/styles/main.css`; `App.vue` lama merender `Layout` uji coba → `EnvironmentNotice` + `RouterView` + `Toaster`; `index.html`: perbaiki baris `<link` yang tidak lengkap (build baseline memunculkan parse5 `unexpected-character-in-attribute-name` di `index.html:7`) + tambah Google Fonts `Inter:wght@400;600;700` & `Merriweather+Sans:wght@400;700` (keputusan user: font via CDN, TANPA @fontsource) + preconnect + `viewport-fit=cover` + `theme-color` + description; `vite.config.ts`: tambah `resolve.alias['@'] → ./src` via `fileURLToPath` | Checklist `04:221-222,225`; temuan error HTML saat build baseline; `03` §3 (hanya 2 font) & §5.1 (safe-area). `theme-color` adalah satu-satunya hex di luar layer token (meta HTML, tidak bisa memakai var CSS) | 1 | Done |
| LOG-015 | 2026-12-30 \| Wednesday \| 21:44 WIB | Fase 1 / F-01 — konfigurasi shadcn, TS paths, ESLint batas modul | `fe-dev/components.json` (baru), `fe-dev/tsconfig.app.json`, `fe-dev/eslint.config.js` (baru), `fe-dev/package.json` | CHANGE | `components.json` shadcn-vue gaya `new-york`, Tailwind v4 (`tailwind.config:""`, css `src/shared/styles/main.css`, cssVariables), alias `components:@/shared/components`, `ui:@/shared/ui`, `utils:@/shared/lib/utils`, `lib:@/shared/lib`, `composables:@/shared/composables`, iconLibrary lucide; `tsconfig.app.json` tambah `paths {"@/*":["./src/*"]}` (opsi `baseUrl` dihapus karena TS6: error TS5101 deprecated); `eslint.config.js` flat config: `@eslint/js` + `typescript-eslint` recommended + `eslint-plugin-vue` flat/recommended + `vue-eslint-parser` dengan parser TS untuk SFC + `import-x/no-restricted-paths` 4 zona (user↔admin; shared→user; shared→admin) + resolver `typescript` (project `tsconfig.app.json`) & node; `package.json` +skrip `lint`/`lint:fix` | Checklist `04:222,226`; done criteria `04:228` ("lint batas modul gagal jika dilanggar"). `src/app` sengaja tidak dibatasi karena composition root yang merakit user/admin | 1 | Done |
| LOG-016 | 2026-12-30 \| Wednesday \| 21:47 WIB | Fase 1 / F-01 — halaman contoh, banner, kerangka folder, bersih scaffold | `fe-dev/src/app/pages/FoundationPreviewPage.vue` (baru), `fe-dev/src/shared/components/EnvironmentNotice.vue` (baru), 14 `.gitkeep` folder kerangka, hapus `fe-dev/src/components/HelloWorld.vue`, `fe-dev/src/components/Layout.vue`, `fe-dev/src/style.css` | CHANGE | Halaman contoh: 16 swatch warna dasar + 4 status + 3 gradien + 12 sampel gaya tipe + 7 bar spasi + 4 kotak radius + demo `--radius-control` pill vs `data-area="admin"` md + 2 kartu shadow + 15 chip token layout/scan + indikator breakpoint murni CSS + panel nilai env + tombol uji `GET /healthz` via `apiFetch`/`ApiError`; `EnvironmentNotice` merender `environmentNotice` (`DEV AUTH · data lokal` / `DEMO …`); kerangka folder sesuai `04:210-216` (`app/{router,providers,pages}`, `shared/{components,ui,auth,composables,lib,services/mock,stores,styles,types}`, `user/{layouts,pages,components,services}`, `admin/{…}`); scaffold demo Vite + header uji "Trials header" (`bg-red-500`) dihapus setelah persetujuan user via ask; `Logo.svg` + `assets/favicon_io/*` dipertahankan sebagai aset brand | Done criteria `04:228` ("halaman contoh menampilkan warna dan font token"); CR-027 banner; "rapikan proyek Vite" `04:218`. Bukti SSR (`renderToString`, entry sementara lalu dihapus): page 28.104 karakter, 16 figure swatch, 12 kelas `type-*`, `data-area="admin"`, teks DEV AUTH, tanpa error; `EnvironmentNotice` SSR menghasilkan `role="status"` + teks banner. Tidak ada hex di kedua komponen (hanya `var(--…)` & kelas token) | 1 | Done |
| LOG-017 | 2026-12-30 \| Wednesday \| 21:54 WIB | Fase 1 / F-01 — perketat validasi placeholder env | `fe-dev/src/shared/lib/env.ts` | CHANGE | `isPlaceholder` semula `/^<.*>$/` (hanya menolak nilai yang seluruhnya placeholder) → `/<[^>]+>/` (menolak placeholder yang tertanam, contoh `VITE_FIREBASE_AUTH_DOMAIN=<FIREBASE_PROJECT_ID>.firebaseapp.com` di `.env.example:7`). Verifikasi runtime 6 skenario lewat transpile TS + shim `import.meta.env` (skrip `/tmp/opencode/envcheck/`, bukan file repo): (1) dev-lokal lolos + notice DEV AUTH; (2) PROD+`AUTH_MODE=dev` throw "tidak diizinkan pada build produksi"; (3) PROD+`USE_MOCK_DATA=true` throw; (4) placeholder Firebase kini menolak `apiKey, authDomain, projectId, appId`; (5) konfig Firebase valid lolos & `environmentNotice=null`; (6) scope `VITE_MOCK_FEATURES=favorites,reports` → hanya dua fitur true | Checklist `04:223`; celah ditemukan saat verifikasi; kontrak env tidak berubah, hanya validasi lebih ketat. `api.ts` & `vite-env.d.ts` sudah sesuai dari LOG-007 dan tidak diubah | 1 (semua fase memakai env) | Done |
| LOG-018 | 2026-12-30 \| Wednesday \| 22:04 WIB | Fase 1 / F-01 — update status dokumen `04` | `docs/fe-dev/04_TASK_BUGS_FIX.md` | CHANGE | 9 checkbox Fase 1 `[ ]`→`[x]`; tabel status fase baris 1 `Not Started`→`Done (LOG-008 s.d. LOG-019)`; List Feature F-01 ⬜→✅ tanggal 2026-12-30; progres `0 / 20`→`1 / 20 aktif selesai` | Aturan update status `04:29`; ini HANYA status/checklist, tidak mengubah norma/spesifikasi `01`–`03`, sehingga tidak ada CR baru. Detail tetap di `05` (file ini), bagian 8 `04` tetap ringkasan | 1 | Done |
| LOG-019 | 2026-12-30 \| Wednesday \| 22:06 WIB | Fase 1 / F-01 — DONE | `fe-dev/`: `package.json`, `package-lock.json`, `components.json`, `eslint.config.js`, `index.html`, `vite.config.ts`, `tsconfig.app.json`, `src/main.ts`, `src/App.vue`, `src/vite-env.d.ts` (tidak berubah), `src/style/design-tokens.json`, `src/shared/lib/{env.ts,utils.ts}`, `src/shared/services/{api.ts (tidak berubah),mock/index.ts,mock/README.md}`, `src/shared/styles/{tokens,typography,base,main}.css`, `src/shared/components/EnvironmentNotice.vue`, `src/app/router/index.ts`, `src/app/pages/FoundationPreviewPage.vue`, 14 `.gitkeep`; hapus `src/components/{HelloWorld,Layout}.vue`, `src/style.css`; `docs/fe-dev/04_TASK_BUGS_FIX.md`, `05_BACKLOGS.md` | DONE | Done criteria `04:228`: (1) **build** `npm run build` (`vue-tsc -b && vite build`) SUKSES 1753 modul — `index.html` 1.10 kB tanpa warning parse, CSS 35.97 kB, chunk `FoundationPreviewPage` lazy 18.13 kB, index 118.65 kB; (2) **dev server** SUKSES: server Vite proyek sudah berjalan di `127.0.0.1:5173` PID 24189 (bukan dijalankan agent; TIDAK dimatikan) — `GET /` 200 (`#app` + link font), `/src/main.ts`, `/src/App.vue`, router, preview page, EnvironmentNotice, `main.css`, `env.ts` semuanya 200 & transform tanpa error; upaya start agent di port 5199 ditolak `vite:command-lock` karena lock 5173 (perilaku lock Vite 8 yang benar); (3) **halaman contoh** menampilkan warna + font token (bukti SSR 28.104 char & inspeksi CSS di LOG-011/016); (4) **env tervalidasi** — 6/6 skenario PASS (LOG-017), `.env.local` Jalur A dev (CR-028) tetap; guard produksi terbukti: string throw "tidak diizinkan pada build produksi" hadir di bundle hasil build dengan env dev (modul Firebase di-eliminasi DCE karena mode dev konstan); guard bersifat runtime sesuai desain G-3 yang mewajibkan `npm run build` lulus dengan `.env.local` dev (bukan build-time fail); (5) **lint batas modul** — `npm run lint` exit 0 tanpa warning setelah `--fix`; 4 file probe pelanggaran (dihapus, tidak tersisa di git) membuktikan `import-x/no-restricted-paths` error + exit 1 untuk user→admin via alias `@`, user→admin relatif, admin→user alias, shared→user alias; (6) **tanpa hex baru di komponen** — grep `#[0-9a-fA-F]{3,8}` pada `src/**/*.vue` & `src/**/*.ts` di luar `src/style/` = 0; hex hanya di `tokens.css` (sumber token), `index.html` `theme-color`, dan aset SVG brand; (7) log START/CHANGE/DONE + acuan tercatat (LOG-008..019), acuan `fe-dev/src/style/design-tokens.json` + `03` (peta acuan `04:89`: Fase 1 hanya tokens, tanpa PNG) | Acuan: `fe-dev/src/style/design-tokens.json`, `03_DESIGN_SPEC.md` §2–§6, `04` Fase 1, CR-026/027/028. **Sisa/catatan:** (a) tidak ada Chromium/Playwright/browser di environment sehingga cek visual piksel & screenshot frame 390/834/1440 belum dilakukan agent — verifikasi via SSR + CSS + transform dev; user dapat membuka `http://localhost:5173` (server sudah jalan) untuk cek manual; cek visual penuh dengan `reference/*.png` di Fase 3/6; (b) komponen shadcn-vue aktual belum dibuat — Fase 3; Fase 1 hanya deps + `components.json` + `cn` + bridge CSS; (c) font via Google Fonts CDN sesuai pilihan user (self-host @fontsource butuh instalasi baru + persetujuan); (d) Postgres belum jalan & CR-028 dev-token tetap Open sementara — tidak memblokir Fase 1 (tanpa DB), wajib sebelum Fase 2/4; (e) alias `color.flag.red/yellow/green` di JSON dipertahankan (alias ke status) dan akan ditinjau Fase 3/F-05 karena CR-022 menghapus level flag; (f) breakpoint default Tailwind di-reset ke tablet/desktop — komponen shadcn Fase 3 yang memakai `sm/md/lg` akan disesuaikan; (g) placeholder `*[inspeksi node-id=24-8]*` tetap dipertahankan, tidak dikarang | 1 → Done; F-01 ✅ 2026-12-30; progres 1/20 | Done |

> **Sisa keterbatasan Jalur A (CR-028):** Postgres belum berjalan (`/readyz` 503; `/api/v1/me` bertoken → 500 saat query DB) — wajib disiapkan sebelum Fase 4.
> Firebase auth asli/emulator belum aktif — wajib diganti sebelum Fase 2 auth selesai & produksi.

> Isi baris baru untuk **setiap** `START`, `CHANGE`, `DECISION`, `DONE`,
> `BLOCKED`, `NEEDS REVIEW`, `CORRECTION` sesuai aturan `04_TASK_BUGS_FIX.md`
> bagian 0. Kolom `Waktu` wajib memuat tanggal, hari, dan jam aktual.

---

## 6. Mode Env & Gate Fase 1 (CR-027)

### 6.1 Kontrak env (`fe-dev/.env.example` → `.env.local`)

| Variabel | Status | Aturan |
|---|---|---|
| `VITE_API_BASE_URL` | sudah ada | `http://localhost:8000`; semua endpoint `/api/v1` lewat API nyata |
| `VITE_AUTH_MODE` | sudah ada | `firebase` \| `dev`; `dev` **throw** di produksi (`env.ts`) |
| `VITE_FIREBASE_API_KEY`, `_AUTH_DOMAIN`, `_PROJECT_ID`, `_APP_ID` | sudah ada | isi nilai asli atau emulator; placeholder `<...>` **throw** di `env.ts`; jangan isi service account |
| `VITE_FIREBASE_AUTH_EMULATOR_HOST` | sudah ada | `127.0.0.1:9099` di `.env.local`; jalankan `firebase emulators:start --only auth`; backend dijalankan dengan `FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099`, `ENVIRONMENT=dev`, `FIREBASE_PROJECT_ID=real-skincare` (tanpa mengubah file backend) |
| `VITE_USE_MOCK_DATA` | **baru** | default `false`; `true` hanya untuk gap CR-024; **throw** di produksi |
| `VITE_MOCK_FEATURES` | **baru** | csv opsional: `favorites,reports,product_requests,admin_catalog,profile_edit`; kosong = semua saat `VITE_USE_MOCK_DATA=true` |

**Penanda UI wajib:** badge `MOCK · CR-024` + banner `DEMO` / `DEV AUTH` (`environmentNotice` di `src/shared/lib/env.ts`).

### 6.2 Matriks real API vs mock sementara per fase

| Fase | Sambung env (real) | Mock sementara (CR-027) |
|---|---|---|
| 1 | env + adapter API, `vite-env.d.ts`, `env.ts` | Tidak ada mock data |
| 2 | Firebase 2 app + `/api/v1/me` (atau emulator) | Dilarang mock auth |
| 3 | Tipe enum/flag dari backend | Fixture pratinjau komponen saja |
| 4a–4d-4 | `/chats`, `/checks`, `/checks/ocr-scans`, `PATCH`, `select-candidate`, `/auth/guest/claim`, `/me/data`, quota | Dilarang mock |
| 4d-5, 4e | Library `/checks`+`/chats`, Settings baca `/me` | `product_requests`, `favorites`, `reports`, `profile_edit` — berpenanda |
| 5a–5b | claim admin + `/api/v1/admin/*` | Dilarang mock |
| 5c–5g | — | `admin_catalog` — berpenanda, tanpa POST/upsert |
| 6 | Uji akhir dengan env nyata | Audit penanda & guard produksi |

### 6.3 Pertanda masuk Fase 1

**✅ GATE FASE 1 = READY** — dicatat di LOG-007
(`2026-12-30 \| Wednesday \| 16:05 WIB`):

- [x] G-1 D-03 dicentang + LOG-005.
- [x] G-2 CR-027 & penyelarasan `04`, `05`, `.env.example`, `vite-env.d.ts`, `env.ts`, `api.ts`.
- [x] G-3 `.env.local` terisi (Jalur A: `VITE_AUTH_MODE=dev`) + `npm run build` lulus.
- [x] G-4 `GET http://localhost:8000/docs` → 200, `/api/v1/me` tanpa token → 401, `healthz` → 200; CORS mengizinkan `http://localhost:5173`.
- [x] G-5 Jalur A (CR-028) aktif: bearer `local-dev-token` diterima auth dev. Firebase asli/emulator ditunda sampai env diberikan.

**Catatan sebelum Fase 4:** siapkan Postgres (`/readyz` 503 saat ini) dan ganti Jalur A ke Jalur B/C (CR-028) sebelum Fase 2 auth & produksi. Jalankan prompt Fase 1 (`04_TASK_BUGS_FIX.md`, Fase 1).
