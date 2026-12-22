// YOLO only — what the documentation sections of data.yaml hold, and when they can be sent (kept out of the component files so they
// only export components).
import type { ProductAuthor, YoloAcquisition, YoloDataYamlMetadata, YoloGrant } from './types'

/** Whether a text says something. */
export const filled = (text: string | null | undefined) => !!(text ?? '').trim()

/** An address needs an at sign between two parts, like the backend's check. */
export const emailIsInvalid = (email: string | null | undefined) => {
  const text = (email ?? '').trim()
  if (!text) return false
  const parts = text.split('@')
  return parts.length !== 2 || !parts[0] || !parts[1]
}

/** The period ends before it starts (ISO dates read in order as text). */
export const periodIsInvalid = (acquisition: YoloAcquisition | null | undefined) => {
  const start = acquisition?.period?.start ?? ''
  const end = acquisition?.period?.end ?? ''
  return !!start && !!end && end < start
}

/** An annotator row left completely blank is dropped on save; one with an organization or ORCID but no name can't be saved. */
export const annotatorIsBlank = (a: ProductAuthor) => !filled(a.name) && !filled(a.affiliation) && !filled(a.orcid)
export const annotatorIsInvalid = (a: ProductAuthor) => !annotatorIsBlank(a) && !filled(a.name)

/** A grant row left completely blank is dropped on save; one with only the funder or only the code can't be saved. */
export const grantIsBlank = (g: YoloGrant) => !filled(g.funder_doi) && !filled(g.code) && !filled(g.funder) && !filled(g.title)
export const grantIsInvalid = (g: YoloGrant) => !grantIsBlank(g) && (!filled(g.funder_doi) || !filled(g.code))

/** Whether the documentation sections can be sent: no wrong email, no period that ends before it starts, no annotator without a name. */
export function documentationIsInvalid(value: YoloDataYamlMetadata): boolean {
  return emailIsInvalid(value.contact?.email) || periodIsInvalid(value.acquisition)
    || (value.annotation?.annotators ?? []).some(annotatorIsInvalid) || (value.grants ?? []).some(grantIsInvalid)
}

/** What is sent: a publication row left blank is dropped. */
export function documentationForSave(value: YoloDataYamlMetadata): YoloDataYamlMetadata {
  const annotators = (value.annotation?.annotators ?? []).filter((a) => !annotatorIsBlank(a))
    .map(({ orcid, ...rest }) => (filled(orcid) ? { ...rest, orcid: orcid!.trim() } : rest))
  return {
    ...value,
    ...(value.annotation ? { annotation: { ...value.annotation, annotators } } : {}),
    grants: (value.grants ?? []).filter((g) => !grantIsBlank(g)),
    related_publications: (value.related_publications ?? []).filter((p) => filled(p.citation) || filled(p.doi)),
  }
}

/** How many fields of the documentation section say something: what is written to the documents of the record. */
export function documentationFilled(value: YoloDataYamlMetadata): number {
  const acquisition = value.acquisition ?? {}
  const annotation = value.annotation ?? {}
  const usage = value.usage ?? {}
  const contact = value.contact ?? {}
  return [
    acquisition.description, acquisition.period?.start, acquisition.period?.end, annotation.tool, annotation.criteria,
    ...(annotation.annotators ?? []).map((a) => a.name), value.inclusion_criteria, value.preprocessing, value.limitations, value.intended_use, value.personal_data,
    value.known_biases, value.split_method,
    usage.yolo_version, usage.python, ...(usage.dependencies ?? []), usage.train_example, contact.name, contact.email,
  ].filter(filled).length + (value.related_publications ?? []).filter((p) => filled(p.citation)).length
}

/** How many fields of the funding and notes section say something. */
export function notesFilled(value: YoloDataYamlMetadata): number {
  return [value.funding, value.acknowledgements].filter(filled).length + (value.grants ?? []).filter((g) => !grantIsBlank(g)).length
}

