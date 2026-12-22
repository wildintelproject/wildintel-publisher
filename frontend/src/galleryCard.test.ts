import { describe, expect, it } from 'vitest'
import { formOfGallery, galleryFormComplete, gallerySectionFilled, galleryOfForm } from './galleryCard'

describe('galleryCard', () => {
  it('keeps what the editor does not show, so that saving does not erase it', () => {
    const card = {
      title: 'T', description: 'D', version: '1', license: 'CC0-1.0', authors: [{ name: 'A' }], copyright_holders: [],
      language: 'eng', ethics: 'No people.', privacy: { coordinates: 'generalized' as const },
      acquisition: { method: 'Camera trapping', devices: [] },
    }
    const saved = galleryOfForm({ ...formOfGallery(card as never), title: 'New' })
    expect(saved).toMatchObject({ title: 'New', language: 'eng', ethics: 'No people.', privacy: { coordinates: 'generalized' }, acquisition: { method: 'Camera trapping' } })
  })

  it('goes from the card to the form and back unchanged, with every section', () => {
    const card = {
      title: 'T', description: 'D', version: '1', license: 'CC0-1.0', authors: [{ name: 'A', affiliation: 'U' }], copyright_holders: [],
      language: 'eng', keywords: ['camera trap', 'wildlife'], credit: 'Photos: the team', metadata_license: 'CC0-1.0',
      contact: { name: 'Ana', email: 'ana@example.org' },
      contributors: [{ name: 'Luis', type: 'ProjectLeader' }],
      grants: [{ funder_doi: '10.13039/501100000780', code: '101052342' }],
      related_publications: [{ citation: 'A paper', doi: '10.1234/x' }],
      related_works: [{ identifier: '10.5281/zenodo.1', relation: 'isDerivedFrom', resource_type: 'dataset' }],
      acquisition: { area: 'Doñana', method: 'camera traps', period_start: '2024-03-01', period_end: '2024-09-30', protocol: 'P1', devices: ['Reconyx', 'Browning'] },
      selection: 'One per event', processing: 'Resized', ethics: 'No people.', thumbnails: { size: 128 },
      privacy: { coordinates: 'generalized' as const, coordinate_decimals: 3, strip_gps: true, notes: 'Sensitive species' },
    }
    expect(galleryOfForm(formOfGallery(card as never))).toMatchObject(card)
  })

  it('writes no acquisition and no privacy when none was said, and nothing erased by an empty field', () => {
    const saved = galleryOfForm({ ...formOfGallery({ title: 'T' } as never), contactName: '', keywords: '' })
    expect(saved).toMatchObject({ acquisition: null, privacy: null, contact: null, keywords: [] })
  })

  it('asks for the same as before to be complete, and counts what each section has', () => {
    const form = formOfGallery({ title: 'T', description: 'D', version: '1', license: 'CC0-1.0', authors: [{ name: 'A' }] } as never)
    expect(galleryFormComplete(form)).toBe(true)
    expect(galleryFormComplete({ ...form, grants: [{ funder_doi: '', code: '9', funder: '', title: '' }] })).toBe(false)
    expect(gallerySectionFilled({ ...form, area: 'x', stripGps: true }, 3)).toBe(2)
    expect(galleryFormComplete({ ...form, thumbnailSize: '5' })).toBe(false)
    expect(galleryFormComplete({ ...form, thumbnailSize: '256' })).toBe(true)
    expect(galleryOfForm({ ...form, thumbnailSize: '' }).thumbnails).toBeNull()
  })
})
