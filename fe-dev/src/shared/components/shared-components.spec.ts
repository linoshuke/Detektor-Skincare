import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import Button from '@/shared/ui/button/Button.vue'
import Checkbox from '@/shared/ui/checkbox/Checkbox.vue'
import StatusBadge from './StatusBadge.vue'
import FlagChip from './FlagChip.vue'
import Avatar from './Avatar.vue'
import EmptyState from './EmptyState.vue'
import ErrorState from './ErrorState.vue'

describe('StatusBadge', () => {
  it('menampilkan label verified + data atribut', () => {
    const w = mount(StatusBadge, { props: { kind: 'halal', status: 'verified' } })
    expect(w.text()).toContain('Verified')
    expect(w.attributes('data-status')).toBe('verified')
  })

  it('kelompok unknown/not_found/needs_review = Unverified (EN) / Belum terverifikasi (ID)', () => {
    for (const status of ['unknown', 'not_found', 'needs_review']) {
      const en = mount(StatusBadge, { props: { kind: 'bpom', status, locale: 'en' } })
      expect(en.text()).toContain('Unverified')
      const id = mount(StatusBadge, { props: { kind: 'halal', status, locale: 'id' } })
      expect(id.text()).toContain('Belum terverifikasi')
    }
  })

  it('cert_expired memakai nada danger; status tak dikenal netral', () => {
    const expired = mount(StatusBadge, { props: { kind: 'halal', status: 'cert_expired' } })
    expect(expired.classes()).toContain('bg-danger-soft')
    const weird = mount(StatusBadge, { props: { kind: 'halal', status: 'haram' } })
    expect(weird.text()).toContain('haram')
    expect(weird.classes()).toContain('bg-neutral-soft')
  })
})

describe('FlagChip', () => {
  it('merender label + severity high untuk formaldehyde', () => {
    const w = mount(FlagChip, { props: { flag: 'formaldehyde_releaser_check' } })
    expect(w.text()).toContain('Formaldehyde releaser')
    expect(w.attributes('data-severity')).toBe('high')
  })

  it('flag kondisional = caution; flag asing = neutral', () => {
    const caution = mount(FlagChip, { props: { flag: 'fungal-acne' } })
    expect(caution.attributes('data-severity')).toBe('caution')
    const neutral = mount(FlagChip, { props: { flag: 'brand_new_flag' } })
    expect(neutral.attributes('data-severity')).toBe('neutral')
  })
})

describe('Button', () => {
  it('memanggil listener klik; loading menonaktifkan', async () => {
    const onClick = vi.fn()
    const w = mount(Button, { props: { onClick }, slots: { default: 'Klik' } })
    await w.find('button').trigger('click')
    expect(onClick).toHaveBeenCalledTimes(1)

    const loading = mount(Button, { props: { loading: true }, slots: { default: 'Simpan' } })
    expect(loading.find('button').attributes('disabled')).toBeDefined()
    expect(loading.find('[aria-busy="true"]').exists()).toBe(true)
  })
})

describe('Checkbox', () => {
  it('merender role checkbox dan memancarkan update:modelValue saat diklik', async () => {
    const w = mount(Checkbox, { props: { modelValue: false, id: 'cb' } })
    const root = w.find('button[role="checkbox"]')
    expect(root.attributes('aria-checked')).toBe('false')
    await root.trigger('click')
    // Regresi Fase 6: reka-ui v2.13 CheckboxRoot memancarkan `update:modelValue`,
    // bukan `update:checked`; v-model consent harus benar-benar berubah.
    expect(w.emitted('update:modelValue')).toEqual([[true]])
    await w.setProps({ modelValue: true })
    expect(root.attributes('aria-checked')).toBe('true')
    await root.trigger('click')
    expect(w.emitted('update:modelValue')).toEqual([[true], [false]])
  })
})

describe('Avatar', () => {
  it('inisial dari nama', () => {
    const w = mount(Avatar, { props: { name: 'Nadia Putri' } })
    expect(w.text()).toContain('NP')
  })
})

describe('EmptyState', () => {
  it('judul, deskripsi, dan slot aksi', () => {
    const w = mount(EmptyState, {
      props: { title: 'Kosong', description: 'Belum ada data' },
      slots: { action: '<button>Simpan</button>' },
    })
    expect(w.text()).toContain('Kosong')
    expect(w.text()).toContain('Belum ada data')
    expect(w.find('button').text()).toBe('Simpan')
  })
})

describe('ErrorState', () => {
  it('memancarkan retry dan menampilkan request id', async () => {
    const w = mount(ErrorState, {
      props: { message: 'Gagal', requestId: 'req-123' },
    })
    expect(w.text()).toContain('req-123')
    await w.find('button').trigger('click')
    expect(w.emitted('retry')).toHaveLength(1)
  })
})
