import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import FlagPicker from './FlagPicker.vue'

afterEach(() => {
  document.body.innerHTML = ''
})

describe('FlagPicker — flag string backend + alasan/sumber wajib (02 §4.5)', () => {
  it('menolak flag high/caution tanpa alasan dan sumber', async () => {
    const wrapper = mount(FlagPicker, {
      props: { modelValue: [], ingredients: ['Aqua', 'Parfum'] },
      attachTo: document.body,
    })

    await wrapper.find('#flag-ingredient').setValue('Parfum')
    await wrapper.find('#flag-option').setValue('fragrance/perfuming')
    await wrapper.findAll('button').find((b) => b.text().includes('Pasang flag'))!.trigger('click')

    expect(wrapper.find('[role="alert"]').text()).toMatch(/Alasan dan sumber wajib/)
    expect(wrapper.emitted('update:modelValue')).toBeUndefined()
  })

  it('memancarkan assignment setelah alasan & sumber diisi', async () => {
    const wrapper = mount(FlagPicker, {
      props: { modelValue: [], ingredients: ['Aqua', 'Parfum'] },
      attachTo: document.body,
    })

    await wrapper.find('#flag-ingredient').setValue('Parfum')
    await wrapper.find('#flag-option').setValue('fragrance/perfuming')
    await wrapper.find('#flag-reason').setValue('Mengandung pewangi')
    await wrapper.find('#flag-source').setValue('ingredient_families.json')
    await wrapper.findAll('button').find((b) => b.text().includes('Pasang flag'))!.trigger('click')

    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual([
      [
        {
          ingredient: 'Parfum',
          flag: 'fragrance/perfuming',
          reason: 'Mengandung pewangi',
          source: 'ingredient_families.json',
        },
      ],
    ])
  })

  it('menampilkan flag yang sudah terpasang dengan severity turunan UI', () => {
    const wrapper = mount(FlagPicker, {
      props: {
        modelValue: [
          {
            ingredient: 'Parfum',
            flag: 'fragrance/perfuming',
            reason: 'Pewangi',
            source: 'families.json',
          },
        ],
        ingredients: ['Parfum'],
      },
      attachTo: document.body,
    })
    expect(wrapper.find('[data-flag="fragrance/perfuming"]').exists()).toBe(true)
    expect(wrapper.find('[data-severity="caution"]').exists()).toBe(true)
  })
})
