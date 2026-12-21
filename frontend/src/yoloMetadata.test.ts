import { describe, expect, it } from 'vitest'
import { authorIsBlank, yoloMetadataForSave } from './yoloMetadata'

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
