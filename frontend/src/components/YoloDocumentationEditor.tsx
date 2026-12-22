import { useState } from 'react'
import type { ReactNode } from 'react'
import type {
  ProductAuthor, YoloAcquisition, YoloAnnotation, YoloContact, YoloDataYamlMetadata, YoloGrant, YoloPublication, YoloUsage,
} from '../types'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1.5'
const iconBtn = 'w-9 h-9 flex items-center justify-center text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-30 disabled:cursor-not-allowed'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors'

/** Whether a text says something. */
const filled = (text: string | null | undefined) => !!(text ?? '').trim()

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

function Field({ id, label, hint, children }: { id: string; label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">{label}</label>
      {children}
      {hint && <p className={hintClass}>{hint}</p>}
    </div>
  )
}

interface Props {
  value: YoloDataYamlMetadata
  onChange: (value: YoloDataYamlMetadata) => void
}

/** The optional documentation sections of data.yaml: what is filled in is written to the record's documents, nothing else. */
export default function YoloDocumentationEditor({ value, onChange }: Props) {
  const [open, setOpen] = useState(false)
  const set = <K extends keyof YoloDataYamlMetadata>(key: K, fieldValue: YoloDataYamlMetadata[K]) => onChange({ ...value, [key]: fieldValue })
  const acquisition: YoloAcquisition = value.acquisition ?? {}
  const annotation: YoloAnnotation = value.annotation ?? {}
  const usage: YoloUsage = value.usage ?? {}
  const contact: YoloContact = value.contact ?? {}
  const publications: YoloPublication[] = value.related_publications ?? []
  const grants = value.grants ?? []
  const setGrant = (index: number, key: keyof YoloGrant, fieldValue: string) =>
    set('grants', grants.map((g, i) => (i === index ? { ...g, [key]: fieldValue } : g)))
  const annotators = annotation.annotators ?? []
  const setAnnotators = (list: ProductAuthor[]) => set('annotation', { ...annotation, annotators: list })
  const setAnnotator = (index: number, key: keyof ProductAuthor, fieldValue: string) =>
    setAnnotators(annotators.map((a, i) => (i === index ? { ...a, [key]: fieldValue } : a)))
  const moveAnnotator = (from: number, to: number) => {
    if (to < 0 || to >= annotators.length) return
    const list = [...annotators]
    list.splice(to, 0, list.splice(from, 1)[0])
    setAnnotators(list)
  }
  const lines = (list: string[] | undefined) => (list ?? []).join('\n')
  const toLines = (text: string) => text.split('\n')
  const setPublication = (index: number, key: keyof YoloPublication, fieldValue: string) =>
    set('related_publications', publications.map((p, i) => (i === index ? { ...p, [key]: fieldValue } : p)))
  const sections = [
    acquisition.description, acquisition.period?.start, acquisition.period?.end, annotation.tool, annotation.criteria,
    ...annotators.map((a) => a.name), value.inclusion_criteria, value.preprocessing, value.limitations, usage.yolo_version,
    usage.python, ...(usage.dependencies ?? []), usage.train_example, contact.name, contact.email, value.language,
  ].filter(filled).length + grants.filter((g) => !grantIsBlank(g)).length + publications.filter((p) => filled(p.citation)).length

  return (
    <section className="p-6 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/40">
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          <h5 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
            Documentation <span className="ml-2 text-sm font-normal text-zinc-500 dark:text-zinc-400">Optional</span>
          </h5>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-0.5">
            {sections > 0
              ? `${sections} field${sections === 1 ? '' : 's'} filled in. They are written to the documents of the record.`
              : 'Nothing added. Only the data dictionary, the quality report and the metadata are written, from your files.'}
          </p>
        </div>
        <button
          type="button" className="w-9 h-9 flex items-center justify-center text-sm border border-zinc-300 dark:border-zinc-600 rounded-lg"
          aria-expanded={open} aria-label={open ? 'Hide documentation' : 'Show documentation'} onClick={() => setOpen(!open)}
        >
          {open ? '⌃' : '⌄'}
        </button>
      </div>
      {open && (
        <div className="mt-5 space-y-5">
          <Field id="yolo-acquisition" label="How the data was acquired" hint="Cameras, sensors, external sources, synthetic generation… You can use Markdown.">
            <textarea
              id="yolo-acquisition" rows={3} className={inputClass} value={acquisition.description ?? ''}
              onChange={(e) => set('acquisition', { ...acquisition, description: e.target.value })}
            />
          </Field>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field id="yolo-period-start" label="Acquired from">
              <input
                id="yolo-period-start" type="date" className={inputClass} value={acquisition.period?.start ?? ''}
                onChange={(e) => set('acquisition', { ...acquisition, period: { ...acquisition.period, start: e.target.value } })}
              />
            </Field>
            <Field id="yolo-period-end" label="Acquired until" hint={periodIsInvalid(value.acquisition) ? 'The end is before the start.' : undefined}>
              <input
                id="yolo-period-end" type="date" className={inputClass} value={acquisition.period?.end ?? ''}
                aria-invalid={periodIsInvalid(value.acquisition)}
                onChange={(e) => set('acquisition', { ...acquisition, period: { ...acquisition.period, end: e.target.value } })}
              />
            </Field>
          </div>
          <Field id="yolo-annotation-tool" label="Annotation tool">
            <input
              id="yolo-annotation-tool" className={inputClass} value={annotation.tool ?? ''}
              onChange={(e) => set('annotation', { ...annotation, tool: e.target.value })}
            />
          </Field>
          <Field id="yolo-annotation-criteria" label="Annotation criteria" hint="What counts as an object, how a box is drawn, how doubtful cases are decided.">
            <textarea
              id="yolo-annotation-criteria" rows={3} className={inputClass} value={annotation.criteria ?? ''}
              onChange={(e) => set('annotation', { ...annotation, criteria: e.target.value })}
            />
          </Field>
          <div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">Annotators</p>
            <p className={hintClass}>Who labelled the images. Listed in this order in the annotation guidelines. They are published as written.</p>
            <div className="space-y-3 mt-3">
              {annotators.map((person, i) => (
                <div key={i} className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900/40">
                  <div className="flex items-center gap-3 mb-3">
                    <p className="flex-1 text-sm font-semibold text-zinc-800 dark:text-zinc-200">Annotator {i + 1}</p>
                    <button type="button" className={iconBtn} aria-label={`Move annotator ${i + 1} up`} disabled={i === 0} onClick={() => moveAnnotator(i, i - 1)}>↑</button>
                    <button type="button" className={iconBtn} aria-label={`Move annotator ${i + 1} down`} disabled={i === annotators.length - 1} onClick={() => moveAnnotator(i, i + 1)}>↓</button>
                    <button type="button" className={iconBtn} aria-label={`Remove annotator ${i + 1}`} onClick={() => setAnnotators(annotators.filter((_, j) => j !== i))}>✕</button>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Name</span>
                      <input
                        aria-label={`Annotator ${i + 1} name`} aria-invalid={annotatorIsInvalid(person)}
                        className={`${inputClass} ${annotatorIsInvalid(person) ? 'border-red-500 dark:border-red-500' : ''}`}
                        value={person.name ?? ''} onChange={(e) => setAnnotator(i, 'name', e.target.value)}
                      />
                    </div>
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Organization</span>
                      <input
                        aria-label={`Annotator ${i + 1} affiliation`} className={inputClass}
                        value={person.affiliation ?? ''} onChange={(e) => setAnnotator(i, 'affiliation', e.target.value)}
                      />
                    </div>
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">ORCID</span>
                      <input
                        aria-label={`Annotator ${i + 1} ORCID`} className={`${inputClass} font-mono`} placeholder="0000-0002-1825-0097"
                        value={person.orcid ?? ''} onChange={(e) => setAnnotator(i, 'orcid', e.target.value)}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
            {annotators.some(annotatorIsInvalid) && <p className="text-xs text-red-600 dark:text-red-400 mt-2">Every annotator needs a name.</p>}
            <button type="button" className={`${btnOutline} font-semibold mt-3`} onClick={() => setAnnotators([...annotators, { name: '', affiliation: '' }])}>
              + Add annotator
            </button>
          </div>
          <Field id="yolo-inclusion" label="Inclusion and exclusion criteria" hint="Which images and objects were kept, and which were left out.">
            <textarea
              id="yolo-inclusion" rows={3} className={inputClass} value={value.inclusion_criteria ?? ''}
              onChange={(e) => set('inclusion_criteria', e.target.value)}
            />
          </Field>
          <Field id="yolo-preprocessing" label="Preprocessing" hint="Resizing, normalization, removal of duplicates, other changes.">
            <textarea
              id="yolo-preprocessing" rows={3} className={inputClass} value={value.preprocessing ?? ''}
              onChange={(e) => set('preprocessing', e.target.value)}
            />
          </Field>
          <Field id="yolo-limitations" label="Limitations" hint="When the dataset should not be used or generalized.">
            <textarea
              id="yolo-limitations" rows={3} className={inputClass} value={value.limitations ?? ''}
              onChange={(e) => set('limitations', e.target.value)}
            />
          </Field>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field id="yolo-version" label="YOLO version">
              <input
                id="yolo-version" className={inputClass} value={usage.yolo_version ?? ''} placeholder="ultralytics >= 8.3"
                onChange={(e) => set('usage', { ...usage, yolo_version: e.target.value })}
              />
            </Field>
            <Field id="yolo-python" label="Python version">
              <input
                id="yolo-python" className={inputClass} value={usage.python ?? ''} placeholder=">=3.10"
                onChange={(e) => set('usage', { ...usage, python: e.target.value })}
              />
            </Field>
          </div>
          <Field id="yolo-dependencies" label="Dependencies" hint="One per line.">
            <textarea
              id="yolo-dependencies" rows={2} className={inputClass} value={lines(usage.dependencies)}
              onChange={(e) => set('usage', { ...usage, dependencies: toLines(e.target.value) })}
            />
          </Field>
          <Field id="yolo-train" label="Training example" hint="A command that trains on the dataset.">
            <input
              id="yolo-train" className={inputClass} value={usage.train_example ?? ''}
              onChange={(e) => set('usage', { ...usage, train_example: e.target.value })}
            />
          </Field>
          <div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Related publications</p>
            {publications.map((publication, index) => (
              <div key={index} className="flex gap-2 mb-2">
                <input
                  aria-label={`Citation of publication ${index + 1}`} className={inputClass} placeholder="Citation"
                  value={publication.citation} onChange={(e) => setPublication(index, 'citation', e.target.value)}
                />
                <input
                  aria-label={`DOI of publication ${index + 1}`} className={`${inputClass} max-w-[14rem]`} placeholder="DOI"
                  value={publication.doi ?? ''} onChange={(e) => setPublication(index, 'doi', e.target.value)}
                />
                <button
                  type="button" className={btnOutline} aria-label={`Remove publication ${index + 1}`}
                  onClick={() => set('related_publications', publications.filter((_, i) => i !== index))}
                >
                  ✕
                </button>
              </div>
            ))}
            <button type="button" className={btnOutline} onClick={() => set('related_publications', [...publications, { citation: '', doi: '' }])}>
              Add a publication
            </button>
          </div>
          <Field id="yolo-language" label="Language" hint="Of the documentation and the data: three letters (ISO 639-3), such as eng or spa. “en” also works.">
            <input
              id="yolo-language" className={`${inputClass} font-mono max-w-40`} placeholder="eng" value={value.language ?? ''}
              onChange={(e) => set('language', e.target.value)}
            />
          </Field>
          <div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">Grants</p>
            <p className={hintClass}>
              The grants that funded the dataset. Zenodo links the record to them by the DOI of the funder, such as
              10.13039/501100000780 for the European Commission, and the code of the grant.
            </p>
            <div className="space-y-3 mt-3">
              {grants.map((grant, i) => (
                <div key={i} className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900/40">
                  <div className="flex items-center gap-3 mb-3">
                    <p className="flex-1 text-sm font-semibold text-zinc-800 dark:text-zinc-200">Grant {i + 1}</p>
                    <button type="button" className={iconBtn} aria-label={`Remove grant ${i + 1}`} onClick={() => set('grants', grants.filter((_, j) => j !== i))}>✕</button>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">DOI of the funder</span>
                      <input
                        aria-label={`Grant ${i + 1} funder DOI`} aria-invalid={grantIsInvalid(grant)} placeholder="10.13039/501100000780"
                        className={`${inputClass} font-mono ${grantIsInvalid(grant) && !filled(grant.funder_doi) ? 'border-red-500 dark:border-red-500' : ''}`}
                        value={grant.funder_doi ?? ''} onChange={(e) => setGrant(i, 'funder_doi', e.target.value)}
                      />
                    </div>
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Code of the grant</span>
                      <input
                        aria-label={`Grant ${i + 1} code`} aria-invalid={grantIsInvalid(grant)}
                        className={`${inputClass} font-mono ${grantIsInvalid(grant) && !filled(grant.code) ? 'border-red-500 dark:border-red-500' : ''}`}
                        value={grant.code ?? ''} onChange={(e) => setGrant(i, 'code', e.target.value)}
                      />
                    </div>
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Funder</span>
                      <input
                        aria-label={`Grant ${i + 1} funder`} className={inputClass} placeholder="European Commission"
                        value={grant.funder ?? ''} onChange={(e) => setGrant(i, 'funder', e.target.value)}
                      />
                    </div>
                    <div>
                      <span className="block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5">Project</span>
                      <input
                        aria-label={`Grant ${i + 1} project`} className={inputClass}
                        value={grant.title ?? ''} onChange={(e) => setGrant(i, 'title', e.target.value)}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
            {grants.some(grantIsInvalid) && <p className="text-xs text-red-600 dark:text-red-400 mt-2">Every grant needs the DOI of its funder and its code.</p>}
            <button type="button" className={`${btnOutline} font-semibold mt-3`} onClick={() => set('grants', [...grants, { funder_doi: '', code: '' }])}>
              + Add grant
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field id="yolo-contact-name" label="Contact name">
              <input
                id="yolo-contact-name" className={inputClass} value={contact.name ?? ''}
                onChange={(e) => set('contact', { ...contact, name: e.target.value })}
              />
            </Field>
            <Field id="yolo-contact-email" label="Contact email" hint={emailIsInvalid(contact.email) ? 'This is not an email address.' : undefined}>
              <input
                id="yolo-contact-email" type="email" className={inputClass} value={contact.email ?? ''}
                aria-invalid={emailIsInvalid(contact.email)}
                onChange={(e) => set('contact', { ...contact, email: e.target.value })}
              />
            </Field>
          </div>
        </div>
      )}
    </section>
  )
}
