import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import type { PublicationRecord } from '../types'
import PublishedPage from './PublishedPage'

vi.mock('../api', () => ({ api: { publications: vi.fn(), addPublished: vi.fn(), forgetPublication: vi.fn() } }))

const mockedApi = vi.mocked(api)

const record: PublicationRecord = {
  id: 'b'.repeat(32), product_type: 'yolo', title: 'Birds', sandbox: true,
  source: { kind: 'local', params: { path: '/data/birds' } }, changes: {}, options: {},
  versions: [
    { version: '1.0', published_at: '2026-11-01T10:00:00Z', counts: {}, targets: [] },
    { version: '2.0', published_at: '2026-12-01T10:00:00Z', counts: { 'train images': 1200 }, targets: [
      { repo: 'zenodo', url: 'https://sandbox.zenodo.org/records/5', doi: '10.5281/zenodo.5' },
    ] },
  ],
  created_at: '2026-11-01T10:00:00Z', updated_at: '2026-12-01T10:00:00Z',
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedApi.publications.mockResolvedValue([record])
  mockedApi.forgetPublication.mockResolvedValue({ ok: true })
})

afterEach(() => vi.restoreAllMocks())

const show = (onNewVersion = vi.fn()) => render(<PublishedPage onNewVersion={onNewVersion} onClose={vi.fn()} />)

describe('PublishedPage', () => {
  it('shows each product with where it came from and where it was published', async () => {
    show()
    expect(await screen.findByRole('article', { name: 'Birds' })).toHaveTextContent('Sandbox')
    expect(screen.getByText('Folder /data/birds')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Zenodo' })).toHaveAttribute('href', 'https://sandbox.zenodo.org/records/5')
    expect(screen.getByText(/1,200 train images/)).toBeInTheDocument()
    expect(screen.getByText('Earlier versions (1)')).toBeInTheDocument()
  })

  it('starts a new version from a record', async () => {
    const onNewVersion = vi.fn()
    show(onNewVersion)
    await userEvent.click(await screen.findByRole('button', { name: 'Publish a new version' }))
    expect(onNewVersion).toHaveBeenCalledWith(record)
  })

  it('removes a record only once confirmed', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    show()
    const remove = await screen.findByRole('button', { name: 'Remove from the list' })
    await userEvent.click(remove)
    expect(mockedApi.forgetPublication).not.toHaveBeenCalled()

    confirm.mockReturnValue(true)
    await userEvent.click(remove)
    await waitFor(() => expect(screen.queryByRole('article')).not.toBeInTheDocument())
    expect(mockedApi.forgetPublication).toHaveBeenCalledWith(record.id)
  })

  it('adds something published before, or says why it could not', async () => {
    mockedApi.publications.mockResolvedValue([])
    mockedApi.addPublished.mockRejectedValueOnce(new Error('No such record.')).mockResolvedValue(record)
    show()
    await userEvent.click(await screen.findByText('Add something published before'))
    await userEvent.type(screen.getByLabelText('DOI, address or identifier'), ' 10.5281/zenodo.5 ')
    await userEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No such record.')

    await userEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(await screen.findByRole('article', { name: 'Birds' })).toBeInTheDocument()
    expect(mockedApi.addPublished).toHaveBeenLastCalledWith('camtrapdp', 'zenodo', '10.5281/zenodo.5')
  })

  it('offers to repeat only what has its recipe', async () => {
    const onRepeat = vi.fn()
    mockedApi.publications.mockResolvedValue([record, { ...record, id: 'c', title: 'Again', recipe: { repos: [{}] } }])
    render(<PublishedPage onNewVersion={vi.fn()} onRepeat={onRepeat} onClose={vi.fn()} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Repeat' }))
    expect(onRepeat).toHaveBeenCalledWith(expect.objectContaining({ title: 'Again' }))
  })
})
