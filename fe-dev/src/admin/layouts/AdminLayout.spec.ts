import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter, type RouteRecordRaw } from 'vue-router'
import AdminLayout from './AdminLayout.vue'

const AdminChild = {
  template: '<div data-admin-child>DASHBOARD_ADMIN</div>',
}
const LoginChild = { template: '<div data-admin-login>LOGIN</div>' }

enableAutoUnmount(afterEach)

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/admin' },
  {
    path: '/admin',
    component: AdminLayout,
    children: [{ path: '', name: 'admin-dashboard', component: AdminChild, meta: { title: 'Dashboard' } }],
  },
  ...['admin-products', 'admin-csv-import', 'admin-reports', 'admin-requests'].map((name) => ({
    path: `/admin/${name}`,
    name,
    component: AdminChild,
  })),
  { path: '/admin/login', name: 'admin-login', component: LoginChild },
]

function setViewport(width: number, screenWidth = width, screenHeight = 900): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width })
  Object.defineProperty(window, 'screen', {
    configurable: true,
    value: { width: screenWidth, height: screenHeight },
  })
  window.dispatchEvent(new Event('resize'))
}

describe('AdminLayout — gerbang layar admin (01 §5)', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    setViewport(1024, 1024, 768)
  })

  it('ponsel (390) memblokir dan TIDAK me-mount child admin', async () => {
    setViewport(390, 390, 844)
    const router = createRouter({ history: createMemoryHistory(), routes })
    const wrapper = mount({ template: '<RouterView />' }, { global: { plugins: [createPinia(), router] } })

    await router.push('/admin')
    await router.isReady()
    await nextTick()

    expect(wrapper.find('[data-admin-blocked]').exists()).toBe(true)
    expect(wrapper.text()).toContain('Panel Admin hanya tersedia di iPad dan Desktop')
    expect(wrapper.find('[data-admin-child]').exists()).toBe(false)
  })

  it('setelah diperbesar ke 1440, blokir hilang dan child admin ter-mount', async () => {
    setViewport(390, 390, 844)
    const router = createRouter({ history: createMemoryHistory(), routes })
    const wrapper = mount({ template: '<RouterView />' }, { global: { plugins: [createPinia(), router] } })
    await router.push('/admin')
    await router.isReady()
    await nextTick()
    expect(wrapper.find('[data-admin-blocked]').exists()).toBe(true)

    setViewport(1440, 1440, 900)
    await nextTick()
    await nextTick()

    expect(wrapper.find('[data-admin-blocked]').exists()).toBe(false)
    expect(wrapper.find('[data-admin-child]').exists()).toBe(true)
  })

  it('tombol Keluar memanggil logout dan mengarah ke admin-login', async () => {
    setViewport(390, 390, 844)
    const router = createRouter({ history: createMemoryHistory(), routes })
    const pinia = createPinia()
    const wrapper = mount({ template: '<RouterView />' }, { global: { plugins: [pinia, router] } })
    await router.push('/admin')
    await router.isReady()
    await nextTick()

    await wrapper.find('[data-admin-blocked] button').trigger('click')
    await flushPromises()
    await flushPromises()
    await nextTick()

    expect(router.currentRoute.value.name).toBe('admin-login')
    expect(wrapper.find('[data-admin-login]').exists()).toBe(true)
  })
})
