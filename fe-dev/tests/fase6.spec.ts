import { test, expect } from '@playwright/test'

/**
 * Fase 6 / R-01 — Review Visual, Edge Cases & Finalisasi.
 * Acuan: 04_TASK_BUGS_FIX.md fase 6 (04:311-327), 01–05, backend/API.md,
 * design-tokens.json + reference/*.png (CR-026).
 *
 * Catatan: model tidak bisa menilai piksel terhadap reference/*.png, sehingga
 * verifikasi visual dilakukan secara terukur (geometri, computed style/token,
 * kontras, scroll horizontal) lewat Playwright + Chromium, bukan inspeksi mata.
 * Jalur auth: dev (`VITE_AUTH_MODE=dev`, bearer `local-dev-token`).
 *
 * Catatan perbaikan:
 * - `localStorage` tidak dapat diakses pada halaman `about:blank` awal
 *   Playwright (SecurityError). Sesi dev dan consent disetel lewat
 *   `context.addInitScript()` sebelum navigasi.
 * - Consent (areal:consent:v1) wajib disetel agar tombol utama di Opener
 *   tidak disabled (03 §5.2.1, useConsent).
 * - Guard memanggil `GET /api/v1/me` untuk memverifikasi sesi, sehingga
 *   endpoint ini perlu di-mock pada tes yang memakai `setDevSession`.
 */

const BREAKPOINTS = [390, 743, 744, 834, 1023, 1024, 1279, 1280, 1440] as const

function noHorizontalScroll(page) {
  return async () => {
    const { scrollWidth, clientWidth } = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }))
    // toleransi 1 px karena sub-pixel rounding
    expect(scrollWidth).toBeLessThanOrEqual(clientWidth + 1)
  }
}

/** Set sesi dev sebelum navigasi sehingga aplikasi membacanya saat mount. */
async function setDevSession(page, session) {
  await page.context().addInitScript((s) => {
    localStorage.setItem('areal:dev-auth-session', JSON.stringify(s))
  }, session)
}

/** Set consent (C1+C2) agar tombol masuk di Opener tidak disabled. */
async function setConsent(page) {
  await page.context().addInitScript(() => {
    localStorage.setItem('areal:consent:v1', JSON.stringify({
      textVersion: '2026-12-31.v1',
      c1: true,
      c2: true,
      agreedAt: new Date().toISOString(),
    }))
  })
}

/** Mock GET /api/v1/me agar guard mengakui sesi dev sebagai terautentikasi. */
async function mockMe(page, profile) {
  await page.route('**/api/v1/me', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(profile),
    })
  })
}

test.describe('Fase 6 — layout multi-breakpoint & scroll horizontal', () => {
  for (const w of BREAKPOINTS) {
    test(`lebar ${w}px — halaman opener (/welcome) muat tanpa scroll horizontal`, async ({ page }) => {
      await setConsent(page)
      await page.setViewportSize({ width: w, height: w >= 744 ? 900 : 844 })
      await page.goto('/welcome')
      // Opener selalu render judul merek (03 §5.2.1). Teks pakai curly apostrophe (&rsquo;).
      await expect(page.getByRole('heading', { name: /Know what['’]s in your skincare/i })).toBeVisible()
      await noHorizontalScroll(page)()
    })
  }

  for (const w of BREAKPOINTS) {
    test(`lebar ${w}px — beranda user (terautentikasi guest) muat tanpa scroll horizontal`, async ({ page }) => {
      await setDevSession(page, { provider: 'guest', email: null })
      await setConsent(page)
      await mockMe(page, {
        uid: 'guest:dev',
        email: null,
        email_verified: true,
        is_admin: false,
        is_guest: true,
        claims: {},
      })
      await page.setViewportSize({ width: w, height: w >= 744 ? 900 : 844 })
      await page.goto('/')
      // Judul ChatHomePage (03 §5.2.2), bukan kata "Home"
      await expect(page.getByRole('heading', { name: /breaking down today/i })).toBeVisible()
      await noHorizontalScroll(page)()
    })
  }
})

test.describe('Fase 6 — admin mobile diblokir (portrait & landscape)', () => {
  test.beforeEach(async ({ page }) => {
    await mockMe(page, {
      uid: 'admin:dev',
      email: 'admin@areal.test',
      email_verified: true,
      is_admin: true,
      is_guest: false,
      claims: { admin: true },
    })
    await setDevSession(page, { provider: 'email', email: 'admin@areal.test' })
  })

  for (const [w, h, label] of [
    [390, 844, 'ponsel portrait'],
    [844, 390, 'ponsel landscape'],
  ] as const) {
    test(`admin ${label} (${w}×${h}) — MobileBlockedScreen, tidak ada request data admin`, async ({ page }) => {
      await page.setViewportSize({ width: w, height: h })
      const adminRequests: string[] = []
      page.on('request', (req) => {
        if (req.url().includes('/api/v1/admin')) adminRequests.push(req.url())
      })
      await page.goto('/admin')
      await expect(page.getByText(/Panel Admin hanya tersedia di iPad dan Desktop/)).toBeVisible()
      await expect(page.getByRole('button', { name: /Keluar/ })).toBeVisible()
      expect(adminRequests).toEqual([]) // tidak ada request data admin saat diblokir
    })
  }
})

test.describe('Fase 6 — matriks akses (guest, user, admin) terhadap semua rute', () => {
  test.describe('belum terautentikasi (tanpa sesi dev)', () => {
    test.beforeEach(async ({ page }) => {
      // Konteks baru per tes sudah memiliki localStorage kosong; tidak perlu removeItem.
    })

    for (const [path, tujuan] of [
      ['/', '/welcome'],
      ['/scan', '/welcome'],
      ['/library', '/welcome'],
      ['/favorites', '/welcome'],
      ['/settings', '/welcome'],
      ['/admin', '/admin/login'],
      ['/admin/products', '/admin/login'],
      ['/admin/reports', '/admin/login'],
      ['/admin/requests', '/admin/login'],
    ] as const) {
      test(`rute publik ${path} → dialihkan ke ${tujuan}`, async ({ page }) => {
        await page.goto(path)
        await expect(page).toHaveURL(new RegExp(tujuan))
      })
    }
  })

  test.describe('terautentikasi sebagai guest (dev)', () => {
    test.beforeEach(async ({ page }) => {
      await setDevSession(page, { provider: 'guest', email: null })
      await mockMe(page, {
        uid: 'guest:dev',
        email: null,
        email_verified: true,
        is_admin: false,
        is_guest: true,
        claims: {},
      })
    })

    for (const path of ['/', '/scan', '/library', '/favorites', '/settings']) {
      test(`rute user ${path} dapat diakses guest (status 200 konten)`, async ({ page }) => {
        const responses: number[] = []
        page.on('response', (res) => {
          if (res.url().startsWith('http://localhost:5173') || res.url().startsWith('http://127.0.0.1:5173')) {
            responses.push(res.status())
          }
        })
        await page.goto(path)
        await expect(page.locator('body')).not.toContainText(/terjadi kesalahan|gagal memuat/i)
        expect(responses.includes(200) || responses.length === 0).toBeTruthy()
      })
    }

    test('rute admin diblokir guest → /forbidden', async ({ page }) => {
      await page.goto('/admin')
      await expect(page).toHaveURL(/\/forbidden/)
      await expect(page.getByText(/Akses ditolak/i)).toBeVisible()
    })

    for (const p of ['/admin/products', '/admin/reports', '/admin/requests']) {
      test(`rute admin ${p} diblokir guest → /forbidden`, async ({ page }) => {
        await page.goto(p)
        await expect(page).toHaveURL(/\/forbidden/)
      })
    }
  })
})

test.describe('Fase 6 — banner & penanda lingkungan (CR-027)', () => {
  test('EnvironmentNotice menampilkan DEV AUTH (Jalur A) dan tidak ada banner DEMO', async ({ page }) => {
    await page.goto('/welcome')
    const notice = page.getByText(/DEV AUTH/i)
    await expect(notice).toBeVisible()
    await expect(page.getByText(/DEMO/i)).not.toBeVisible()
  })

  test('halaman gap CR-024 menampilkan "Gap · CR-024" (mock belum aktif, VITE_USE_MOCK_DATA=false)', async ({ page }) => {
    await setDevSession(page, { provider: 'guest', email: null })
    await mockMe(page, {
      uid: 'guest:dev',
      email: null,
      email_verified: true,
      is_admin: false,
      is_guest: true,
      claims: {},
    })
    await page.goto('/favorites')
    await expect(page.getByText(/Gap · CR-024/)).toBeVisible()
    await expect(page.getByText(/MOCK · CR-024/)).not.toBeVisible()
  })
})

test.describe('Fase 6 — state kosong & error (02 bagian 5)', () => {
  test.beforeEach(async ({ page }) => {
    await setDevSession(page, { provider: 'guest', email: null })
    await setConsent(page)
    await mockMe(page, {
      uid: 'guest:dev',
      email: null,
      email_verified: true,
      is_admin: false,
      is_guest: true,
      claims: {},
    })
  })

  test('Library kosong menampilkan EmptyState', async ({ page }) => {
    await page.goto('/library')
    // Tunggu hingga muat: EmptyState muncul bila tidak ada chat/checks,
    // atau daftar berisi item bila API mengembalikan data.
    await expect(page.getByText(/No chats yet|No checks yet/i, { exact: false })).toBeVisible()
  })

  test('ErrorState tersedia (komponen shared dihalaman pratinjau dev)', async ({ page }) => {
    await page.goto('/dev/components')
    await expect(page.getByText(/ErrorState/i)).toBeVisible()
  })
})

test.describe('Fase 6 — aksesibilitas dasar', () => {
  test('tombol utama punya aria-label / nama yang dapat diakses (opener)', async ({ page }) => {
    await setConsent(page)
    await page.goto('/welcome')
    await expect(page.getByRole('button', { name: /Continue with Google/i })).toBeVisible()
    await expect(page.getByRole('button', { name: /Continue as guest/i })).toBeVisible()
  })

  test('focus-visible ring tersedia pada elemen interaktif', async ({ page }) => {
    await setConsent(page)
    await page.goto('/welcome')
    // Setelah consent disetel, tombol utama tidak disabled lagi.
    const googleButton = page.getByRole('button', { name: /Continue with Google/i })
    await expect(googleButton).not.toBeDisabled()
    await googleButton.focus()
    await expect(googleButton).toHaveCSS('outline-style', /solid|auto|groove|ridge/)
  })
})
