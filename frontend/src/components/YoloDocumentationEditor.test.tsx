import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { YoloDataYamlMetadata } from '../types'
import YoloDocumentationEditor, { YoloGrantsEditor, YoloLanguageField } from './YoloDocumentationEditor'
import { documentationFilled, documentationForSave, documentationIsInvalid, notesFilled } from '../yoloDocumentation'

const empty: YoloDataYamlMetadata = { authors: [], copyright_holders: [] }

function Harness({ initial, onValue, part = 'documentation' }: {
  initial: YoloDataYamlMetadata; onValue: (v: YoloDataYamlMetadata) => void; part?: 'documentation' | 'record'
}) {
  const [value, setValue] = useState(initial)
  const change = (v: YoloDataYamlMetadata) => { setValue(v); onValue(v) }
  // The language and the grants are of the record, not of the documents: they are in other sections of the editor.
  return part === 'record'
    ? <><YoloLanguageField value={value} onChange={change} /><YoloGrantsEditor value={value} onChange={change} /></>
    : <YoloDocumentationEditor value={value} onChange={change} />
}

describe('YoloDocumentationEditor', () => {
  it('says nothing is added until a field is filled in', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)
    expect(screen.getByText(/Nothing added/)).toBeInTheDocument()

    await user.type(screen.getByLabelText('Limitations'), 'Synthetic.')

    expect(screen.getByText(/What you fill in is written/)).toBeInTheDocument()
    expect(onValue).toHaveBeenLastCalledWith(expect.objectContaining({ limitations: 'Synthetic.' }))
  })

  it('has the four optional fields about the splits, the use, the personal data and the biases', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)

    await user.type(screen.getByLabelText('How the splits were made'), 'By camera.')
    await user.type(screen.getByLabelText('Intended use'), 'Detect deer.')
    await user.type(screen.getByLabelText('Personal data'), 'No people.')
    await user.type(screen.getByLabelText('Known biases'), 'Few night photos.')

    expect(onValue).toHaveBeenLastCalledWith(expect.objectContaining({
      split_method: 'By camera.', intended_use: 'Detect deer.', personal_data: 'No people.', known_biases: 'Few night photos.',
    }))
    expect(documentationFilled({ ...empty, split_method: 'x', intended_use: 'x', personal_data: 'x', known_biases: 'x' })).toBe(4)
  })

  it('counts what says something in the documentation and in the funding notes, for the state of each section', () => {
    expect(documentationFilled(empty)).toBe(0)
    expect(documentationFilled({ ...empty, limitations: 'x', annotation: { annotators: [{ name: 'Jane' }, { name: '' }] }, related_publications: [{ citation: 'Doe' }] })).toBe(3)
    expect(notesFilled(empty)).toBe(0)
    expect(notesFilled({ ...empty, funding: 'EC', grants: [{ funder_doi: '10.1/x', code: '1' }, { funder_doi: '', code: '' }] })).toBe(2)
  })

  it('writes the nested sections without losing the others', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={{ ...empty, acquisition: { description: 'Cameras' } }} onValue={onValue} />)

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

  it('takes the language and the grants, drops a blank grant and refuses one without its funder or its code', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} part="record" />)

    await user.type(screen.getByLabelText('Language'), 'eng')
    await user.click(screen.getByRole('button', { name: '+ Add grant' }))
    await user.type(screen.getByLabelText('Grant 1 funder DOI'), '10.13039/501100000780')
    expect(documentationIsInvalid(onValue.mock.calls.at(-1)![0])).toBe(true)
    await user.type(screen.getByLabelText('Grant 1 code'), '101052342')
    await user.click(screen.getByRole('button', { name: '+ Add grant' }))

    const last = onValue.mock.calls.at(-1)![0] as YoloDataYamlMetadata
    expect(last.language).toBe('eng')
    expect(documentationIsInvalid(last)).toBe(false)
    expect(documentationForSave(last).grants).toEqual([{ funder_doi: '10.13039/501100000780', code: '101052342' }])
  })

  it('adds and removes a related publication', async () => {
    const user = userEvent.setup()
    const onValue = vi.fn()
    render(<Harness initial={empty} onValue={onValue} />)

    await user.click(screen.getByRole('button', { name: '+ Add publication' }))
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
