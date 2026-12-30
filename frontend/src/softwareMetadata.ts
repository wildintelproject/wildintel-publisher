// The editor of the metadata of a software application: what the form holds and how it goes to metadata.json (see ProductMetadata).
import type { DatapackageSummary, ProductAuthor, ProductContributor, ProductRelatedWork, YoloGrant, YoloPublication } from './types'
import { authorIsBlank, withoutBlankOrcid } from './yoloMetadata'
import { grantIsBlank, grantIsInvalid } from './yoloDocumentation'

/** The roles of a contributor and the relations and kinds of a related work are those of the DataCite Metadata Schema. */
export const CONTRIBUTOR_TYPES: ProductContributor['type'][] = [
  'ProjectLeader', 'RightsHolder', 'ContactPerson', 'HostingInstitution', 'Sponsor', 'ProjectManager', 'ProjectMember', 'Researcher',
  'ResearchGroup', 'DataCurator', 'DataManager', 'Distributor', 'Editor', 'Producer', 'Supervisor', 'WorkPackageLeader', 'Other',
]
export const RELATION_TYPES: ProductRelatedWork['relation'][] = [
  'isSupplementedBy', 'isSupplementTo', 'isDocumentedBy', 'documents', 'references', 'isReferencedBy', 'cites', 'isCitedBy',
  'isDerivedFrom', 'isSourceOf', 'requires', 'isRequiredBy', 'isDescribedBy', 'describes', 'isPartOf', 'hasPart', 'isIdenticalTo',
  'isNewVersionOf', 'isPreviousVersionOf', 'isVersionOf', 'hasVersion', 'continues', 'isContinuedBy', 'compiles', 'isCompiledBy',
  'isVariantFormOf', 'isOriginalFormOf', 'isAlternateIdentifier', 'isReviewedBy', 'reviews', 'isObsoletedBy', 'obsoletes',
]
export const RESOURCE_TYPES: ProductRelatedWork['resource_type'][] = [
  'dataset', 'model', 'publication', 'software', 'image', 'video', 'poster', 'presentation', 'lesson', 'physicalobject', 'other',
]

export interface SoftwareForm {
  title: string
  description: string
  license: string
  homepage: string
  repository_code: string
  documentation_url: string
  issue_tracker: string
  development_status: string
  language: string
  /** Words separated by commas. */
  keywords: string
  programming_languages: string
  operating_systems: string
  /** One per line. */
  requirements: string
  /** Words separated by commas. */
  runtime_platform: string
  application_category: string
  /** One per line. */
  hardware: string
  build_instructions: string
  continuous_integration: string
  installation: string
  usage: string
  contributing: string
  release_notes: string
  authors: ProductAuthor[]
  contact: string
  contributors: ProductContributor[]
  grants: YoloGrant[]
  references: YoloPublication[]
  related_works: ProductRelatedWork[]
}

/** The three sections of the editor, in order. */
export const SOFTWARE_SECTIONS = [
  { id: 'overview', title: 'Overview & Core' },
  { id: 'credits', title: 'Credits & Rights' },
  { id: 'related', title: 'Funding & Related works' },
] as const

const words = (text: string) => text.split(',').map((word) => word.trim()).filter(Boolean)
const lines = (text: string) => text.split('\n').map((line) => line.trim()).filter(Boolean)
const isWeb = (value: string) => /^https?:\/\/\S+$/.test(value.trim())

export function formOfSummary(summary: DatapackageSummary): SoftwareForm {
  return {
    title: summary.title ?? '', description: summary.description ?? '', license: summary.license?.id ?? '',
    homepage: summary.homepage ?? '', repository_code: summary.repository_code ?? '', documentation_url: summary.documentation_url ?? '',
    issue_tracker: summary.issue_tracker ?? '', development_status: summary.development_status ?? '', language: summary.language ?? '',
    keywords: (summary.keywords ?? []).join(', '), programming_languages: (summary.programming_languages ?? []).join(', '),
    operating_systems: (summary.operating_systems ?? []).join(', '), requirements: (summary.requirements ?? []).join('\n'),
    runtime_platform: (summary.runtime_platform ?? []).join(', '), application_category: summary.application_category ?? '',
    hardware: (summary.hardware ?? []).join('\n'), build_instructions: summary.build_instructions ?? '',
    continuous_integration: summary.continuous_integration ?? '', installation: summary.installation ?? '', usage: summary.usage ?? '',
    contributing: summary.contributing ?? '', release_notes: summary.release_notes ?? '',
    authors: (summary.authors?.length ? summary.authors : [{ name: '' }]).map((a) => ({ name: a.name ?? '', given_names: a.given_names ?? '', family_names: a.family_names ?? '', affiliation: a.affiliation ?? '', orcid: a.orcid ?? '', ror: a.ror ?? '' })),
    contact: (summary.contact ?? []).map((c) => c.name).join('\n'),
    contributors: (summary.contributors ?? []).map((c) => ({ name: c.name, type: c.type, affiliation: c.affiliation ?? '', orcid: c.orcid ?? '' })),
    grants: (summary.grants ?? []).map((g) => ({ funder_doi: g.funder_doi ?? '', code: g.code ?? '', funder: g.funder ?? '', title: g.title ?? '' })),
    references: (summary.references ?? []).map((r) => ({ citation: r.citation ?? '', doi: r.doi ?? '' })),
    related_works: summary.related_works ?? [],
  }
}

/** What is sent to complete-metadata: the lists as they are now, so that one emptied is emptied. */
export function updatesOfForm(form: SoftwareForm) {
  const text = (value: string) => value.trim()
  return {
    title: text(form.title), description: text(form.description),
    ...(text(form.license) ? { license: { id: text(form.license), name: text(form.license), url: '' } } : {}),
    homepage: text(form.homepage), repository_code: text(form.repository_code), documentation_url: text(form.documentation_url),
    issue_tracker: text(form.issue_tracker), development_status: text(form.development_status), language: text(form.language),
    keywords: words(form.keywords), programming_languages: words(form.programming_languages), operating_systems: words(form.operating_systems),
    requirements: lines(form.requirements),
    runtime_platform: words(form.runtime_platform), application_category: text(form.application_category), hardware: lines(form.hardware),
    build_instructions: text(form.build_instructions), continuous_integration: text(form.continuous_integration),
    installation: text(form.installation), usage: text(form.usage), contributing: text(form.contributing), release_notes: text(form.release_notes),
    authors: form.authors.filter((a) => !authorIsBlank(a)).map(withoutBlankOrcid),
    contact: lines(form.contact).map((name) => ({ name })),
    contributors: form.contributors.filter((c) => c.name.trim()).map((c) => ({
      name: c.name.trim(), type: c.type, ...(c.affiliation?.trim() ? { affiliation: c.affiliation.trim() } : {}), ...(c.orcid?.trim() ? { orcid: c.orcid.trim() } : {}),
    })),
    grants: form.grants.filter((g) => !grantIsBlank(g)).map((g) => ({
      funder_doi: g.funder_doi?.trim() ?? '', code: g.code?.trim() ?? '', ...(g.funder?.trim() ? { funder: g.funder.trim() } : {}), ...(g.title?.trim() ? { title: g.title.trim() } : {}),
    })),
    references: form.references.filter((r) => r.citation.trim()).map((r) => ({ citation: r.citation.trim(), ...(r.doi?.trim() ? { doi: r.doi.trim() } : {}) })),
    related_works: form.related_works.filter((w) => w.identifier.trim()).map((w) => ({ ...w, identifier: w.identifier.trim() })),
  }
}

type Problem = 'homepage' | 'repository_code' | 'documentation_url' | 'issue_tracker' | 'grants'

/** What is wrong with each field that has something wrong, as the backend would refuse it. */
export function softwareFormProblems(form: SoftwareForm): Partial<Record<Problem, string>> {
  const problems: Partial<Record<Problem, string>> = {}
  for (const key of ['homepage', 'repository_code', 'documentation_url', 'issue_tracker'] as const) {
    if (form[key].trim() && !isWeb(form[key])) problems[key] = 'A web address (https://…).'
  }
  if (form.grants.some(grantIsInvalid)) problems.grants = 'Each grant needs the DOI of its funder and its code.'
  return problems
}

/** How many fields of a section have something written (the first section is the one that is always there). */
export function softwareSectionFilled(form: SoftwareForm, section: number): number {
  const count = (...values: string[]) => values.filter((v) => v.trim()).length
  if (section === 0) return count(form.keywords, form.language, form.programming_languages, form.operating_systems, form.requirements, form.documentation_url, form.issue_tracker, form.development_status,
    form.runtime_platform, form.application_category, form.hardware, form.build_instructions, form.continuous_integration,
    form.installation, form.usage, form.contributing, form.release_notes)
  if (section === 1) return lines(form.contact).length + form.contributors.length
  return form.grants.length + form.references.length + form.related_works.length
}
