// The editor of an AI model's model.yaml: what the form holds and how it goes to the file (see AIModelAdapter).
import type { ModelCard, ProductAuthor } from './types'
import { withoutBlankOrcid } from './yoloMetadata'

/** Suggested licenses of a model. There is no default: choosing one is the authors' decision. */
export const MODEL_LICENSES = ['AGPL-3.0', 'GPL-3.0', 'Apache-2.0', 'MIT', 'CC-BY-4.0', 'CC-BY-NC-4.0']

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
  /** Words separated by commas. */
  keywords: string
  /** Not edited here: kept as model.yaml has them. */
  publisher: ModelCard['publisher']
  copyright_holders: string[]
}

const lines = (text: string) => text.split('\n').map((line) => line.trim()).filter(Boolean)

export function formOfCard(card: ModelCard): ModelForm {
  return {
    title: card.title ?? '', description: card.description ?? '', version: card.version ?? '', license: card.license ?? '',
    authors: card.authors?.length ? card.authors.map((a) => ({ name: a.name ?? '', affiliation: a.affiliation ?? '', orcid: a.orcid ?? '' })) : [{ name: '', affiliation: '', orcid: '' }],
    task: card.task ?? '', architecture: card.architecture ?? '', framework: card.framework ?? '', input_size: card.input_size ?? '',
    classes: (card.classes ?? []).join('\n'),
    metrics: Object.entries(card.metrics ?? {}).map(([name, value]) => `${name}: ${value}`).join('\n'),
    limitations: card.limitations ?? '', training_dataset: card.training_dataset ?? '', code_url: card.code_url ?? '',
    keywords: (card.keywords ?? []).join(', '),
    publisher: card.publisher ?? null, copyright_holders: card.copyright_holders ?? [],
  }
}

export function cardOfForm(form: ModelForm): ModelCard {
  const text = (value: string) => value.trim() || null
  return {
    title: text(form.title), description: text(form.description), version: text(form.version), license: text(form.license),
    authors: form.authors.filter((a) => a.name?.trim()).map(withoutBlankOrcid),
    publisher: form.publisher, copyright_holders: form.copyright_holders,
    task: text(form.task), architecture: text(form.architecture), framework: text(form.framework), input_size: text(form.input_size),
    classes: lines(form.classes),
    metrics: Object.fromEntries(lines(form.metrics).map((line) => {
      const at = line.indexOf(':')
      return [line.slice(0, at).trim(), line.slice(at + 1).trim()]
    })),
    limitations: text(form.limitations), training_dataset: text(form.training_dataset), code_url: text(form.code_url),
    keywords: form.keywords.split(',').map((word) => word.trim()).filter(Boolean),
  }
}

const isWeb = (value: string) => /^https?:\/\/\S+$/.test(value.trim())

/** What is wrong with each field that has something wrong, as the backend would refuse it. */
export function modelFormProblems(form: ModelForm): Partial<Record<'metrics' | 'training_dataset' | 'code_url', string>> {
  const problems: ReturnType<typeof modelFormProblems> = {}
  if (lines(form.metrics).some((line) => line.indexOf(':') < 1)) problems.metrics = 'Write each one as name: value.'
  const dataset = form.training_dataset.trim()
  if (dataset && !isWeb(dataset) && !/^10\.\d{4,9}\/\S+$/.test(dataset)) problems.training_dataset = 'A DOI (10.…/…) or a web address (https://…).'
  if (form.code_url.trim() && !isWeb(form.code_url)) problems.code_url = 'A web address (https://…).'
  return problems
}

/** Whether everything publishing needs is there and nothing is wrong. */
export function modelFormComplete(form: ModelForm): boolean {
  return [form.title, form.description, form.version, form.license].every((value) => value.trim())
    && form.authors.some((a) => a.name?.trim())
    && Object.keys(modelFormProblems(form)).length === 0
}
