import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  AUTH_LOGOUT_STORAGE_KEY,
  onRemoteLogout,
  publishLogout,
} from './crossTab'

describe('sinkron logout antar-tab (CR-017)', () => {
  afterEach(() => {
    localStorage.clear()
  })

  it('publishLogout menulis timestamp ke localStorage', () => {
    publishLogout(12345)
    expect(localStorage.getItem(AUTH_LOGOUT_STORAGE_KEY)).toBe('12345')
  })

  it('onRemoteLogout hanya bereaksi pada key logout dari tab lain', () => {
    const callback = vi.fn()
    const unsubscribe = onRemoteLogout(callback)

    window.dispatchEvent(
      new StorageEvent('storage', {
        key: AUTH_LOGOUT_STORAGE_KEY,
        newValue: '1700000000000',
      }),
    )
    expect(callback).toHaveBeenCalledTimes(1)

    window.dispatchEvent(
      new StorageEvent('storage', { key: 'unrelated-key', newValue: 'x' }),
    )
    expect(callback).toHaveBeenCalledTimes(1)

    unsubscribe()
    window.dispatchEvent(
      new StorageEvent('storage', {
        key: AUTH_LOGOUT_STORAGE_KEY,
        newValue: '1700000000001',
      }),
    )
    expect(callback).toHaveBeenCalledTimes(1)
  })
})
