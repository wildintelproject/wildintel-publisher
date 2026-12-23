// The editor of an AI model's model.yaml: what the form holds and how it goes to the file (see AIModelAdapter).
import type { ModelCard, ProductAuthor, YoloGrant, YoloPublication } from './types'
import { emailIsInvalid, grantIsBlank, grantIsInvalid } from './yoloDocumentation'
import { authorIsBlank, authorIsInvalid, withoutBlankOrcid } from './yoloMetadata'

/** Suggested licenses of a model. There is no default: choosing one is the authors' decision. */
export const MODEL_LICENSES = ['AGPL-3.0', 'GPL-3.0', 'Apache-2.0', 'MIT', 'CC-BY-4.0', 'CC-BY-NC-4.0']

/** The four sections of the editor of a model, in order: the same as the editor of a dataset. */
export const MODEL_SECTIONS = [
  { id: 'overview', title: 'Overview & Core' },
  { id: 'credits', title: 'Credits & Rights' },
  { id: 'funding', title: 'Funding & Notes' },
  { id: 'documentation', title: 'Documentation' },
] as const

export interface ModelForm {
  title: string
  description: string
  version: string
  license: string
  authors: ProductAuthor[]
  task: string
  architecture: string
  framework: string
  input_size: string
  /** One class per line, in the order of their numbers. */
  classes: string
  /** One "name: value" per line. */
  metrics: string
  limitations: string
  training_dataset: string
  code_url: string
  code_license: string
  /** Words separated by commas. */
  keywords: string
  parameters: string
  intended_use: string
  out_of_scope: string
  ethics: string
  language: string
  grants: YoloGrant[]
  related_publications: YoloPublication[]
  /** The sections with several fields: each field as text (see SECTIONS). */
  base_model: Group
  artifact: Group
  training: Group
  evaluation: Group
  inference: Group
  usage: Group
  contact: Group
  /** Not edited here: kept as model.yaml has them. */
  publisher: ModelCard['publisher']
  copyright_holders: string[]
}

/** A section of model.yaml with its fields as text: a list as words separated by commas or one per line, a mapping as "name: value" lines. */
export type Group = Record<string, string>
export type GroupName = 'base_model' | 'artifact' | 'training' | 'evaluation' | 'inference' | 'usage' | 'contact'

/** The fields of each section: plain texts, lists (one per line or separated by commas) and mappings (name: value per line). */
export const SECTIONS: Record<GroupName, { texts: string[]; lines?: string[]; commas?: string[]; mappings?: string[]; nested?: string[] }> = {
  base_model: { texts: ['name', 'url', 'license'] },
  artifact: { texts: ['precision', 'flops', 'date'] },
  training: {
    texts: ['methodology', 'epochs', 'duration', 'hardware', 'seed', 'code_commit', 'optimizer', 'scheduler', 'split_strategy', 'augmentation', 'checkpoint_criterion'],
    mappings: ['hyperparameters', 'library_versions'],
  },
  evaluation: {
    texts: ['dataset', 'images', 'objects', 'thresholds', 'inference_time', 'hardware', 'framework_version', 'comparison', 'notes'],
    nested: ['per_class'],
  },
  inference: { texts: ['preprocessing', 'normalization', 'resize', 'confidence_threshold', 'iou_threshold', 'nms', 'output_format'] },
  usage: {
    texts: ['python', 'pytorch', 'cuda', 'min_gpu', 'ram', 'vram', 'cpu', 'inference_example'],
    lines: ['dependencies'], commas: ['operating_systems', 'compatible_frameworks'],
  },
  contact: { texts: ['name', 'email'] },
}

const lines = (text: string) => text.split('\n').map((line) => line.trim()).filter(Boolean)
const words = (text: string) => text.split(',').map((word) => word.trim()).filter(Boolean)

/** "name: value" lines to a mapping; a line without a name is left out. */
const mappingOf = (text: string): Record<string, string> => Object.fromEntries(lines(text).filter((l) => l.indexOf(':') > 0).map((line) => {
  const at = line.indexOf(':')
  return [line.slice(0, at).trim(), line.slice(at + 1).trim()]
}))
const textOfMapping = (mapping: Record<string, string> | undefined) => Object.entries(mapping ?? {}).map(([k, v]) => `${k}: ${v}`).join('\n')
/** Per class: one "class: metric=value, metric=value" line. */
const perClassOf = (text: string): Record<string, Record<string, string>> => Object.fromEntries(Object.entries(mappingOf(text)).map(([name, rest]) => [
  name, Object.fromEntries(words(rest).filter((w) => w.indexOf('=') > 0).map((w) => [w.slice(0, w.indexOf('=')).trim(), w.slice(w.indexOf('=') + 1).trim()])),
]))
const textOfPerClass = (perClass: Record<string, Record<string, string>> | undefined) =>
  Object.entries(perClass ?? {}).map(([name, values]) => `${name}: ${Object.entries(values).map(([k, v]) => `${k}=${v}`).join(', ')}`).join('\n')

function groupOfCard(name: GroupName, source: unknown): Group {
  const data = (source ?? {}) as Record<string, unknown>
  const spec = SECTIONS[name]
  const group: Group = {}
  for (const key of spec.texts) group[key] = data[key] == null ? '' : String(data[key])
  for (const key of spec.lines ?? []) group[key] = ((data[key] as string[] | undefined) ?? []).join('\n')
  for (const key of spec.commas ?? []) group[key] = ((data[key] as string[] | undefined) ?? []).join(', ')
  for (const key of spec.mappings ?? []) group[key] = textOfMapping(data[key] as Record<string, string> | undefined)
  for (const key of spec.nested ?? []) group[key] = textOfPerClass(data[key] as Record<string, Record<string, string>> | undefined)
  return group
}

/** The section as model.yaml takes it, or null if nothing is written in it. */
function groupForSave(name: GroupName, group: Group): Record<string, unknown> | null {
  const spec = SECTIONS[name]
  const out: Record<string, unknown> = {}
  for (const key of spec.texts) if (group[key]?.trim()) out[key] = group[key].trim()
  for (const key of spec.lines ?? []) if (lines(group[key] ?? '').length) out[key] = lines(group[key])
  for (const key of spec.commas ?? []) if (words(group[key] ?? '').length) out[key] = words(group[key])
  for (const key of spec.mappings ?? []) if (Object.keys(mappingOf(group[key] ?? '')).length) out[key] = mappingOf(group[key])
  for (const key of spec.nested ?? []) if (Object.keys(perClassOf(group[key] ?? '')).length) out[key] = perClassOf(group[key])
  return Object.keys(out).length ? out : null
}

/** How many fields of a section have something written. */
export function groupFilled(group: Group): number {
  return Object.values(group).filter((value) => value.trim()).length
}

export function formOfCard(card: ModelCard): ModelForm {
  return {
    title: card.title ?? '', description: card.description ?? '', version: card.version ?? '', license: card.license ?? '',
    authors: card.authors?.length ? card.authors.map((a) => ({ name: a.name ?? '', given_names: a.given_names ?? '', family_names: a.family_names ?? '', affiliation: a.affiliation ?? '', orcid: a.orcid ?? '', ror: a.ror ?? '' })) : [{ name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }],
    task: card.task ?? '', architecture: card.architecture ?? '', framework: card.framework ?? '', input_size: card.input_size ?? '',
    classes: (card.classes ?? []).join('\n'),
    metrics: Object.entries(card.metrics ?? {}).map(([name, value]) => `${name}: ${value}`).join('\n'),
    limitations: card.limitations ?? '', training_dataset: card.training_dataset ?? '', code_url: card.code_url ?? '', code_license: card.code_license ?? '',
    keywords: (card.keywords ?? []).join(', '),
    parameters: card.parameters ?? '', intended_use: card.intended_use ?? '', out_of_scope: card.out_of_scope ?? '', ethics: card.ethics ?? '',
    language: card.language ?? '',
    grants: (card.grants ?? []).map((g) => ({ funder_doi: g.funder_doi ?? '', code: g.code ?? '', funder: g.funder ?? '', title: g.title ?? '' })),
    related_publications: (card.related_publications ?? []).map((p) => ({ citation: p.citation ?? '', doi: p.doi ?? '' })),
    base_model: groupOfCard('base_model', card.base_model), artifact: groupOfCard('artifact', card.artifact),
    training: groupOfCard('training', card.training), evaluation: groupOfCard('evaluation', card.evaluation),
    inference: groupOfCard('inference', card.inference), usage: groupOfCard('usage', card.usage), contact: groupOfCard('contact', card.contact),
    publisher: card.publisher ?? null, copyright_holders: card.copyright_holders ?? [],
  }
}

export function cardOfForm(form: ModelForm): ModelCard {
  const text = (value: string) => value.trim() || null
  return {
    title: text(form.title), description: text(form.description), version: text(form.version), license: text(form.license),
    authors: form.authors.filter((a) => !authorIsBlank(a)).map(withoutBlankOrcid),
    publisher: form.publisher, copyright_holders: form.copyright_holders,
    task: text(form.task), architecture: text(form.architecture), framework: text(form.framework), input_size: text(form.input_size),
    classes: lines(form.classes),
    metrics: Object.fromEntries(lines(form.metrics).map((line) => {
      const at = line.indexOf(':')
      return [line.slice(0, at).trim(), line.slice(at + 1).trim()]
    })),
    limitations: text(form.limitations), training_dataset: text(form.training_dataset), code_url: text(form.code_url), code_license: text(form.code_license),
    keywords: words(form.keywords),
    parameters: text(form.parameters), intended_use: text(form.intended_use), out_of_scope: text(form.out_of_scope), ethics: text(form.ethics),
    language: text(form.language),
    grants: form.grants.filter((g) => !grantIsBlank(g)).map((g) => ({ funder_doi: g.funder_doi?.trim(), code: g.code?.trim(), ...(g.funder?.trim() ? { funder: g.funder.trim() } : {}), ...(g.title?.trim() ? { title: g.title.trim() } : {}) })),
    related_publications: form.related_publications.filter((p) => p.citation.trim()).map((p) => ({ citation: p.citation.trim(), ...(p.doi?.trim() ? { doi: p.doi.trim() } : {}) })),
    base_model: groupForSave('base_model', form.base_model), artifact: groupForSave('artifact', form.artifact),
    training: groupForSave('training', form.training), evaluation: groupForSave('evaluation', form.evaluation),
    inference: groupForSave('inference', form.inference), usage: groupForSave('usage', form.usage),
    contact: groupForSave('contact', form.contact),
  } as ModelCard
}

const isWeb = (value: string) => /^https?:\/\/\S+$/.test(value.trim())

/** What is wrong with each field that has something wrong, as the backend would refuse it. */
export function modelFormProblems(form: ModelForm): Partial<Record<'metrics' | 'training_dataset' | 'code_url' | 'contact_email' | 'base_model_url' | 'grants', string>> {
  const problems: ReturnType<typeof modelFormProblems> = {}
  if (lines(form.metrics).some((line) => line.indexOf(':') < 1)) problems.metrics = 'Write each one as name: value.'
  const dataset = form.training_dataset.trim()
  if (dataset && !isWeb(dataset) && !/^10\.\d{4,9}\/\S+$/.test(dataset)) problems.training_dataset = 'A DOI (10.…/…) or a web address (https://…).'
  if (form.code_url.trim() && !isWeb(form.code_url)) problems.code_url = 'A web address (https://…).'
  if (emailIsInvalid(form.contact.email)) problems.contact_email = 'An email address, such as name@example.org.'
  if ((form.base_model.url ?? '').trim() && !isWeb(form.base_model.url)) problems.base_model_url = 'A web address (https://…).'
  if (form.grants.some(grantIsInvalid)) problems.grants = 'Each grant needs the DOI of its funder and its code.'
  return problems
}

/** Whether everything publishing needs is there and nothing is wrong. */
export function modelFormComplete(form: ModelForm): boolean {
  return [form.title, form.description, form.version, form.license].every((value) => value.trim())
    && form.authors.some((a) => !authorIsBlank(a)) && !form.authors.some(authorIsInvalid)
    && Object.keys(modelFormProblems(form)).length === 0
}
