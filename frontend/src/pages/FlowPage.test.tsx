import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import type { Flow, FlowStep, PublicationRecord } from '../types'
import FlowPage from './FlowPage'

vi.mock('../api', () => ({
  api: {
    openFlow: vi.fn(), getFlow: vi.fn(), confirmFlow: vi.fn(), cancelFlow: vi.fn(), publishAllStatus: vi.fn(),
    reportUrl: (id: string, format: string) => `/api/reports/${id}/download?format=${format}`,
  },
}))

const mockedApi = vi.mocked(api)
const record = { id: 'r1', title: 'Birds', product_type: 'yolo' } as PublicationRecord
const done: FlowStep = { status: 'ok', message: 'Done.' }

const ready: Flow = {
  flow_id: 'f1', record_id: 'r1', title: 'Birds', path: '/data/birds', version: '2.0', previous_version: '1.0', resolved: {},
  running: false, ready: true, targets: [{ repo: 'zenodo', environment: 'sandbox' }], needs_token: [], comparison: null,
  steps: { source: done, checks: done, previous: done, metadata: done, destinations: done },
}

const show = () => render(<FlowPage record={record} onClose={vi.fn()} onAssistant={vi.fn()} />)

/** What the flow is once its preparation stops. */
function prepared(flow: Flow) {
  mockedApi.openFlow.mockResolvedValue({ ...flow, running: true })
  mockedApi.getFlow.mockResolvedValue(flow)
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedApi.cancelFlow.mockResolvedValue({ ok: true })
  prepared(ready)
})

describe('FlowPage', () => {
  it('publishes only once confirmed, and shows each step of the publication', async () => {
    mockedApi.confirmFlow.mockResolvedValue({ task_id: 'f1' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false, record_id: 'r1',
      repos: { zenodo: { status: 'done', stage: 'done', error: null, repo_url: 'https://sandbox.zenodo.org/records/2' } },
    } as never)
    show()
    const publish = await screen.findByRole('button', { name: 'Publish version 2.0' }, { timeout: 3000 })
    expect(mockedApi.confirmFlow).not.toHaveBeenCalled()

    await userEvent.click(publish)
    expect(mockedApi.confirmFlow).toHaveBeenCalledWith('f1', {}, false)
    expect(await screen.findByRole('listitem', { name: 'Upload to Zenodo: Done' })).toBeInTheDocument()
    expect(screen.getByRole('listitem', { name: 'Record: Done' })).toBeInTheDocument()
    expect(screen.getByText('Version 2.0 published.')).toBeInTheDocument()
  })

  it('asks for the token that is not saved', async () => {
    prepared({ ...ready, needs_token: ['zenodo'] })
    mockedApi.confirmFlow.mockResolvedValue({ task_id: 'f1' })
    mockedApi.publishAllStatus.mockResolvedValue({ status: 'running', error: null, dry_run: false, repos: {} } as never)
    show()
    const publish = await screen.findByRole('button', { name: 'Publish version 2.0' }, { timeout: 3000 })
    expect(publish).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Zenodo token'), 'abc')
    await userEvent.click(publish)
    expect(mockedApi.confirmFlow).toHaveBeenCalledWith('f1', { zenodo: 'abc' }, false)
  })

  it('stops on a conflict until the user chooses', async () => {
    prepared({
      ...ready, ready: false,
      steps: {
        ...ready.steps,
        metadata: { status: 'waiting', message: 'Choose.', conflicts: [{ field: 'title', yours: 'Mine', theirs: 'Theirs', was: 'Old' }] },
      },
    })
    show()
    await userEvent.click(await screen.findByRole('button', { name: 'Use the source’s' }, { timeout: 3000 }))
    expect(mockedApi.openFlow).toHaveBeenLastCalledWith('r1', { flow_id: 'f1', path: '/data/birds', resolved: { title: 'source' } })
    expect(screen.queryByRole('button', { name: /publish version/i })).not.toBeInTheDocument()
  })

  it('lets another folder be given when the recorded one fails', async () => {
    prepared({ ...ready, ready: false, steps: { ...ready.steps, source: { status: 'failed', message: 'Not there.' } } })
    show()
    const folder = await screen.findByLabelText('Folder, zip file or URL', {}, { timeout: 3000 })
    await userEvent.clear(folder)
    await userEvent.type(folder, '/data/moved')
    await userEvent.click(screen.getByRole('button', { name: 'Read this one' }))
    expect(mockedApi.openFlow).toHaveBeenLastCalledWith('r1', expect.objectContaining({ path: '/data/moved', flow_id: 'f1' }))
  })

  it('forgets what was prepared when closed without publishing', async () => {
    const onClose = vi.fn()
    render(<FlowPage record={record} onClose={onClose} onAssistant={vi.fn()} />)
    await screen.findByRole('button', { name: 'Publish version 2.0' }, { timeout: 3000 })
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(mockedApi.cancelFlow).toHaveBeenCalledWith('f1')
    expect(onClose).toHaveBeenCalled()
  })

  it('says why a record cannot be repeated', async () => {
    mockedApi.openFlow.mockRejectedValue(new Error('Publish once with the assistant.'))
    show()
    expect(await screen.findByRole('alert')).toHaveTextContent('Publish once with the assistant.')
  })
})
