import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import BackupPanel from './BackupPanel'

vi.mock('../api', () => ({
  api: { backupUrl: (reports: boolean) => `/api/backup/download?reports=${reports}`, readBackup: vi.fn(), restoreBackup: vi.fn() },
}))

const mockedApi = vi.mocked(api)
const file = new File(['zip'], 'backup.zip', { type: 'application/zip' })
const nothing = { added: 0, replaced: 0, kept: 0 }

beforeEach(() => {
  vi.clearAllMocks()
  mockedApi.readBackup.mockResolvedValue({
    manifest: { format: 'wildintel-publisher-backup', version: 1, app_version: '1.2.0' },
    items: [
      { kind: 'configs', id: 'default', name: 'default', here: true },
      { kind: 'publications', id: 'a', name: 'Lynx', here: false },
    ],
    missing_folders: [{ title: 'Lynx', path: '/data/lynx' }],
  })
  mockedApi.restoreBackup.mockResolvedValue({
    summary: { configs: { ...nothing, kept: 1 }, publications: { ...nothing, added: 1 }, reports: nothing },
    missing_folders: [],
  })
})

afterEach(() => vi.restoreAllMocks())

describe('BackupPanel', () => {
  it('downloads with or without the reports', async () => {
    render(<BackupPanel onRestored={vi.fn()} />)
    const link = screen.getByRole('link', { name: 'Download backup' })
    expect(link).toHaveAttribute('href', '/api/backup/download?reports=false')
    await userEvent.click(screen.getByLabelText(/include the reports/i))
    expect(link).toHaveAttribute('href', '/api/backup/download?reports=true')
  })

  it('shows what a backup holds before restoring it', async () => {
    const onRestored = vi.fn()
    render(<BackupPanel onRestored={onRestored} />)
    await userEvent.upload(screen.getByLabelText('Backup file'), file)

    expect(await screen.findByText(/1, 1 already here/)).toBeInTheDocument()
    expect(screen.getByText('Lynx: /data/lynx')).toBeInTheDocument()
    expect(mockedApi.restoreBackup).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Restore' }))
    expect(await screen.findByText('Published products: 1 added, 0 replaced, 0 left as they were.')).toBeInTheDocument()
    expect(mockedApi.restoreBackup).toHaveBeenCalledWith(file, false)
    expect(onRestored).toHaveBeenCalled()
  })

  it('replaces only once confirmed', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    render(<BackupPanel onRestored={vi.fn()} />)
    await userEvent.upload(screen.getByLabelText('Backup file'), file)
    await userEvent.click(await screen.findByLabelText('Replace what is already here too'))
    await userEvent.click(screen.getByRole('button', { name: 'Restore' }))
    expect(mockedApi.restoreBackup).not.toHaveBeenCalled()

    confirm.mockReturnValue(true)
    await userEvent.click(screen.getByRole('button', { name: 'Restore' }))
    expect(mockedApi.restoreBackup).toHaveBeenCalledWith(file, true)
  })

  it('says why a file cannot be restored', async () => {
    mockedApi.readBackup.mockRejectedValue(new Error('That file is not a backup, or it is damaged.'))
    render(<BackupPanel onRestored={vi.fn()} />)
    await userEvent.upload(screen.getByLabelText('Backup file'), file)
    expect(await screen.findByRole('alert')).toHaveTextContent('not a backup')
  })
})
