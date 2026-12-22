// The editor of an image gallery's gallery.yaml: what the form holds and how it goes to the file (see ImageGalleryAdapter).
import type { GalleryCard, ProductAuthor } from './types'
import { withoutBlankOrcid } from './yoloMetadata'

export const GALLERY_LICENSES = ['CC-BY-4.0', 'CC0-1.0', 'CC-BY-SA-4.0', 'CC-BY-NC-4.0']

export interface GalleryForm {
  title: string
  description: string
  version: string
  license: string
  authors: ProductAuthor[]
  /** Not edited here: kept as gallery.yaml has them. */
  publisher: GalleryCard['publisher']
  copyright_holders: string[]
  /** Not edited here either: language, grants, acquisition, privacy… Kept so that saving does not erase them. */
  rest: Omit<GalleryCard, 'title' | 'description' | 'version' | 'license' | 'authors' | 'publisher' | 'copyright_holders'>
}

export function formOfGallery(card: GalleryCard): GalleryForm {
  const { title: _t, description: _d, version: _v, license: _l, authors: _a, publisher: _p, copyright_holders: _c, ...rest } = card
  return {
    rest,
    title: card.title ?? '', description: card.description ?? '', version: card.version ?? '', license: card.license ?? '',
    authors: card.authors?.length ? card.authors.map((a) => ({ name: a.name ?? '', affiliation: a.affiliation ?? '', orcid: a.orcid ?? '' })) : [{ name: '', affiliation: '', orcid: '' }],
    publisher: card.publisher ?? null, copyright_holders: card.copyright_holders ?? [],
  }
}

export function galleryOfForm(form: GalleryForm): GalleryCard {
  const text = (value: string) => value.trim() || null
  return {
    ...form.rest,
    title: text(form.title), description: text(form.description), version: text(form.version), license: text(form.license),
    authors: form.authors.filter((a) => a.name?.trim()).map(withoutBlankOrcid),
    publisher: form.publisher, copyright_holders: form.copyright_holders,
  }
}

/** Whether everything publishing needs is there. */
export function galleryFormComplete(form: GalleryForm): boolean {
  return [form.title, form.description, form.version, form.license].every((value) => value.trim())
    && form.authors.some((a) => a.name?.trim())
}
