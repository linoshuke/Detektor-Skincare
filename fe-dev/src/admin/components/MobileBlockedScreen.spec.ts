import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import MobileBlockedScreen from './MobileBlockedScreen.vue'

describe('MobileBlockedScreen (01 §5)', () => {
  it('menampilkan pesan blokir dan tombol Keluar', () => {
    const wrapper = mount(MobileBlockedScreen)
    expect(wrapper.text()).toContain('Panel Admin hanya tersedia di iPad dan Desktop')
    expect(wrapper.find('[data-admin-blocked]').exists()).toBe(true)
    expect(wrapper.find('button').text()).toContain('Keluar')
  })

  it('memancarkan event exit saat tombol Keluar diklik', async () => {
    const wrapper = mount(MobileBlockedScreen)
    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('exit')).toHaveLength(1)
  })
})
