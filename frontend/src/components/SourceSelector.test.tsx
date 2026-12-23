import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import SourceSelector from './SourceSelector'

vi.mock('../api', () => ({ api: { fsPickDirectory: vi.fn(), fsPickZip: vi.fn(), fsBrowse: vi.fn() } }))
const mockedApi = vi.mocked(api)

function show(props = {}) {
  const handlers = { onType: vi.fn(), onChoose: vi.fn() }
  render(<SourceSelector value="" busy={false} what="the folder with the images" {...handlers} {...props} />)
  return handlers
}

beforeEach(() => vi.resetAllMocks())

describe('SourceSelector', () => {
  it('chooses a folder and a file with the two buttons', async () => {
    mockedApi.fsPickDirectory.mockResolvedValue({ path: '/data/photos' })
    mockedApi.fsPickZip.mockResolvedValue({ path: '/data/photos.zip' })
    const { onChoose } = show()
    await userEvent.click(screen.getByRole('button', { name: 'Select folder' }))
    await userEvent.click(screen.getByRole('button', { name: 'Select file' }))

    expect(onChoose).toHaveBeenNthCalledWith(1, '/data/photos')
    expect(onChoose).toHaveBeenNthCalledWith(2, '/data/photos.zip')
    expect(mockedApi.fsPickZip).toHaveBeenCalledWith(undefined, expect.any(String), false) // a zip only, unless NDJSON is allowed
  })

  it('says what is selected and starts the dialog there', async () => {
    mockedApi.fsPickDirectory.mockResolvedValue({ path: '' }) // the dialog was closed with nothing chosen
    const { onChoose } = show({ value: '/data/photos' })
    expect(screen.getByText('/data/photos')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Select folder' }))

    expect(mockedApi.fsPickDirectory).toHaveBeenCalledWith('/data/photos', expect.any(String))
    expect(onChoose).not.toHaveBeenCalled()
  })

  it('imports an address, with the button or with Enter, and tells that it is being typed', async () => {
    const { onType, onChoose } = show()
    const field = screen.getByLabelText('Import from a direct URL')
    expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled()
    await userEvent.type(field, ' https://example.org/photos.zip')
    expect(onType).toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Import' }))
    await userEvent.type(field, '{Enter}')

    expect(onChoose).toHaveBeenCalledTimes(2)
    expect(onChoose).toHaveBeenLastCalledWith('https://example.org/photos.zip')
  })

  it('does not let anything be chosen while something is read', () => {
    show({ busy: true })
    expect(screen.getByRole('button', { name: 'Select folder' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Select file' })).toBeDisabled()
  })
})
