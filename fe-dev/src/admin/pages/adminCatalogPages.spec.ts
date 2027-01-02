import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import type { Component } from 'vue'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

const envState = vi.hoisted(() => ({ enabled: false }))

vi.mock('@/shared/lib/env', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/shared/lib/env')>()
  return {
    ...actual,
    isMockEnabled: (feature: string) =>
      envState.enabled && feature === 'admin_catalog',
    useMockData: envState.enabled,
    environmentNotice: envState.enabled
      ? 'DEMO · sebagian fitur memakai mock (CR-024)'
      : null,
  }
})

import { resetAdminCatalogMock, useAdminCatalogMock } from '../services/adminCatalogMock'
import AdminProductsPage from './AdminProductsPage.vue'
import AdminCsvImportPage from './AdminCsvImportPage.vue'
import AdminReportsPage from './AdminReportsPage.vue'
import AdminRequestsPage from './AdminRequestsPage.vue'

const routes = [
  { path: '/admin', name: 'admin-dashboard', component: { template: '<div />' } },
  { path: '/admin/products', name: 'admin-products', component: { template: '<div />' } },
  { path: '/admin/csv', name: 'admin-csv-import', component: { template: '<div />' } },
  { path: '/admin/reports', name: 'admin-reports', component: { template: '<div />' } },
  { path: '/admin/requests', name: 'admin-requests', component: { template: '<div />' } },
  { path: '/:pathMatch(.*)*', redirect: '/admin' },
]

function mountPage(component: Component, props: Record<string, unknown> = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes })
  return mount(component, {
    props,
    attachTo: document.body,
    global: { plugins: [createPinia(), router] },
  })
}

beforeEach(() => {
  localStorage.clear()
  envState.enabled = false
  resetAdminCatalogMock()
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1440 })
  Object.defineProperty(window, 'screen', {
    configurable: true,
    value: { width: 1440, height: 900 },
  })
  window.dispatchEvent(new Event('resize'))
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('halaman katalog admin (5c–5g, CR-024)', () => {
  it('mock nonaktif → seluruh halaman menampilkan Gap · CR-024 tanpa data palsu', () => {
    for (const component of [
      AdminProductsPage,
      AdminCsvImportPage,
      AdminReportsPage,
      AdminRequestsPage,
    ]) {
      const wrapper = mountPage(component)
      expect(wrapper.text()).toContain('Gap · CR-024')
      expect(wrapper.text()).toMatch(/backend aktif tidak/i)
      wrapper.unmount()
    }
  })

  it('produk: badge MOCK · CR-024 + tabel data seed + filter search', () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const wrapper = mountPage(AdminProductsPage)
    expect(wrapper.text()).toContain('MOCK · CR-024')
    expect(wrapper.text()).toContain('Hydrating Gentle Cleanser')
    expect(wrapper.find('[data-flag="fragrance/perfuming"]').exists()).toBe(true)
    wrapper.unmount()

    const filtered = mountPage(AdminProductsPage, { search: 'Sunscreen' })
    expect(filtered.text()).toContain('Daily Mineral Sunscreen SPF 30')
    expect(filtered.text()).not.toContain('Hydrating Gentle Cleanser')
    filtered.unmount()
  })

  it('CSV: validasi baris lalu impor baris valid ke mock lokal', async () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const before = useAdminCatalogMock().value.products.length
    const wrapper = mountPage(AdminCsvImportPage)
    expect(wrapper.text()).toContain('MOCK · CR-024')

    await wrapper.find('#csv-text').setValue(
      'Cream Baru,AReal Lab,NA18231200055\n,AReal Lab,',
    )
    expect(wrapper.text()).toContain('Total 2')
    expect(wrapper.text()).toContain('Valid 1')
    expect(wrapper.text()).toContain('Perlu diperbaiki 1')

    const importButton = wrapper
      .findAll('button')
      .find((b) => b.text().includes('Impor baris valid'))
    expect(importButton).toBeDefined()
    await importButton!.trigger('click')

    expect(useAdminCatalogMock().value.products.length).toBe(before + 1)
    expect(useAdminCatalogMock().value.imports[0]?.validRows).toBe(1)
    wrapper.unmount()
  })

  it('laporan sistem: simpan status Diproses dan catatan', async () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const wrapper = mountPage(AdminReportsPage)
    expect(wrapper.text()).toContain('MOCK · CR-024')

    await wrapper.find('#report-status').setValue('Diproses')
    await wrapper.find('#report-note').setValue('Menunggu konfirmasi tim')
    const save = wrapper.findAll('button').find((b) => b.text().includes('Simpan perubahan'))
    await save!.trigger('click')

    const updated = useAdminCatalogMock().value.reports.find((r) => r.id === 'rpt-1')
    expect(updated?.status).toBe('Diproses')
    expect(updated?.note).toBe('Menunggu konfirmasi tim')
    wrapper.unmount()
  })

  it('permintaan produk: Baru → Diproses, tolak tanpa alasan gagal, dengan alasan berhasil', async () => {
    envState.enabled = true
    resetAdminCatalogMock()
    const wrapper = mountPage(AdminRequestsPage)
    expect(wrapper.text()).toContain('MOCK · CR-024')

    // Status Baru belum menampilkan aksi Tambah/Tolak (02 §4.4)
    expect(wrapper.findAll('button').some((b) => b.text().trim() === 'Tolak')).toBe(false)
    const process = wrapper.findAll('button').find((b) => b.text().trim() === 'Diproses')
    await process!.trigger('click')
    expect(useAdminCatalogMock().value.requests.find((r) => r.id === 'req-1')?.status).toBe(
      'Diproses',
    )

    const reject = wrapper.findAll('button').find((b) => b.text().trim() === 'Tolak')
    await reject!.trigger('click')
    expect(wrapper.text()).toMatch(/Alasan penolakan wajib diisi/)

    await wrapper.find('#request-reject-reason').setValue('Nomor BPOM tidak ditemukan')
    await reject!.trigger('click')
    const updated = useAdminCatalogMock().value.requests.find((r) => r.id === 'req-1')
    expect(updated?.status).toBe('Ditolak')
    expect(updated?.decisionReason).toBe('Nomor BPOM tidak ditemukan')
    wrapper.unmount()
  })
})
