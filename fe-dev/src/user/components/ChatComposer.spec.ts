import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ChatComposer from './ChatComposer.vue'

describe('ChatComposer', () => {
  it('renders placeholder, attachment action, and disabled send for empty input', () => {
    const wrapper = mount(ChatComposer, { props: { modelValue: '' } })
    expect(wrapper.find('textarea').attributes('placeholder')).toBe(
      'Ask about an ingredient...',
    )
    expect(wrapper.find('button[aria-label="Add attachment"]').exists()).toBe(true)
    expect(wrapper.find('button[aria-label="Send message"]').attributes('disabled')).toBeDefined()
  })

  it('emits submit with the current value', async () => {
    const wrapper = mount(ChatComposer, { props: { modelValue: 'Check niacinamide' } })
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')?.[0]).toEqual(['Check niacinamide'])
  })

  it('submits on Enter but not Shift+Enter', async () => {
    const wrapper = mount(ChatComposer, { props: { modelValue: 'Retinol?' } })
    const textarea = wrapper.find('textarea')

    await textarea.trigger('keydown', { key: 'Enter', shiftKey: true })
    expect(wrapper.emitted('submit')).toBeUndefined()

    await textarea.trigger('keydown', { key: 'Enter', shiftKey: false })
    expect(wrapper.emitted('submit')?.[0]).toEqual(['Retinol?'])
  })

  it('disables controls while sending and shows busy send label', () => {
    const wrapper = mount(ChatComposer, {
      props: { modelValue: 'Hello', sending: true },
    })
    expect(wrapper.find('button[aria-label="Sending message"]').exists()).toBe(true)
    expect(wrapper.find('textarea').attributes('disabled')).toBeDefined()
  })
})
