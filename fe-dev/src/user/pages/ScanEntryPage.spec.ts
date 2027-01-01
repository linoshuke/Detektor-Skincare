import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ScanEntryPage from './ScanEntryPage.vue'

async function mountAt(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/scan', component: ScanEntryPage },
      { path: '/', component: { template: '<div>home</div>' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  const wrapper = mount(ScanEntryPage, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('ScanEntryPage handoff', () => {
  it('shows camera source and OCR limits', async () => {
    const wrapper = await mountAt('/scan?source=camera')
    expect(wrapper.text()).toContain('OCR Camera selected')
    expect(wrapper.text()).toContain('8 MB')
    expect(wrapper.text()).toContain('20 MP')
    expect(wrapper.text()).toContain('10 successful uploads/day')
  })

  it('renders photo source label', async () => {
    const wrapper = await mountAt('/scan?source=photos')
    expect(wrapper.text()).toContain('Photos selected')
  })
})
