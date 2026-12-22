import { describe, expect, it } from 'vitest'
import { formOfGallery, galleryOfForm } from './galleryCard'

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
})
