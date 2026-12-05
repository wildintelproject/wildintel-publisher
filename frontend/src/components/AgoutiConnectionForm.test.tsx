import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import AgoutiConnectionForm from './AgoutiConnectionForm'

vi.mock('../api', () => ({ api: { agoutiGetConfig: vi.fn(), agoutiProjects: vi.fn() } }))
const mocked = vi.mocked(api)

describe('AgoutiConnectionForm', () => {
  beforeEach(() => {
    mocked.agoutiGetConfig.mockResolvedValue({ base_url: 'https://api.agouti.eu', has_api_key: false })
    mocked.agoutiProjects.mockResolvedValue({ results: [{ id: 'p1', name: 'Doñana' }] })
  })

  it('connects with the key and reports the chosen project', async () => {
    const onSelectionChange = vi.fn()
    const user = userEvent.setup()
    render(<AgoutiConnectionForm onSelectionChange={onSelectionChange} />)
    await waitFor(() => expect(screen.getByLabelText('Agouti API URL')).toHaveValue('https://api.agouti.eu'))
    expect(screen.getByRole('button', { name: 'Connect' })).toBeDisabled()

    await user.type(screen.getByLabelText('API key'), 'pk_1')
    await user.click(screen.getByRole('button', { name: 'Connect' }))
    await user.selectOptions(await screen.findByLabelText('Project'), 'p1')

    expect(mocked.agoutiProjects).toHaveBeenCalledWith('https://api.agouti.eu', 'pk_1')
    expect(onSelectionChange).toHaveBeenLastCalledWith({ url: 'https://api.agouti.eu', apiKey: 'pk_1', projectId: 'p1' })
  })

  it('says why it could not connect', async () => {
    mocked.agoutiGetConfig.mockResolvedValue({ base_url: 'https://api.agouti.eu', has_api_key: true })
    mocked.agoutiProjects.mockRejectedValue(new Error('Agouti refused the API key'))
    const user = userEvent.setup()
    render(<AgoutiConnectionForm onSelectionChange={() => {}} />)
    await waitFor(() => expect(screen.getByRole('button', { name: 'Connect' })).toBeEnabled())

    await user.click(screen.getByRole('button', { name: 'Connect' }))

    expect(await screen.findByText('Agouti refused the API key')).toBeInTheDocument()
  })
})
