import { afterEach, expect, it, vi } from 'vitest'
import { ApiError, api } from './api'

afterEach(() => vi.unstubAllGlobals())

const failing = (status: number, body: string) => vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status })))

it('throws an ApiError with the detail as its message and the kind of the problem', async () => {
  failing(409, JSON.stringify({ type: 'https://x/errors/#already-running', title: 'It is already running', status: 409, detail: 'Wait.' }))

  const error = await api.checkVersion().catch((e: unknown) => e)

  expect(error).toBeInstanceOf(ApiError)
  expect(error).toMatchObject({ message: 'Wait.', status: 409, kind: 'already-running' })
})

it('keeps the text of an answer that is no problem', async () => {
  failing(502, 'Bad gateway')

  await expect(api.checkVersion()).rejects.toMatchObject({ message: 'Bad gateway', status: 502, kind: undefined })
})
