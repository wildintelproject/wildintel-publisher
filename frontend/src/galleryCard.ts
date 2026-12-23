// The editor of an image gallery's gallery.yaml: what the form holds and how it goes to the file (see ImageGalleryAdapter).
import type { GalleryCard, ProductAuthor, ProductContributor, ProductRelatedWork, YoloGrant, YoloPublication } from './types'
import { authorIsBlank, authorIsInvalid, withoutBlankOrcid } from './yoloMetadata'
import { grantIsBlank, grantIsInvalid } from './yoloDocumentation'

/** The decimals kept when the coordinates are generalized, if none is said (the same as the back end). */
export const DEFAULT_COORDINATE_DECIMALS = 2

export const GALLERY_LICENSES = ['CC-BY-4.0', 'CC0-1.0', 'CC-BY-SA-4.0', 'CC-BY-NC-4.0']

/** What is done with the coordinates of the catalog: kept, rounded or left out. */
export const COORDINATE_POLICIES = ['exact', 'generalized', 'omitted'] as const
export type CoordinatePolicy = (typeof COORDINATE_POLICIES)[number]

/** The tabs of the editor: the first three as in the other products, then how the images were obtained and the catalog. */
export const GALLERY_SECTIONS = [
  { id: 'overview', title: 'Overview & Core' },
  { id: 'credits', title: 'Credits & Rights' },
  { id: 'related', title: 'Funding & Related works' },
  { id: 'method', title: 'Method & Privacy' },
  { id: 'catalog', title: 'Catalog' },
] as const

export interface GalleryForm {
  title: string
  description: string
  version: string
  license: string
  authors: ProductAuthor[]
  /** Not edited here: kept as gallery.yaml has them. */
  publisher: GalleryCard['publisher']
  copyright_holders: string[]
  language: string
  /** Words separated by commas. */
  keywords: string
  credit: string
  contactName: string
  contactEmail: string
  contributors: ProductContributor[]
  grants: YoloGrant[]
  related_publications: YoloPublication[]
  related_works: ProductRelatedWork[]
  area: string
  method: string
  periodStart: string
  periodEnd: string
  protocol: string
  /** One per line. */
  devices: string
  selection: string
  processing: string
  coordinates: CoordinatePolicy | ''
  coordinateDecimals: string
  stripGps: boolean
  privacyNotes: string
  ethics: string
  /** The longest side of a thumbnail in pixels; empty for none. */
  thumbnailSize: string
  /** What the form does not show (metadata_license…), kept so that saving does not erase it. */
  rest: Omit<GalleryCard,
    'title' | 'description' | 'version' | 'license' | 'authors' | 'publisher' | 'copyright_holders' | 'language' | 'keywords' | 'credit'
    | 'contact' | 'contributors' | 'grants' | 'related_publications' | 'related_works' | 'acquisition' | 'selection' | 'processing' | 'privacy' | 'ethics' | 'thumbnails'>
}

const words = (text: string) => text.split(',').map((word) => word.trim()).filter(Boolean)
const lines = (text: string) => text.split('\n').map((line) => line.trim()).filter(Boolean)

export function formOfGallery(card: GalleryCard): GalleryForm {
  const {
    title: _t, description: _d, version: _v, license: _l, authors: _a, publisher: _p, copyright_holders: _c, language: _lg, keywords: _k,
    credit: _cr, contact: _ct, contributors: _co, grants: _g, related_publications: _rp, related_works: _rw, acquisition: _ac,
    selection: _s, processing: _pr, privacy: _pv, ethics: _e, thumbnails: _th, ...rest
  } = card
  const acquisition = card.acquisition
  const privacy = card.privacy
  return {
    rest,
    title: card.title ?? '', description: card.description ?? '', version: card.version ?? '', license: card.license ?? '',
    authors: card.authors?.length ? card.authors.map((a) => ({ name: a.name ?? '', given_names: a.given_names ?? '', family_names: a.family_names ?? '', affiliation: a.affiliation ?? '', orcid: a.orcid ?? '', ror: a.ror ?? '' })) : [{ name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }],
    publisher: card.publisher ?? null, copyright_holders: card.copyright_holders ?? [],
    language: card.language ?? '', keywords: (card.keywords ?? []).join(', '), credit: card.credit ?? '',
    contactName: card.contact?.name ?? '', contactEmail: card.contact?.email ?? '',
    contributors: (card.contributors ?? []).map((c) => ({ name: c.name, type: c.type, affiliation: c.affiliation ?? '', orcid: c.orcid ?? '' })),
    grants: (card.grants ?? []).map((g) => ({ funder_doi: g.funder_doi ?? '', code: g.code ?? '', funder: g.funder ?? '', title: g.title ?? '' })),
    related_publications: (card.related_publications ?? []).map((p) => ({ citation: p.citation ?? '', doi: p.doi ?? '' })),
    related_works: card.related_works ?? [],
    area: acquisition?.area ?? '', method: acquisition?.method ?? '', periodStart: acquisition?.period_start ?? '', periodEnd: acquisition?.period_end ?? '',
    protocol: acquisition?.protocol ?? '', devices: (acquisition?.devices ?? []).join('\n'),
    selection: card.selection ?? '', processing: card.processing ?? '',
    coordinates: (privacy?.coordinates as CoordinatePolicy | null | undefined) ?? '', coordinateDecimals: privacy?.coordinate_decimals != null ? String(privacy.coordinate_decimals) : '',
    stripGps: privacy?.strip_gps ?? false, privacyNotes: privacy?.notes ?? '', ethics: card.ethics ?? '',
    thumbnailSize: card.thumbnails ? String(card.thumbnails.size) : '',
  }
}

export function galleryOfForm(form: GalleryForm): GalleryCard {
  const text = (value: string) => value.trim() || null
  const acquisition = {
    area: text(form.area), method: text(form.method), period_start: text(form.periodStart), period_end: text(form.periodEnd),
    protocol: text(form.protocol), devices: lines(form.devices),
  }
  const hasAcquisition = Object.values(acquisition).some((value) => (Array.isArray(value) ? value.length > 0 : value !== null))
  const decimals = Number.parseInt(form.coordinateDecimals, 10)
  const thumbnails = Number.parseInt(form.thumbnailSize, 10)
  const hasPrivacy = form.coordinates !== '' || form.stripGps || form.privacyNotes.trim() !== '' || Number.isFinite(decimals)
  return {
    ...form.rest,
    title: text(form.title), description: text(form.description), version: text(form.version), license: text(form.license),
    authors: form.authors.filter((a) => !authorIsBlank(a)).map(withoutBlankOrcid),
    publisher: form.publisher, copyright_holders: form.copyright_holders,
    language: text(form.language), keywords: words(form.keywords), credit: text(form.credit),
    contact: form.contactName.trim() || form.contactEmail.trim() ? { name: text(form.contactName), email: text(form.contactEmail) } : null,
    contributors: form.contributors.filter((c) => c.name.trim()).map((c) => ({
      name: c.name.trim(), type: c.type, ...(c.affiliation?.trim() ? { affiliation: c.affiliation.trim() } : {}), ...(c.orcid?.trim() ? { orcid: c.orcid.trim() } : {}),
    })),
    grants: form.grants.filter((g) => !grantIsBlank(g)).map((g) => ({
      funder_doi: g.funder_doi?.trim() ?? '', code: g.code?.trim() ?? '', ...(g.funder?.trim() ? { funder: g.funder.trim() } : {}), ...(g.title?.trim() ? { title: g.title.trim() } : {}),
    })),
    related_publications: form.related_publications.filter((p) => p.citation.trim()).map((p) => ({ citation: p.citation.trim(), ...(p.doi?.trim() ? { doi: p.doi.trim() } : {}) })),
    related_works: form.related_works.filter((w) => w.identifier.trim()).map((w) => ({ ...w, identifier: w.identifier.trim() })),
    acquisition: hasAcquisition ? acquisition : null,
    selection: text(form.selection), processing: text(form.processing),
    privacy: hasPrivacy ? {
      coordinates: form.coordinates === '' ? null : form.coordinates, strip_gps: form.stripGps, notes: text(form.privacyNotes),
      coordinate_decimals: Number.isFinite(decimals) ? decimals : DEFAULT_COORDINATE_DECIMALS,
    } : null,
    ethics: text(form.ethics),
    thumbnails: Number.isFinite(thumbnails) && thumbnails > 0 ? { size: thumbnails } : null,
  }
}

/** Whether the size of the thumbnails is empty (none) or a whole number the back end takes. */
export function thumbnailSizeIsValid(text: string): boolean {
  if (!text.trim()) return true
  const size = Number(text)
  return Number.isInteger(size) && size >= 32 && size <= 1024
}

/** Whether everything publishing needs is there. */
export function galleryFormComplete(form: GalleryForm): boolean {
  return [form.title, form.description, form.version, form.license].every((value) => value.trim())
    && form.authors.some((a) => !authorIsBlank(a)) && !form.authors.some(authorIsInvalid)
    && !form.grants.some(grantIsInvalid) && thumbnailSizeIsValid(form.thumbnailSize)
}

/** How many fields of a section have something written. */
export function gallerySectionFilled(form: GalleryForm, section: number): number {
  const count = (...values: string[]) => values.filter((v) => v.trim()).length
  if (section === 0) return count(form.language, form.keywords, form.credit)
  if (section === 1) return count(form.contactName, form.contactEmail) + form.contributors.length
  if (section === 2) return form.grants.length + form.related_publications.length + form.related_works.length
  return count(form.area, form.method, form.periodStart, form.periodEnd, form.protocol, form.devices, form.selection, form.processing, form.privacyNotes, form.ethics)
    + (form.coordinates ? 1 : 0) + (form.stripGps ? 1 : 0) + (form.thumbnailSize.trim() ? 1 : 0)
}
