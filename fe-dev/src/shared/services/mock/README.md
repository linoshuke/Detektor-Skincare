# `shared/services/mock/`

Kerangka mock sementara untuk **gap CR-024** saja, diatur oleh CR-027.

## Kapan boleh memakai mock

Hanya untuk fitur yang **tidak punya endpoint backend** (`backend/API.md`):

| Feature key | Area | Fase |
|---|---|---|
| `favorites` | Favorit user | 4e |
| `reports` | Laporan error | 4e |
| `product_requests` | Permintaan produk (user + antrean admin) | 4d-5 / 5f |
| `admin_catalog` | CRUD/impor produk & flag admin | 5c–5g |
| `profile_edit` | Edit profil | 4e |

## Kapan dilarang

Auth (Firebase), chat/checks, OCR (`/checks/ocr-scans*`), guest claim
(`/auth/guest/claim`), kuota, dan seluruh `/api/v1/admin/*` yang sudah ada
**wajib** memakai API nyata lewat `../api.ts`. Tidak boleh ada mock untuk itu.

## Cara mengaktifkan (hanya lokal)

Di `fe-dev/.env.local`:

```env
VITE_USE_MOCK_DATA=true
# kosong = semua fitur gap; atau batasi:
VITE_MOCK_FEATURES=favorites,reports
```

`env.ts` melempar error pada build produksi bila `VITE_USE_MOCK_DATA=true`.

## Penanda UI wajib

- Badge `MOCK · CR-024` pada komponen yang memakai data mock
  (`MOCK_BADGE_TEXT` dari `../../lib/env`).
- Banner `DEMO` dari `environmentNotice` tampil di atas aplikasi.

Lihat `05_BACKLOGS.md` CR-024, CR-027, dan `04_TASK_BUGS_FIX.md` Fase 1.
