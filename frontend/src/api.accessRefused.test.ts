import { afterEach, describe, expect, it, vi } from 'vitest'
import { ACCESS_REFUSED } from './access'
import { api } from './api'

const refusal = (type: string) => ({
  ok: false,
  status: 401,
  text: () => Promise.resolve(JSON.stringify({ type, detail: 'No.' })),
})

describe('a page the app did not open', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  const heard = async (type: string) => {
    const listener = vi.fn()
    window.addEventListener(ACCESS_REFUSED, listener)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(refusal(type)))
    await expect(api.getSettings()).rejects.toThrow('No.')
    window.removeEventListener(ACCESS_REFUSED, listener)
    return listener.mock.calls.length
  }

  it('is told when the API refuses it', async () => {
    expect(await heard('https://example.org/errors/#not-opened-by-the-app')).toBe(1)
  })

  it('is not told for another 401, such as a refused token of a repository', async () => {
    expect(await heard('https://example.org/errors/#bad-credentials')).toBe(0)
  })
})
