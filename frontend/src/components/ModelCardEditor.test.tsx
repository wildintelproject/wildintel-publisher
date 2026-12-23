import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { cardOfForm, formOfCard, modelFormComplete, type ModelForm } from '../modelCard'
import ModelCardEditor from './ModelCardEditor'

const card = { title: 'T', description: 'D', version: '1.0', license: 'MIT', authors: [{ name: 'Jane Researcher', affiliation: 'Lab' }] }

function Harness({ start, onChange }: { start: ModelForm; onChange: (form: ModelForm) => void }) {
  const [form, setForm] = useState(start)
  return <ModelCardEditor value={form} onChange={(next) => { setForm(next); onChange(next) }} weights={[]} previousVersion={null} />
}

async function openCredits() {
  await userEvent.click(screen.getByRole('tab', { name: /Credits & Rights/ }))
}

describe('the authors of the model editor', () => {
  it('asks for the given and the family names apart, and writes the name from them', async () => {
    let last = formOfCard(card)
    render(<Harness start={formOfCard({ ...card, authors: [] })} onChange={(form) => { last = form }} />)
    await openCredits()
    await userEvent.type(screen.getByLabelText('Author 1 given names'), 'Ana María')
    await userEvent.type(screen.getByLabelText('Author 1 family names'), 'López Pérez')
    expect(cardOfForm(last).authors).toEqual([expect.objectContaining({ name: 'Ana María López Pérez', given_names: 'Ana María', family_names: 'López Pérez' })])
    expect(modelFormComplete(last)).toBe(true)
  })

  it('keeps an author given as a single name, and says how to split it', async () => {
    render(<Harness start={formOfCard(card)} onChange={() => {}} />)
    await openCredits()
    expect(screen.getByText(/Saved as “Jane Researcher”/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('refuses an author with only one of the two names', async () => {
    let last = formOfCard(card)
    render(<Harness start={formOfCard(card)} onChange={(form) => { last = form }} />)
    await openCredits()
    await userEvent.type(screen.getByLabelText('Author 1 given names'), 'Jane')
    expect(screen.getByRole('alert')).toHaveTextContent('Every author needs both its given names and its family names.')
    expect(modelFormComplete(last)).toBe(false)
    await userEvent.type(screen.getByLabelText('Author 1 family names'), 'Researcher')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(modelFormComplete(last)).toBe(true)
  })

  it('drops an author left blank and takes the parts from a model.yaml that has them', () => {
    const form = formOfCard({ ...card, authors: [{ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz' }] })
    expect(form.authors[0]).toMatchObject({ given_names: 'Ana', family_names: 'Ruiz' })
    const blank = { name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }
    expect(cardOfForm({ ...form, authors: [...form.authors, blank] }).authors)
      .toEqual([expect.objectContaining({ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz' })])
  })
})
