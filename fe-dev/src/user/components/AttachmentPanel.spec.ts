import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AttachmentPanel from './AttachmentPanel.vue'

function setInputFiles(input: HTMLInputElement, files: File[]): void {
  Object.defineProperty(input, 'files', {
    configurable: true,
    value: files,
  })
}

describe('AttachmentPanel', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'createImageBitmap',
      vi.fn(async () => ({ width: 100, height: 100, close: vi.fn() })),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders Photos, OCR Camera, and three check actions', () => {
    const wrapper = mount(AttachmentPanel)
    const text = wrapper.text()
    expect(text).toContain('Photos')
    expect(text).toContain('OCR Camera')
    expect(text).toContain('PAO Shelf Life')
    expect(text).toContain('BPJPH & BPOM Check')
    expect(text).toContain('Ingredients Check')
  })

  it('emits a prompt when a quick check action is chosen', async () => {
    const wrapper = mount(AttachmentPanel)
    const button = wrapper
      .findAll('button')
      .find((candidate) => candidate.text().includes('Ingredients Check'))
    expect(button).toBeTruthy()
    await button!.trigger('click')
    expect(wrapper.emitted('action')?.[0]).toEqual([
      'ingredients',
      'Check this ingredient list for the key ingredients and flags.',
    ])
  })

  it('emits camera action', async () => {
    const wrapper = mount(AttachmentPanel)
    const button = wrapper
      .findAll('button')
      .find((candidate) => candidate.text().includes('OCR Camera'))
    await button!.trigger('click')
    expect(wrapper.emitted('camera')).toHaveLength(1)
  })

  it('rejects unsupported image types before reading dimensions', async () => {
    const wrapper = mount(AttachmentPanel)
    const input = wrapper.find('input[type="file"]')
    setInputFiles(input.element as HTMLInputElement, [new File(['x'], 'moving.gif', { type: 'image/gif' })])
    await input.trigger('change')
    expect(wrapper.emitted('file-invalid')?.[0]?.[0]).toMatch(/JPEG, PNG, or WEBP/)
    expect(wrapper.emitted('file-selected')).toBeUndefined()
  })

  it('validates a supported image and emits it with dimensions', async () => {
    const wrapper = mount(AttachmentPanel)
    const input = wrapper.find('input[type="file"]')
    setInputFiles(input.element as HTMLInputElement, [new File(['x'], 'label.png', { type: 'image/png' })])
    await input.trigger('change')
    await flushPromises()

    const selected = wrapper.emitted('file-selected')?.[0]?.[0] as
      | { file: File; dimensions: { width: number; height: number } }
      | undefined
    expect(selected?.file.name).toBe('label.png')
    expect(selected?.dimensions).toEqual({ width: 100, height: 100 })
  })

  it('blocks selection when daily OCR quota is exhausted', async () => {
    const wrapper = mount(AttachmentPanel, {
      props: {
        quota: { limit: 10, used: 10, remaining: 0, reset_at: '2027-01-01T17:00:00Z' },
      },
    })
    const input = wrapper.find('input[type="file"]')
    setInputFiles(input.element as HTMLInputElement, [new File(['x'], 'label.webp', { type: 'image/webp' })])
    await input.trigger('change')
    await flushPromises()

    expect(wrapper.emitted('file-selected')).toBeUndefined()
    expect(wrapper.emitted('file-invalid')?.[0]?.[0]).toMatch(/10 image uploads/)
  })
})
