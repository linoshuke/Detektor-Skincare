# Firebase Authentication

## Web client

`apps/web/.env.local` memakai konfigurasi Firebase Web SDK. Nilai `VITE_*` memang
terkirim ke browser; jangan menaruh service account atau private key di sana.

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_AUTH_MODE=firebase
VITE_FIREBASE_API_KEY=...
VITE_FIREBASE_AUTH_DOMAIN=real-skincare.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=real-skincare
VITE_FIREBASE_APP_ID=...
```

Di Firebase Console, aktifkan **Authentication → Sign-in method → Email/Password**,
**Google**, dan **Anonymous**. Tambahkan `localhost` dan domain deploy di
**Authentication → Settings → Authorized domains** (domain popup Google juga harus
terdaftar di OAuth consent screen / Authorized JavaScript origins bila diperlukan).
URL reset password juga harus memakai domain yang diizinkan.

Pendaftaran mengirim email verifikasi lalu langsung sign out. User harus membuka link
verifikasi dan masuk kembali sebelum dapat memakai API karena backend secara default
mewajibkan email terverifikasi (`AUTH_REQUIRE_VERIFIED_EMAIL=true`).

## Guest anonymous

`apps/web` menginisialisasi dua app Firebase: app `[DEFAULT]` untuk akun nyata dan
app `guest` (`getAuth` masing-masing punya persistence terpisah). `signInAnonymously`
dipanggil hanya saat ada request API yang butuh penyimpanan, bukan saat halaman pertama
dimuat. Token guest dikirim sebagai `Authorization: Bearer <ID token anonymous>` dan
diterima backend tanpa verifikasi email; guest tidak pernah mendapat claim admin.

Karena sesi guest disimpan terpisah, registrasi (yang melakukan sign out pada app
utama), verifikasi email, login email/password atau Google, dan reload tidak
menghapusnya. Sebelum klaim, client menunggu request guest yang masih berjalan selesai
agar tidak ada baris yang tertulis setelah pemindahan.

Setelah login, client memanggil `POST /api/v1/auth/guest/claim` dengan token akun
nyata dan token guest di body. Backend memindahkan kepemilikan `checks`,
`chat_sessions`, dan `ocr_scans` dalam satu transaksi, mencatat tombstone
`claimed_guest_uids`, lalu menghapus akun anonymous Firebase lewat Admin SDK. Token
guest yang sudah diklaim ditolak dengan `401 "Guest session has already been claimed"`
pada endpoint lain, sehingga tidak bisa dipakai lagi untuk membuat baris baru.

Respons klaim memuat `guest_account_deleted`:

- `true` → akun anonymous sudah hilang; client melakukan `signOutGuest()`.
- `false` → pemindahan data berhasil tetapi penghapusan akun gagal sementara; sesi
  guest dipertahankan dan client menandai klaim sebagai pending untuk diulang. Retry
  klaim dengan token guest yang sama mengembalikan angka `0` dan mencoba hapus lagi.
- `401` atau error token guest terminal (`auth/user-not-found`,
  `auth/invalid-user-token`, `auth/user-token-expired`, `auth/user-disabled`) → sesi
  guest sudah tidak dapat dipulihkan; client melakukan `signOutGuest()`.
- Error jaringan / `429` / `5xx` → login tetap berhasil, klaim ditandai pending.

Klaim hanya berlaku untuk akun nyata dengan email terverifikasi (`password` atau
`google.com`). Akun anonymous yang dihapus tidak pernah menyentuh akun email/Google
yang sedang login.

## API backend

Backend menerima `Authorization: Bearer <Firebase ID token>` lalu memverifikasi token
dengan Firebase Admin SDK. Isi `backend/.env` pada development/production:

```env
ENVIRONMENT=production
AUTH_REQUIRED=true
FIREBASE_PROJECT_ID=real-skincare
GOOGLE_APPLICATION_CREDENTIALS=C:\secure\real-skincare-service-account.json
```

Alternatif deployment: simpan seluruh JSON service account di secret manager lalu isi
`FIREBASE_SERVICE_ACCOUNT_JSON`. Jangan commit file service account, path private key,
atau nilai secret.

`FIREBASE_CHECK_REVOKED=true` melakukan pemeriksaan revocation tambahan. Aktifkan hanya
jika kebijakan keamanan memerlukannya karena menambah validasi jaringan per request dan
memakai kuota lookup Identity Toolkit. Dengan default `false`, verifikasi token
berjalan offline; token yang dicabut atau akun yang dinonaktifkan tetap berlaku sampai
ID token kedaluwarsa (maksimal ~1 jam). Penolakan token guest setelah klaim **tidak**
mengandalkan revocation check, melainkan tabel tombstone `claimed_guest_uids` di DB.
Admin SDK diinisialisasi sekali per proses/konfigurasi dan dipakai bersama oleh
verifikasi token serta penghapusan akun anonymous. `AUTH_REQUIRE_VERIFIED_EMAIL`
default `true`; akun yang belum memverifikasi email ditolak dengan `403`.

## Limit free tier (Spark)

Angka berikut adalah limit no-cost project Firebase (Tier 1/Auth) yang berlaku saat
dokumen ini ditulis; limit dapat berubah, jadi cek ulang di Console/pricing.

| Area | Limit no-cost (Spark) | Implikasi untuk repo ini |
| --- | --- | --- |
| Auth MAU Tier 1 (email, anonymous, social/Google) | 50.000 MAU/bulan per project; anonymous ikut dihitung kecuali *automatic clean-up* aktif (butuh Identity Platform) | Guest dibuat lazy hanya saat ada penyimpanan dan akun anonymous dihapus setelah klaim |
| Pembuatan akun | 100 akun/jam per IP | Hindari membuat sesi guest baru per request/halaman; demo banyak peserta di satu NAT bisa tersandung |
| Penghapusan akun | ±10 akun/detik, batch 1 request/detik | `delete_user` per klaim aman; klaim dibatasi rate limit `general` 120/menit/user |
| Email verifikasi / reset password | 1.000/hari / 150/hari | Cukup untuk alur pendaftaran demo |
| Token exchange | ±18.000/menit per project | Aman untuk traffic lomba |
| Account lookup (Identity Toolkit) | ±900 lookup/menit | Hanya dipakai bila `FIREBASE_CHECK_REVOKED=true`; default `false` = verifikasi offline |
| Firestore / RTDB | 20.000 write & 50.000 read/hari, 1 GiB; RTDB 100 koneksi | Tidak dipakai; sinkronisasi guest→akun murni transaksi SQL PostgreSQL |

Sumber: <https://firebase.google.com/pricing>,
<https://firebase.google.com/docs/auth/limits>,
<https://cloud.google.com/identity-platform/pricing>,
<https://firebase.google.com/docs/auth/web/anonymous-auth> (diakses 2026-12-23).

## Admin

Claim admin diperiksa dari `admin=true` atau `role=admin` dalam Firebase ID token.

```powershell
cd backend
uv run python scripts/set_admin_claim.py --uid <FIREBASE_UID> --admin true
```

User harus logout/login kembali, atau klik **Muat ulang akses**, agar token mendapat
claim terbaru.

## Firebase Auth Emulator

Untuk test lokal tanpa project produksi:

```env
# apps/web/.env.local
VITE_FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099

# backend/.env
ENVIRONMENT=dev
FIREBASE_PROJECT_ID=real-skincare
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099
```

Jalankan `firebase emulators:start --only auth`. Backend menolak emulator di luar
environment `dev`, `local`, atau `test`. Auth Emulator mengizinkan Anonymous sign-in
secara default, sehingga alur guest bisa diuji tanpa mengaktifkan provider di project
produksi.
