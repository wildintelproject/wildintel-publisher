import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CompletenessPanel from './CompletenessPanel'

vi.mock('../api', () => ({ api: { completeness: vi.fn() } }))
import { api } from '../api'

const mocked = vi.mocked(api)

const answer = {
  levels: [
    { level: 'required', met: 2, total: 2 }, { level: 'recommended', met: 1, total: 2 }, { level: 'advanced', met: 0, total: 1 },
  ],
  findings: [
    { level: 'required', key: 'title', label: 'a title', present: true },
    { level: 'required', key: 'license', label: 'a license', present: true },
    { level: 'recommended', key: 'keywords', label: 'at least three keywords', present: true },
    { level: 'recommended', key: 'doc', label: 'a link to the documentation', present: false },
    { level: 'advanced', key: 'ci', label: 'continuous integration', present: false },
  ],
} as never

describe('CompletenessPanel', () => {
  beforeEach(() => { vi.resetAllMocks() })

  it('says how many suggestions there are and lists what each level lacks', async () => {
    mocked.completeness.mockResolvedValue(answer)
    render(<CompletenessPanel path="/work/app" productType="software" />)

    const summary = await screen.findByText(/2 suggestions/)
    expect(mocked.completeness).toHaveBeenCalledWith('/work/app', 'software')
    await userEvent.click(summary)
    expect(screen.getByText('Required')).toBeInTheDocument()
    expect(screen.getByText(/a link to the documentation/)).toBeInTheDocument()
    expect(screen.getByText(/continuous integration/)).toBeInTheDocument()
    expect(screen.getAllByText('Lacks')).toHaveLength(2)
    expect(screen.getByText(/Only the required level has to be met/)).toBeInTheDocument()
  })

  it('shows nothing when it cannot be read or there is nothing to check: it is only advice', async () => {
    mocked.completeness.mockRejectedValue(new Error('no'))
    const { container, rerender } = render(<CompletenessPanel path="/work/app" productType="software" />)
    await Promise.resolve()
    expect(container).toBeEmptyDOMElement()

    mocked.completeness.mockResolvedValue({ levels: [], findings: [] } as never)
    rerender(<CompletenessPanel path="/work/other" productType="yolo" />)
    await Promise.resolve()
    expect(container).toBeEmptyDOMElement()
  })
})
