import { describe, expect, it } from 'vitest'
import { authorIsBlank, authorIsInvalid, authorIsNotSplit, yoloMetadataForSave } from './yoloMetadata'

describe('the authors of a YOLO dataset', () => {
  it('keeps the ROR of the organization and leaves a blank ORCID or ROR out', () => {
    const saved = yoloMetadataForSave({
      authors: [
        { name: 'Jane', affiliation: 'UHU', orcid: ' ', ror: ' 03a1kt624 ' },
        { name: 'Joe', orcid: '0000-0002-1825-0097', ror: '' },
        { name: '', affiliation: '', orcid: '', ror: '' },
      ],
      copyright_holders: [],
    })

    expect(saved.authors).toEqual([
      { name: 'Jane', affiliation: 'UHU', ror: '03a1kt624' },
      { name: 'Joe', orcid: '0000-0002-1825-0097' },
    ])
  })

  it('does not take a row with only a ROR as blank', () => {
    expect(authorIsBlank({ name: '', ror: '03a1kt624' })).toBe(false)
  })
})

describe('the given and family names of an author', () => {
  it('writes the name from them when both are there, and drops a half of the pair', () => {
    const saved = yoloMetadataForSave({
      authors: [
        { name: 'old', given_names: ' Ana María ', family_names: ' López Pérez ' },
        { name: 'Jane Doe', given_names: 'Jane', family_names: '' },
        { name: 'Only Name' },
      ],
    } as never)
    expect(saved.authors).toEqual([
      { name: 'Ana María López Pérez', given_names: 'Ana María', family_names: 'López Pérez' },
      { name: 'Jane Doe' },
      { name: 'Only Name' },
    ])
  })

  it('asks for both, but accepts an author that data.yaml gives as a single name', () => {
    expect(authorIsInvalid({ given_names: 'Ana' })).toBe(true)
    expect(authorIsInvalid({ name: 'Jane Doe', family_names: 'Doe' })).toBe(true)
    expect(authorIsInvalid({ given_names: 'Ana', family_names: 'López' })).toBe(false)
    expect(authorIsInvalid({ name: 'Jane Doe' })).toBe(false)
    expect(authorIsInvalid({ affiliation: 'UHU' })).toBe(true)
    expect(authorIsNotSplit({ name: 'Jane Doe' })).toBe(true)
    expect(authorIsNotSplit({ name: 'Ana López', given_names: 'Ana', family_names: 'López' })).toBe(false)
  })
})
