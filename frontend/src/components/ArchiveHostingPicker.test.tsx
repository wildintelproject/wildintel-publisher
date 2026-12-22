import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import type { S3ArchiveResult } from '../api'
import type { S3Remote } from '../types'
import ArchiveHostingPicker from './ArchiveHostingPicker'

vi.mock('../api', () => ({ api: { s3GetConfig: vi.fn(), s3PublishArchive: vi.fn() } }))
const mockedApi = vi.mocked(api)

const remote = (id: string, name: string, bucket: string, kind: S3Remote['kind']): S3Remote => ({
  id, name, kind, endpoint_url: 'https://s3.example.org', region: 'garage', bucket, prefix: null, public_base_url: null,
  verify_ssl: true, has_access_key: true, has_secret_key: true,
})

const RESULT: S3ArchiveResult = {
  url: 'https://data.example.org/dona/1.0/camtrapdp-remote.zip', bucket: 'data', key: 'dona/1.0/camtrapdp-remote.zip',
  name: 'dona', version: '1.0', uploaded: true, already_there: false, warnings: [],
}

beforeEach(() => {
  vi.resetAllMocks()
  mockedApi.s3GetConfig.mockResolvedValue({ remotes: [remote('img', 'Images', 'public', 'images'), remote('arc', 'Archives', 'data', 'archives')] })
})

describe('ArchiveHostingPicker', () => {
  it('offers only the remotes that hold archives, and the only one is already chosen', async () => {
    render(<ArchiveHostingPicker inputDir="/p" onHosted={vi.fn()} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    expect(screen.queryByRole('option', { name: /Images/ })).not.toBeInTheDocument()
  })

  it('points to the settings when there is no remote for archives', async () => {
    mockedApi.s3GetConfig.mockResolvedValue({ remotes: [remote('img', 'Images', 'public', 'images')] })
    render(<ArchiveHostingPicker inputDir="/p" onHosted={vi.fn()} />)
    expect(await screen.findByText(/add an S3 remote that holds/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Host the archive/ })).not.toBeInTheDocument()
  })

  it('checks without uploading, and says when that version is there already', async () => {
    mockedApi.s3PublishArchive.mockResolvedValue({ ...RESULT, uploaded: false, already_there: true })
    const onHosted = vi.fn()
    render(<ArchiveHostingPicker inputDir="/p" onHosted={onHosted} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    await userEvent.click(screen.getByRole('button', { name: 'Check' }))
    expect(await screen.findByText(/already there: raise the version/i)).toBeInTheDocument()
    expect(mockedApi.s3PublishArchive).toHaveBeenCalledWith('/p', 'arc', true)
    expect(onHosted).not.toHaveBeenCalled()
  })

  it('hosts the archive and gives back the address', async () => {
    mockedApi.s3PublishArchive.mockResolvedValue(RESULT)
    const onHosted = vi.fn()
    render(<ArchiveHostingPicker inputDir="/p" onHosted={onHosted} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    await userEvent.click(screen.getByRole('button', { name: 'Host the archive' }))
    expect(await screen.findByText(RESULT.url)).toBeInTheDocument()
    expect(mockedApi.s3PublishArchive).toHaveBeenCalledWith('/p', 'arc', false)
    expect(onHosted).toHaveBeenCalledWith(RESULT.url)
  })

  it('uploads nothing in a simulation, and still gives the address it would have', async () => {
    mockedApi.s3PublishArchive.mockResolvedValue({ ...RESULT, uploaded: false })
    const onHosted = vi.fn()
    render(<ArchiveHostingPicker inputDir="/p" dryRun onHosted={onHosted} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    await userEvent.click(screen.getByRole('button', { name: 'Use this address' }))
    expect(await screen.findByText(RESULT.url)).toBeInTheDocument()
    expect(document.body).toHaveTextContent('Would be hosted at')
    expect(mockedApi.s3PublishArchive).toHaveBeenCalledWith('/p', 'arc', true)
    expect(onHosted).toHaveBeenCalledWith(RESULT.url)
  })

  it('shows why it was refused and gives no address', async () => {
    mockedApi.s3PublishArchive.mockRejectedValue(new Error('The archive would be refused or emptied by GBIF, so it is not hosted:\n- 3 public media do not have an http(s) address'))
    const onHosted = vi.fn()
    render(<ArchiveHostingPicker inputDir="/p" onHosted={onHosted} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    await userEvent.click(screen.getByRole('button', { name: 'Host the archive' }))
    expect(await screen.findByText(/refused or emptied by GBIF/)).toBeInTheDocument()
    expect(onHosted).not.toHaveBeenCalled()
  })

  it('lets the user choose another address after hosting', async () => {
    mockedApi.s3PublishArchive.mockResolvedValue(RESULT)
    const onHosted = vi.fn()
    render(<ArchiveHostingPicker inputDir="/p" onHosted={onHosted} />)
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('arc'))
    await userEvent.click(screen.getByRole('button', { name: 'Host the archive' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Choose another address' }))
    expect(onHosted).toHaveBeenLastCalledWith(null)
    expect(screen.getByRole('button', { name: 'Host the archive' })).toBeInTheDocument()
  })
})
