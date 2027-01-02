import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import OcrCorrectionForm from './OcrCorrectionForm.vue'
import type { OcrScan } from '../services/ocr'

const scan = {
  id: 'scan-1',
  check_id: null,
  media_type: 'image/jpeg',
  sha256: 'hash',
  ocr_text: 'raw text',
  extracted: {
    brand: 'Wardah',
    product_name: 'Aqua Fresh',
    bpom_number: 'NA123',
    expiry: '2027-01',
    pao_months: 12,
    ingredients_text: 'Aqua, Niacinamide',
  },
  corrections: {},
  image: { width: 100, height: 100, original_bytes: 1, stored_bytes: 1 },
  quota: { limit: 10, used: 0, remaining: 10, reset_at: '' },
  created_at: null,
  updated_at: null,
} as OcrScan

describe('OcrCorrectionForm', () => {
  it('mengisi field dari OCR dan submit koreksi yang sudah dinormalisasi', async () => {
    const wrapper = mount(OcrCorrectionForm, { props: { scan } })
    expect((wrapper.findAll('input')[0].element as HTMLInputElement).value).toBe('Wardah')
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toContain('Niacinamide')

    await wrapper.findAll('input')[4].setValue('24')
    await wrapper.find('form').trigger('submit.prevent')

    const submitted = wrapper.emitted('submit')?.[0]?.[0]
    expect(submitted).toMatchObject({
      brand: 'Wardah',
      product_name: 'Aqua Fresh',
      bpom_number: 'NA123',
      pao_months: 24,
    })
  })

  it('menolak PAO di luar 1..36', async () => {
    const wrapper = mount(OcrCorrectionForm, { props: { scan } })
    await wrapper.findAll('input')[4].setValue('99')
    await wrapper.find('form').trigger('submit.prevent')
    expect(wrapper.emitted('submit')).toBeUndefined()
    expect(wrapper.text()).toContain('1 to 36')
  })
})
