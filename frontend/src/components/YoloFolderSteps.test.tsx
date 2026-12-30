import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import YoloFolderSteps from './YoloFolderSteps'

vi.mock('../api', () => ({
  api: {
    yoloStructureCheck: vi.fn(), yoloResolveLocalSource: vi.fn(), generateProductMetadata: vi.fn(),
    yoloDeepChecks: vi.fn(), yoloRemoveGps: vi.fn(), fsPickDirectory: vi.fn(), fsPickZip: vi.fn(), fsBrowse: vi.fn(),
    reportUrl: (id: string, format: string) => `/api/reports/${id}/download?format=${format}`,
  },
}))
const mockedApi = vi.mocked(api)

const OK = [
  { check: 'data_yaml', label: 'data.yaml found and readable', ok: true, message: 'data.yaml found and valid YAML.' },
  { check: 'classes', label: 'nc matches the declared classes', ok: true, message: 'nc is 2 and 2 classes are declared.' },
]
const result = (over = {}) => ({
  check: 'image_labels', label: 'Every image has a label file', ok: true, message: 'All 3 images have a label file.',
  total: 0, failures: [], truncated: false, failure_message: 'No label file.', ...over,
})

function renderSteps(props = {}) {
  const handlers = { onSelectionChange: vi.fn(), onContinue: vi.fn(), onBack: vi.fn() }
  render(<YoloFolderSteps {...handlers} {...props} />)
  return handlers
}

async function readFolder(path = '/data/yolo') {
  mockedApi.fsPickDirectory.mockResolvedValue({ path })
  await userEvent.click(screen.getByRole('button', { name: 'Select folder' }))
}

beforeEach(() => {
  vi.resetAllMocks()
  mockedApi.yoloStructureCheck.mockResolvedValue({ ok: true, checks: OK })
  mockedApi.yoloResolveLocalSource.mockResolvedValue({ status: 'valid', workingDir: '/work', sourceDir: '/data/yolo', taskId: 't1', error: null })
  mockedApi.generateProductMetadata.mockResolvedValue({ title: 'My dataset', authors: [] })
  mockedApi.yoloDeepChecks.mockResolvedValue({ results: [result()], report_id: 'r1' })
  mockedApi.yoloRemoveGps.mockImplementation(async (_dir, remove) => ({ remove: remove ?? false }))
})

describe('YoloFolderSteps', () => {
  it('says the original folder is never modified', () => {
    renderSteps()
    expect(screen.getByText(/original folder is never modified/i)).toBeInTheDocument()
  })

  it('reads the structure, lists every requirement and hands over the working copy', async () => {
    const { onSelectionChange } = renderSteps()
    await readFolder()

    expect(await screen.findByText('The YOLO structure was read correctly')).toBeInTheDocument()
    expect(screen.getByText('nc is 2 and 2 classes are declared.')).toBeInTheDocument()
    expect(mockedApi.yoloResolveLocalSource).toHaveBeenCalledWith('/data/yolo', undefined)
    expect(mockedApi.yoloStructureCheck).toHaveBeenCalledWith('/work') // the dataset as it will be read, not the folder as it is
    expect(mockedApi.yoloStructureCheck).not.toHaveBeenCalledWith('/data/yolo')
    await waitFor(() => expect(onSelectionChange).toHaveBeenLastCalledWith({ path: '/work', sourcePath: '/data/yolo', sessionTaskId: 't1' }))
  })

  it('shows what is wrong and does not go on when the structure has problems', async () => {
    mockedApi.yoloStructureCheck.mockResolvedValue({
      ok: false, checks: [{ ...OK[1], ok: false, message: 'nc is 5 but names lists 2 classes.' }],
    })
    renderSteps()
    await readFolder()

    expect(await screen.findByText('The YOLO structure has problems')).toBeInTheDocument()
    expect(screen.getByText('nc is 5 but names lists 2 classes.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue to the checks' })).toBeDisabled()
    expect(mockedApi.yoloResolveLocalSource).toHaveBeenCalled()
  })

  it('asks for the GPS position to be removed, and runs the checks again after it', async () => {
    renderSteps()
    await readFolder()
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the checks' }))

    const box = screen.getByRole('checkbox', { name: /Remove the GPS position/ })
    expect(box).not.toBeChecked()
    await userEvent.click(box)

    await waitFor(() => expect(box).toBeChecked())
    expect(mockedApi.yoloRemoveGps).toHaveBeenLastCalledWith('/work', true)
  })

  it('runs the chosen checks and lets the user continue when they pass', async () => {
    const { onContinue } = renderSteps()
    await readFolder()
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the checks' }))

    await userEvent.click(screen.getAllByRole('radio', { name: 'Skip' })[0])  // the first check is not run
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    expect(await screen.findByText('Every check passed.')).toBeInTheDocument()
    expect(screen.getByLabelText('Summary')).toHaveTextContent('Checks run')
    expect(screen.getAllByText('Skipped').length).toBeGreaterThan(0)  // a check with no result is shown as skipped
    // The one that decodes every image (look-alikes) starts skipped, and so is not run.
    expect(mockedApi.yoloDeepChecks).toHaveBeenCalledWith(
      '/work', ['orphan_labels', 'class_use', 'class_ids', 'split_leakage', 'repeated_images', 'gps_images'], 't1', {
        image_labels: 'skip', orphan_labels: 'warn', class_use: 'warn', class_ids: 'must',
        split_leakage: 'warn', repeated_images: 'warn', near_duplicates: 'skip', gps_images: 'must',
      },
    )
    expect(screen.getByRole('link', { name: 'Download report' })).toHaveAttribute('href', '/api/reports/r1/download?format=csv')
    await userEvent.click(screen.getByRole('button', { name: 'Continue to the metadata' }))
    expect(onContinue).toHaveBeenCalled()
  })

  it('lists what failed, and blocks a check set to Must pass', async () => {
    mockedApi.yoloDeepChecks.mockResolvedValue({
      report_id: 'r2',
      results: [result({ check: 'class_ids', label: 'Every label uses a declared class', ok: false, message: '1 label line(s) use a class that data.yaml does not declare.', total: 1, failures: ['labels/val/a.txt:2 (class 7)'], failure_message: 'Uses a class id that data.yaml does not declare.' })],
    })
    renderSteps()
    await readFolder()
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the checks' }))
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    expect(await screen.findByText(/set to Must pass — resolve it to continue/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue to the metadata' })).toBeDisabled()
    expect(screen.queryByText('labels/val/a.txt:2 (class 7)')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Open the failures of Every label uses a declared class' }))
    expect(screen.getByText('labels/val/a.txt:2 (class 7)')).toBeInTheDocument()
    await userEvent.click(within(screen.getByRole('region', { name: /Failures of/ })).getByRole('button', { name: /back/i }))
    expect(screen.queryByText('labels/val/a.txt:2 (class 7)')).not.toBeInTheDocument()
  })

  it('locks the steps that are not reached yet, and offers to edit the ones that are done', async () => {
    renderSteps()
    expect(screen.getAllByRole('img', { name: 'Locked' })).toHaveLength(2)

    await readFolder()
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the checks' }))

    expect(screen.getAllByRole('img', { name: 'Locked' })).toHaveLength(1)  // only the results are still locked
    expect(screen.getByRole('button', { name: 'Edit Select the dataset' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Open / })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await screen.findByText('All 3 images have a label file.')
    expect(screen.queryByRole('img', { name: 'Locked' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit Choose the checks' })).toBeInTheDocument()
  })

  it('goes back to the previous step of the wizard', async () => {
    const { onBack } = renderSteps()
    await userEvent.click(screen.getByRole('button', { name: /back/i }))
    expect(onBack).toHaveBeenCalled()
  })

  it('reads the structure of the working copy of a zip, not of what was extracted', async () => {
    mockedApi.yoloResolveLocalSource.mockResolvedValue({
      status: 'valid', workingDir: '/work', sourceDir: '/data/birds.zip', datasetDir: '/session/dataset', taskId: 't1', error: null,
    })
    const { onSelectionChange } = renderSteps()
    await readFolder('/data/birds.zip')

    expect(await screen.findByText('The YOLO structure was read correctly')).toBeInTheDocument()
    expect(mockedApi.yoloStructureCheck).toHaveBeenCalledWith('/work')
    expect(mockedApi.yoloStructureCheck).not.toHaveBeenCalledWith('/session/dataset') // a Roboflow zip is only valid arranged
    expect(mockedApi.yoloStructureCheck).not.toHaveBeenCalledWith('/data/birds.zip')
    await waitFor(() => expect(onSelectionChange).toHaveBeenLastCalledWith({ path: '/work', sourcePath: '/data/birds.zip', sessionTaskId: 't1' }))
  })

  it('says why a zip that cannot be read does not do', async () => {
    mockedApi.yoloResolveLocalSource.mockResolvedValue({
      status: 'invalid', workingDir: null, sourceDir: 'https://example.org/a.zip', datasetDir: null, taskId: 't1', error: 'Not a zip archive.',
    })
    renderSteps()
    await readFolder('https://example.org/a.zip')

    expect(await screen.findByText('Not a zip archive.')).toBeInTheDocument()
    expect(mockedApi.yoloStructureCheck).not.toHaveBeenCalled()
  })

  it('lists the problems of a folder that has no working copy but has a data.yaml', async () => {
    mockedApi.yoloResolveLocalSource.mockResolvedValue({
      status: 'invalid', workingDir: null, sourceDir: '/data/yolo', datasetDir: null, taskId: 't1', error: 'data.yaml is not a valid YOLO config.',
    })
    mockedApi.yoloStructureCheck.mockResolvedValue({
      ok: false, checks: [OK[0], { ...OK[1], ok: false, message: 'train: must be images/train.' }],
    })
    renderSteps()
    await readFolder()

    expect(await screen.findByText('The YOLO structure has problems')).toBeInTheDocument()
    expect(mockedApi.yoloStructureCheck).toHaveBeenCalledWith('/data/yolo') // there is no working copy: the folder itself says what is wrong
  })

  it('says only what the source says when the folder has no data.yaml (an NDJSON file that cannot be read, say)', async () => {
    mockedApi.yoloResolveLocalSource.mockResolvedValue({
      status: 'invalid', workingDir: null, sourceDir: '/data/export', datasetDir: null, taskId: 't1', error: 'img_bird_001.jpg cannot be downloaded: ConnectError.',
    })
    mockedApi.yoloStructureCheck.mockResolvedValue({
      ok: false, checks: [{ ...OK[0], ok: false, message: 'data.yaml not found.' }],
    })
    renderSteps()
    await readFolder('/data/export')

    expect(await screen.findByText('img_bird_001.jpg cannot be downloaded: ConnectError.')).toBeInTheDocument()
    expect(screen.queryByText('The YOLO structure has problems')).not.toBeInTheDocument()
  })

  it('chooses a zip with the file dialog', async () => {
    mockedApi.fsPickZip.mockResolvedValue({ path: '/data/birds.zip' })
    renderSteps()
    await userEvent.click(screen.getByRole('button', { name: 'Select file' }))
    await waitFor(() => expect(mockedApi.yoloResolveLocalSource).toHaveBeenCalledWith('/data/birds.zip', undefined))
    expect(mockedApi.fsPickZip).toHaveBeenCalledWith(undefined, expect.any(String), true) // an NDJSON file may be chosen too
  })

  it('chooses an NDJSON file with the same dialog', async () => {
    mockedApi.fsPickZip.mockResolvedValue({ path: '/data/export.ndjson' })
    renderSteps()
    await userEvent.click(screen.getByRole('button', { name: 'Select file' }))
    await waitFor(() => expect(mockedApi.yoloResolveLocalSource).toHaveBeenCalledWith('/data/export.ndjson', undefined))
    expect(screen.getByText(/An NDJSON file: it lists the address of each image/)).toBeInTheDocument()
  })
})
