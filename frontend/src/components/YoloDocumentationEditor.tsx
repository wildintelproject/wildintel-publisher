import type { ReactNode } from 'react'
import type {
  ProductAuthor, YoloAcquisition, YoloAnnotation, YoloContact, YoloDataYamlMetadata, YoloGrant, YoloPublication, YoloUsage,
} from '../types'
import {
  annotatorIsInvalid, documentationFilled, emailIsInvalid, filled, grantIsInvalid, periodIsInvalid,
} from '../yoloDocumentation'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1.5'
const iconBtn = 'w-9 h-9 flex items-center justify-center text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-30 disabled:cursor-not-allowed'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors'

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

const groupTitle = 'text-base font-semibold text-zinc-900 dark:text-zinc-100'
const groupClass = 'space-y-5 pt-6 mt-6 border-t border-zinc-200 dark:border-zinc-700 first:pt-0 first:mt-0 first:border-0'
const labelClass = 'block text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1.5'

/** The language of the record: three letters, or one of the usual two. */
/** What the record-level fields of any editor hold: a dataset's data.yaml and a model's model.yaml alike. */
interface RecordFields { language?: string | null; grants?: YoloGrant[] | null }
interface RecordProps<T extends RecordFields> { value: T; onChange: (value: T) => void }

export function YoloLanguageField<T extends RecordFields>({ value, onChange }: RecordProps<T>) {
  return (
    <Field id="yolo-language" label="Language" hint="Of the documentation and the data: three letters (ISO 639-3), such as eng or spa. “en” also works.">
      <input
        id="yolo-language" className={`${inputClass} font-mono max-w-40`} placeholder="eng" value={value.language ?? ''}
        onChange={(e) => onChange({ ...value, language: e.target.value })}
      />
    </Field>
  )
}

/** The grants that funded the work. */
export function YoloGrantsEditor<T extends RecordFields>({ value, onChange }: RecordProps<T>) {
  const grants = value.grants ?? []
  const setGrants = (list: YoloGrant[]) => onChange({ ...value, grants: list })
  const setGrant = (index: number, key: keyof YoloGrant, fieldValue: string) =>
    setGrants(grants.map((g, i) => (i === index ? { ...g, [key]: fieldValue } : g)))
  const bad = (grant: YoloGrant, key: 'funder_doi' | 'code') => grantIsInvalid(grant) && !filled(grant[key])
  return (
    <div>
      <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">Grants</p>
      <p className={hintClass}>
        The grants that funded the work. Zenodo links the record to them by the DOI of the funder, such as
        10.13039/501100000780 for the European Commission, and the code of the grant.
      </p>
      <div className="space-y-3 mt-3">
        {grants.map((grant, i) => (
          <div key={i} className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900/40">
            <div className="flex items-center gap-3 mb-3">
              <p className="flex-1 text-sm font-semibold text-zinc-800 dark:text-zinc-200">Grant {i + 1}</p>
              <button type="button" className={iconBtn} aria-label={`Remove grant ${i + 1}`} onClick={() => setGrants(grants.filter((_, j) => j !== i))}>✕</button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <span className={labelClass}>DOI of the funder</span>
                <input
                  aria-label={`Grant ${i + 1} funder DOI`} aria-invalid={bad(grant, 'funder_doi')} placeholder="10.13039/501100000780"
                  className={`${inputClass} font-mono ${bad(grant, 'funder_doi') ? 'border-red-500 dark:border-red-500' : ''}`}
                  value={grant.funder_doi ?? ''} onChange={(e) => setGrant(i, 'funder_doi', e.target.value)}
                />
              </div>
              <div>
                <span className={labelClass}>Code of the grant</span>
                <input
                  aria-label={`Grant ${i + 1} code`} aria-invalid={bad(grant, 'code')}
                  className={`${inputClass} font-mono ${bad(grant, 'code') ? 'border-red-500 dark:border-red-500' : ''}`}
                  value={grant.code ?? ''} onChange={(e) => setGrant(i, 'code', e.target.value)}
                />
              </div>
              <div>
                <span className={labelClass}>Funder</span>
                <input
                  aria-label={`Grant ${i + 1} funder`} className={inputClass} placeholder="European Commission"
                  value={grant.funder ?? ''} onChange={(e) => setGrant(i, 'funder', e.target.value)}
                />
              </div>
              <div>
                <span className={labelClass}>Project</span>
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
      <button type="button" className={`${btnOutline} font-semibold mt-3`} onClick={() => setGrants([...grants, { funder_doi: '', code: '' }])}>
        + Add grant
      </button>
    </div>
  )
}

/** The optional documentation sections of data.yaml: what is filled in is written to the documents of the record, nothing else. */
export default function YoloDocumentationEditor({ value, onChange }: Props) {
  const set = <K extends keyof YoloDataYamlMetadata>(key: K, fieldValue: YoloDataYamlMetadata[K]) => onChange({ ...value, [key]: fieldValue })
  const acquisition: YoloAcquisition = value.acquisition ?? {}
  const annotation: YoloAnnotation = value.annotation ?? {}
  const usage: YoloUsage = value.usage ?? {}
  const contact: YoloContact = value.contact ?? {}
  const publications: YoloPublication[] = value.related_publications ?? []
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
  const copyTrainExample = () => { void navigator.clipboard?.writeText(usage.train_example ?? '') }

  return (
    <div>
      <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-5">
        {documentationFilled(value) > 0
          ? 'What you fill in is written to the documents of the record.'
          : 'Nothing added. Only the data dictionary, the quality report and the metadata are written, from your files.'}
      </p>

      <div className={groupClass}>
        <h6 className={groupTitle}>Acquisition</h6>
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
        <Field id="yolo-split-method" label="How the splits were made" hint="At random, by camera, by date…: whether the same place or the same day can be in two splits.">
          <textarea
            id="yolo-split-method" rows={3} className={inputClass} value={value.split_method ?? ''}
            onChange={(e) => set('split_method', e.target.value)}
          />
        </Field>
        <Field id="yolo-intended-use" label="Intended use" hint="What the dataset was made for, and what it should not be used for.">
          <textarea
            id="yolo-intended-use" rows={3} className={inputClass} value={value.intended_use ?? ''}
            onChange={(e) => set('intended_use', e.target.value)}
          />
        </Field>
        <Field id="yolo-personal-data" label="Personal data" hint="Whether the images show people, vehicles or places that identify someone, and what was done about it.">
          <textarea
            id="yolo-personal-data" rows={3} className={inputClass} value={value.personal_data ?? ''}
            onChange={(e) => set('personal_data', e.target.value)}
          />
        </Field>
        <Field id="yolo-known-biases" label="Known biases" hint="What the dataset is skewed by: few night photos, one dominant species, one habitat…">
          <textarea
            id="yolo-known-biases" rows={3} className={inputClass} value={value.known_biases ?? ''}
            onChange={(e) => set('known_biases', e.target.value)}
          />
        </Field>
        <Field id="yolo-limitations" label="Limitations" hint="When the dataset should not be used or generalized.">
          <textarea
            id="yolo-limitations" rows={3} className={inputClass} value={value.limitations ?? ''}
            onChange={(e) => set('limitations', e.target.value)}
          />
        </Field>
      </div>

      <div className={groupClass}>
        <h6 className={groupTitle}>Annotation</h6>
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
                    <span className={labelClass}>Name</span>
                    <input
                      aria-label={`Annotator ${i + 1} name`} aria-invalid={annotatorIsInvalid(person)}
                      className={`${inputClass} ${annotatorIsInvalid(person) ? 'border-red-500 dark:border-red-500' : ''}`}
                      value={person.name ?? ''} onChange={(e) => setAnnotator(i, 'name', e.target.value)}
                    />
                  </div>
                  <div>
                    <span className={labelClass}>Organization</span>
                    <input
                      aria-label={`Annotator ${i + 1} affiliation`} className={inputClass}
                      value={person.affiliation ?? ''} onChange={(e) => setAnnotator(i, 'affiliation', e.target.value)}
                    />
                  </div>
                  <div>
                    <span className={labelClass}>ORCID</span>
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
      </div>

      <div className={groupClass}>
        <h6 className={groupTitle}>Technical environment</h6>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field id="yolo-version" label="YOLO version">
            <input
              id="yolo-version" className={`${inputClass} font-mono`} value={usage.yolo_version ?? ''} placeholder="ultralytics >= 8.3"
              onChange={(e) => set('usage', { ...usage, yolo_version: e.target.value })}
            />
          </Field>
          <Field id="yolo-python" label="Python version">
            <input
              id="yolo-python" className={`${inputClass} font-mono`} value={usage.python ?? ''} placeholder=">=3.10"
              onChange={(e) => set('usage', { ...usage, python: e.target.value })}
            />
          </Field>
        </div>
        <Field id="yolo-dependencies" label="Dependencies" hint="One per line.">
          <textarea
            id="yolo-dependencies" rows={2} className={`${inputClass} font-mono`} value={lines(usage.dependencies)}
            onChange={(e) => set('usage', { ...usage, dependencies: toLines(e.target.value) })}
          />
        </Field>
        <Field id="yolo-train" label="Training example" hint="A command that trains on the dataset.">
          <div className="flex gap-2">
            <input
              id="yolo-train" className={`${inputClass} font-mono`} value={usage.train_example ?? ''}
              onChange={(e) => set('usage', { ...usage, train_example: e.target.value })}
            />
            <button type="button" className={btnOutline} disabled={!filled(usage.train_example)} onClick={copyTrainExample}>Copy</button>
          </div>
        </Field>
      </div>

      <div className={groupClass}>
        <h6 className={groupTitle}>Related publications</h6>
        <div>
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
            + Add publication
          </button>
        </div>
      </div>

      <div className={groupClass}>
        <h6 className={groupTitle}>Contact</h6>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field id="yolo-contact-name" label="Contact name">
            <input
              id="yolo-contact-name" className={inputClass} value={contact.name ?? ''} placeholder="Dataset maintainer"
              onChange={(e) => set('contact', { ...contact, name: e.target.value })}
            />
          </Field>
          <Field id="yolo-contact-email" label="Contact email" hint={emailIsInvalid(contact.email) ? 'This is not an email address.' : undefined}>
            <input
              id="yolo-contact-email" type="email" className={inputClass} value={contact.email ?? ''} placeholder="maintainer@institution.org"
              aria-invalid={emailIsInvalid(contact.email)}
              onChange={(e) => set('contact', { ...contact, email: e.target.value })}
            />
          </Field>
        </div>
      </div>
    </div>
  )
}
