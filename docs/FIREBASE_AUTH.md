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

Di Firebase Console, aktifkan **Authentication → Sign-in method → Email/Password**.
Tambahkan `localhost` dan domain deploy di **Authentication → Settings → Authorized
domains**. URL reset password juga harus memakai domain yang diizinkan.

Pendaftaran mengirim email verifikasi lalu langsung sign out. User harus membuka link
verifikasi dan masuk kembali sebelum dapat memakai API karena backend secara default
mewajibkan email terverifikasi (`AUTH_REQUIRE_VERIFIED_EMAIL=true`).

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
jika kebijakan keamanan memerlukannya karena menambah validasi jaringan per request.
Dengan default `false`, token yang dicabut atau akun yang dinonaktifkan tetap berlaku
sampai ID token kedaluwarsa (maksimal ~1 jam). `AUTH_REQUIRE_VERIFIED_EMAIL` default
`true`; akun yang belum memverifikasi email ditolak dengan `403`.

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
environment `dev`, `local`, atau `test`.
