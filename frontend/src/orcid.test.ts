import { describe, expect, it } from 'vitest'
import { cardOfForm, formOfCard } from './modelCard'
import { withoutBlankOrcid, yoloMetadataForSave } from './yoloMetadata'

describe('the ORCID of an author', () => {
  it('is not sent when it was left blank', () => {
    expect(withoutBlankOrcid({ name: 'Jane', orcid: '  ' })).toEqual({ name: 'Jane' })
    expect(withoutBlankOrcid({ name: 'Jane', orcid: ' 0000-0002-1825-0097 ' })).toEqual({ name: 'Jane', orcid: '0000-0002-1825-0097' })
  })

  it('goes with the author of a dataset, and a row with only an ORCID is not dropped', () => {
    const saved = yoloMetadataForSave({
      authors: [{ name: 'Jane', affiliation: '', orcid: '0000-0002-1825-0097' }, { name: '', affiliation: '', orcid: '' }],
      copyright_holders: [], keywords: ['deer'],
    })
    expect(saved.authors).toEqual([{ name: 'Jane', affiliation: '', orcid: '0000-0002-1825-0097' }])
    expect(saved.keywords).toEqual(['deer'])
  })

  it('and the keywords of a model are one text of words with commas', () => {
    const form = formOfCard({ keywords: ['a', 'b'], authors: [{ name: 'Jane', orcid: '0000-0002-1825-0097' }] })
    expect(form.keywords).toBe('a, b')
    const card = cardOfForm({ ...form, keywords: ' a , b,, c ' })
    expect(card.keywords).toEqual(['a', 'b', 'c'])
    expect(card.authors).toEqual([{ name: 'Jane', affiliation: '', orcid: '0000-0002-1825-0097' }])
  })
})
