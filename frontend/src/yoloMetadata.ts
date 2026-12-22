// YOLO only — validity rules and save shape for YoloMetadataEditor's own
// value (kept out of the component file so it only exports components).
import { documentationForSave, documentationIsInvalid } from './yoloDocumentation'
import { isNewerVersion } from './versions'
import type { Organization, ProductAuthor, ProductLicense, ProductPublisher, YoloDataYamlMetadata } from './types'

const text = (value: string | null | undefined) => (value ?? '').trim()

/** An author row the user left completely blank is simply dropped on save;
 * one with an affiliation but no name can't be saved (the backend's
 * YoloAuthor requires a name, or its given and family names). */
export function authorIsBlank(author: ProductAuthor): boolean {
  return !text(author.name) && !text(author.given_names) && !text(author.family_names)
    && !text(author.affiliation) && !text(author.orcid) && !text(author.ror)
}

/** An author needs both its given names and its family names; one that data.yaml gives as a single name stays valid as it is. */
export function authorIsInvalid(author: ProductAuthor): boolean {
  if (authorIsBlank(author)) return false
  const given = text(author.given_names)
  const family = text(author.family_names)
  if (!given !== !family) return true
  return !given && !text(author.name)
}

/** An author that has a name but not the two parts: the editor says so. */
export function authorIsNotSplit(author: ProductAuthor): boolean {
  return !!text(author.name) && !(text(author.given_names) && text(author.family_names))
}

/** A license is always required (the editor starts with one — see
 * initialLicense), and like the backend's YoloLicense it needs at least an
 * id or a name — only reachable through the dropdown's "Other…" entry. */
export function licenseIsInvalid(license: ProductLicense | null | undefined): boolean {
  return !license || (!(license.id ?? '').trim() && !(license.name ?? '').trim())
}

export function yoloMetadataValid(metadata: YoloDataYamlMetadata): boolean {
  return !licenseIsInvalid(metadata.license) && !metadata.authors.some(authorIsInvalid) && !documentationIsInvalid(metadata)
}

/** An author as it is sent: an ORCID or a ROR left blank is not there, and the name is written from the given and the family names. */
export function withoutBlankOrcid(author: ProductAuthor): ProductAuthor {
  const { orcid, ror, given_names, family_names, ...rest } = author
  const given = text(given_names)
  const family = text(family_names)
  return {
    ...rest, ...(given && family ? { name: `${given} ${family}`, given_names: given, family_names: family } : {}),
    ...(text(orcid) ? { orcid: orcid!.trim() } : {}), ...(text(ror) ? { ror: ror!.trim() } : {}),
  }
}

/** What gets sent to api.updateYoloDataYaml — blank author rows dropped. */
export function yoloMetadataForSave(metadata: YoloDataYamlMetadata): YoloDataYamlMetadata {
  return documentationForSave({ ...metadata, authors: metadata.authors.filter((a) => !authorIsBlank(a)).map(withoutBlankOrcid) })
}

export function organizationPublisher(org: Organization): ProductPublisher {
  return { name: org.title, website: org.path ?? undefined, email: org.email ?? undefined }
}

/** Publisher and rights holder are both always set: whatever data.yaml
 * already names is kept — a name that isn't one of `organizations` is fine,
 * the editor accepts any text — and a missing one defaults to
 * organizations[0] (publisher) / [1] (rights holder), same as Camtrap DP's own
 * rows (see WizardPage). Returns a warning when data.yaml lists several
 * rights holders, since only one can be kept. */
export function withOrganizationDefaults(
  metadata: YoloDataYamlMetadata, organizations: Organization[],
): { metadata: YoloDataYamlMetadata; warnings: string[] } {
  if (organizations.length === 0) return { metadata, warnings: [] }
  const defaultPublisher = organizations[0]
  const defaultRightsHolder = organizations[1] ?? organizations[0]
  const warnings: string[] = []

  const existingPublisher = metadata.publisher?.name?.trim()
  const matchedPublisher = organizations.find((o) => o.title === existingPublisher)
  const holders = metadata.copyright_holders.filter((h) => h.trim())
  if (holders.length > 1) {
    warnings.push(`data.yaml lists ${holders.length} rights holders — only one can be chosen here.`)
  }
  return {
    metadata: {
      ...metadata,
      publisher: matchedPublisher ? organizationPublisher(matchedPublisher)
        : existingPublisher ? metadata.publisher! : organizationPublisher(defaultPublisher),
      copyright_holders: [holders[0] ?? defaultRightsHolder.title],
    },
    warnings,
  }
}

/** The four sections of the editor of a YOLO dataset, in order. */
export const YOLO_SECTIONS = [
  { id: 'overview', title: 'Overview & Core' },
  { id: 'credits', title: 'Credits & Rights' },
  { id: 'funding', title: 'Funding & Notes' },
  { id: 'documentation', title: 'Documentation' },
] as const

/** How many of what is needed to publish is there: the title, the description, a version newer than the last, a license and an author. */
export function yoloRequirements(metadata: YoloDataYamlMetadata, previousVersion: string | null | undefined): { ready: number; total: number } {
  const text = (value: string | null | undefined) => !!(value ?? '').trim()
  const checks = [
    text(metadata.title),
    text(metadata.description),
    text(metadata.version) && isNewerVersion(metadata.version, previousVersion),
    !licenseIsInvalid(metadata.license),
    metadata.authors.some((a) => !authorIsBlank(a)) && !metadata.authors.some(authorIsInvalid),
  ]
  return { ready: checks.filter(Boolean).length, total: checks.length }
}
