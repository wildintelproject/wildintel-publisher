import { describe, expect, it } from 'vitest'
import { formOfSummary, softwareSectionFilled, updatesOfForm } from './softwareMetadata'
import type { DatapackageSummary } from './types'

const summary = {
  title: 'App', description: 'An app.', version: '1.0.0', license: { id: 'MIT', name: 'MIT', url: '' },
  authors: [{ name: 'Jane' }],
  runtime_platform: ['Python 3.12', 'CUDA 12'], application_category: 'ScientificApplication', hardware: ['GPU with 8 GB'],
  build_instructions: 'make', continuous_integration: 'https://ci.example.org', installation: 'pip install app', usage: 'app --help',
  contributing: 'Open an issue.', release_notes: 'First release.',
} as unknown as DatapackageSummary

describe('the technical and documentation keys of a software', () => {
  it('goes from the summary to the form and back unchanged', () => {
    const sent = updatesOfForm(formOfSummary(summary))
    expect(sent).toMatchObject({
      runtime_platform: ['Python 3.12', 'CUDA 12'], application_category: 'ScientificApplication', hardware: ['GPU with 8 GB'],
      build_instructions: 'make', continuous_integration: 'https://ci.example.org', installation: 'pip install app', usage: 'app --help',
      contributing: 'Open an issue.', release_notes: 'First release.',
    })
  })

  it('sends an emptied list and text empty, so that they are emptied', () => {
    const form = { ...formOfSummary(summary), runtime_platform: '', hardware: '', installation: '  ' }
    const sent = updatesOfForm(form)
    expect(sent.runtime_platform).toEqual([])
    expect(sent.hardware).toEqual([])
    expect(sent.installation).toBe('')
  })

  it('counts them in the first section', () => {
    const empty = formOfSummary({ ...summary, runtime_platform: [], application_category: null, hardware: [], build_instructions: null,
      continuous_integration: null, installation: null, usage: null, contributing: null, release_notes: null })
    expect(softwareSectionFilled(formOfSummary(summary), 0) - softwareSectionFilled(empty, 0)).toBe(9)
  })
})

describe('the authors of a software', () => {
  it('keeps the given and the family names of a person, and an author given as a single name', () => {
    const form = formOfSummary({ ...summary, authors: [{ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz' }, { name: 'The Lab' }] } as unknown as DatapackageSummary)
    expect(form.authors[0]).toMatchObject({ given_names: 'Ana', family_names: 'Ruiz' })
    expect(updatesOfForm(form).authors).toEqual([
      expect.objectContaining({ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz' }), expect.objectContaining({ name: 'The Lab' }),
    ])
  })

  it('drops an author left blank', () => {
    const form = formOfSummary(summary)
    const blank = { name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }
    expect(updatesOfForm({ ...form, authors: [...form.authors, blank] }).authors).toEqual([expect.objectContaining({ name: 'Jane' })])
  })
})

describe('contacts', () => {
  it('keeps every contact through the form', () => {
    const contact = [{ name: 'Ana Ruiz' }, { name: 'WildINTEL team' }]

    expect(updatesOfForm(formOfSummary({ contact } as never)).contact).toEqual(contact)
  })
})
