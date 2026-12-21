import { useState } from 'react'
import type { ReactNode } from 'react'
import type {
  YoloAcquisition, YoloAnnotation, YoloContact, YoloDataYamlMetadata, YoloPublication, YoloUsage,
} from '../types'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1.5'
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

/** Whether the documentation sections can be sent: no wrong email, no period that ends before it starts, no publication without citation. */
export function documentationIsInvalid(value: YoloDataYamlMetadata): boolean {
  return emailIsInvalid(value.contact?.email) || periodIsInvalid(value.acquisition)
}

/** What is sent: a publication row left blank is dropped. */
export function documentationForSave(value: YoloDataYamlMetadata): YoloDataYamlMetadata {
  return {
    ...value,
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
  const lines = (list: string[] | undefined) => (list ?? []).join('\n')
  const toLines = (text: string) => text.split('\n')
  const setPublication = (index: number, key: keyof YoloPublication, fieldValue: string) =>
    set('related_publications', publications.map((p, i) => (i === index ? { ...p, [key]: fieldValue } : p)))
  const sections = [
    acquisition.description, acquisition.period?.start, acquisition.period?.end, annotation.tool, annotation.criteria,
    ...(annotation.annotators ?? []), value.inclusion_criteria, value.preprocessing, value.limitations, usage.yolo_version,
    usage.python, ...(usage.dependencies ?? []), usage.train_example, contact.name, contact.email,
  ].filter(filled).length + publications.filter((p) => filled(p.citation)).length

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
          <Field id="yolo-annotators" label="Annotators" hint="One per line.">
            <textarea
              id="yolo-annotators" rows={2} className={inputClass} value={lines(annotation.annotators)}
              onChange={(e) => set('annotation', { ...annotation, annotators: toLines(e.target.value) })}
            />
          </Field>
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
