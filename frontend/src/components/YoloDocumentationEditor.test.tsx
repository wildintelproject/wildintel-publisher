import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { YoloDataYamlMetadata } from '../types'
import YoloDocumentationEditor, { documentationForSave, documentationIsInvalid } from './YoloDocumentationEditor'

const empty: YoloDataYamlMetadata = { authors: [], copyright_holders: [] }

function Harness({ initial, onValue }: { initial: YoloDataYamlMetadata; onValue: (v: YoloDataYamlMetadata) => void }) {
  const [value, setValue] = useState(initial)
  return <YoloDocumentationEditor value={value} onChange={(v) => { setValue(v); onValue(v) }} />
}

describe('YoloDocumentationEditor', () => {
  it('says nothing is added until a field is filled in, and counts the filled ones', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)
    expect(screen.getByText(/Nothing added/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Show documentation' }))
    await user.type(screen.getByLabelText('Limitations'), 'Synthetic.')

    expect(screen.getByText(/1 field filled in/)).toBeInTheDocument()
    expect(onValue).toHaveBeenLastCalledWith(expect.objectContaining({ limitations: 'Synthetic.' }))
  })

  it('writes the nested sections without losing the others', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={{ ...empty, acquisition: { description: 'Cameras' } }} onValue={onValue} />)
    await user.click(screen.getByRole('button', { name: 'Show documentation' }))

    await user.type(screen.getByLabelText('Annotation tool'), 'CVAT')
    await user.type(screen.getByLabelText('Acquired from'), '2026-01-01')

    const last = onValue.mock.calls.at(-1)![0] as YoloDataYamlMetadata
    expect(last.annotation?.tool).toBe('CVAT')
    expect(last.acquisition).toEqual({ description: 'Cameras', period: { start: '2026-01-01' } })
  })

  it('lists the annotators like the authors: name, organization and ORCID, reorderable, blank rows dropped on save', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)
    await user.click(screen.getByRole('button', { name: 'Show documentation' }))

    await user.click(screen.getByRole('button', { name: '+ Add annotator' }))
    await user.type(screen.getByLabelText('Annotator 1 name'), 'Jane')
    await user.type(screen.getByLabelText('Annotator 1 affiliation'), 'UHU')
    await user.click(screen.getByRole('button', { name: '+ Add annotator' }))
    await user.type(screen.getByLabelText('Annotator 2 name'), 'Joe')
    await user.click(screen.getByRole('button', { name: 'Move annotator 2 up' }))

    const last = onValue.mock.calls.at(-1)![0] as YoloDataYamlMetadata
    expect(last.annotation?.annotators?.map((a) => a.name)).toEqual(['Joe', 'Jane'])

    await user.click(screen.getByRole('button', { name: '+ Add annotator' }))
    expect(documentationForSave(onValue.mock.calls.at(-1)![0]).annotation?.annotators).toEqual([
      { name: 'Joe', affiliation: '' }, { name: 'Jane', affiliation: 'UHU' },
    ])
    await user.type(screen.getByLabelText('Annotator 3 ORCID'), '0000-0002-1825-0097')
    expect(documentationIsInvalid(onValue.mock.calls.at(-1)![0])).toBe(true)
  })

  it('adds and removes a related publication', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)
    await user.click(screen.getByRole('button', { name: 'Show documentation' }))

    await user.click(screen.getByRole('button', { name: 'Add a publication' }))
    await user.type(screen.getByLabelText('Citation of publication 1'), 'Doe 2026')
    expect(onValue.mock.calls.at(-1)![0].related_publications).toEqual([{ citation: 'Doe 2026', doi: '' }])

    await user.click(screen.getByRole('button', { name: 'Remove publication 1' }))
    expect(onValue.mock.calls.at(-1)![0].related_publications).toEqual([])
  })

  it('does not accept a wrong email or a period that ends before it starts, and drops a blank publication when saving', () => {
    expect(documentationIsInvalid({ ...empty, contact: { email: 'nobody' } })).toBe(true)
    expect(documentationIsInvalid({ ...empty, contact: { email: 'jane@example.org' } })).toBe(false)
    expect(documentationIsInvalid({ ...empty, acquisition: { period: { start: '2026-02-01', end: '2026-01-01' } } })).toBe(true)
    expect(documentationForSave({ ...empty, related_publications: [{ citation: ' ', doi: '' }, { citation: 'Doe', doi: '' }] })
      .related_publications).toEqual([{ citation: 'Doe', doi: '' }])
  })
})
