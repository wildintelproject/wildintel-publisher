import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api'
import {
  CONTRIBUTOR_TYPES, RELATION_TYPES, RESOURCE_TYPES, SOFTWARE_SECTIONS, formOfSummary, softwareFormProblems, softwareSectionFilled,
  updatesOfForm, type SoftwareForm,
} from '../softwareMetadata'
import type { DatapackageSummary, ProductAuthor } from '../types'
import SectionTabs from './SectionTabs'
import { tabId, tabPanelClass } from '../sectionTabs'
import { authorIsBlank, authorIsInvalid, authorIsNotSplit } from '../yoloMetadata'
import Notice, { StatusIcon } from './Notice'
import { YoloGrantsEditor, YoloLanguageField } from './YoloDocumentationEditor'

const inputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const invalidInputClass = 'w-full px-3 py-2.5 text-sm rounded-lg border border-red-500 dark:border-red-500 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
const linkClass = 'text-sm text-blue-600 dark:text-blue-400 hover:underline'
const groupTitle = 'text-base font-semibold text-zinc-900 dark:text-zinc-100'
const groupClass = 'space-y-4 pt-6 mt-6 border-t border-zinc-200 dark:border-zinc-700'
const btnOutline = 'px-3 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors'
const btnPrimary = 'px-5 py-2 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed'

type TextKey = 'title' | 'description' | 'license' | 'homepage' | 'repository_code' | 'documentation_url' | 'issue_tracker'
  | 'development_status' | 'keywords' | 'programming_languages' | 'operating_systems' | 'requirements' | 'contact'
  | 'runtime_platform' | 'application_category' | 'hardware' | 'build_instructions' | 'continuous_integration' | 'installation' | 'usage'
  | 'contributing' | 'release_notes'

interface Props {
  /** The folder of the clone, where metadata.json is. */
  inputDir: string
  /** What metadata.json says now. */
  summary: DatapackageSummary
  /** Called with the metadata after it was saved. */
  onSaved: (summary: DatapackageSummary) => void
  sessionTaskId?: string
}

/** The editor of the metadata of a software application, in sections like the one of a dataset. What it writes goes to metadata.json:
 * the repository itself is never changed. */
export default function SoftwareMetadataEditor({ inputDir, summary, onSaved, sessionTaskId }: Props) {
  const [form, setForm] = useState<SoftwareForm>(() => formOfSummary(summary))
  const [section, setSection] = useState(0)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const problems = softwareFormProblems(form)
  const change = (next: SoftwareForm) => { setForm(next); setSaved(false) }

  const field = (key: TextKey, label: string, options: { rows?: number; hint?: string; placeholder?: string; mono?: boolean } = {}) => {
    const id = `software-${key}`
    const problem = (problems as Record<string, string | undefined>)[key]
    const common = {
      id, value: form[key], placeholder: options.placeholder, className: `${inputClass} ${options.mono ? 'font-mono' : ''}`, 'aria-invalid': Boolean(problem),
    }
    return (
      <div>
        <label htmlFor={id} className={labelClass}>{label}</label>
        {options.rows
          ? <textarea {...common} rows={options.rows} onChange={(e) => change({ ...form, [key]: e.target.value })} />
          : <input {...common} type="text" onChange={(e) => change({ ...form, [key]: e.target.value })} />}
        {problem ? <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">{problem}</p>
          : options.hint && <p className={hintClass}>{options.hint}</p>}
      </div>
    )
  }
  const grid = (children: ReactNode) => <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">{children}</div>
  const group = (title: string, children: ReactNode, hint?: string) => (
    <div className={groupClass}>
      <h6 className={groupTitle}>{title}</h6>
      {hint && <p className={`${hintClass} -mt-2`}>{hint}</p>}
      {children}
    </div>
  )

  const setAuthor = (index: number, key: keyof ProductAuthor, text: string) =>
    change({ ...form, authors: form.authors.map((a, i) => (i === index ? { ...a, [key]: text } : a)) })
  const setContributor = (index: number, key: 'name' | 'type' | 'affiliation' | 'orcid', text: string) =>
    change({ ...form, contributors: form.contributors.map((c, i) => (i === index ? { ...c, [key]: text } : c)) as SoftwareForm['contributors'] })
  const setWork = (index: number, key: 'identifier' | 'relation' | 'resource_type', text: string) =>
    change({ ...form, related_works: form.related_works.map((w, i) => (i === index ? { ...w, [key]: text } : w)) as SoftwareForm['related_works'] })
  const setReference = (index: number, key: 'citation' | 'doi', text: string) =>
    change({ ...form, references: form.references.map((r, i) => (i === index ? { ...r, [key]: text } : r)) })

  const status = (index: number): ReactNode => {
    if (index === 0) return form.title.trim() && form.description.trim() && form.license.trim()
      ? <span role="img" aria-label="Complete" className="text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
      : <span className="text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">Required</span>
    const count = softwareSectionFilled(form, index)
    return <span className="text-xs px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400">{count > 0 ? `${count} filled` : 'Optional'}</span>
  }

  const contentRef = useRef<HTMLDivElement>(null)
  const firstRender = useRef(true)
  // The cursor goes to the first field of the section chosen, and the field is centred on the screen.
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return }
    const first = contentRef.current?.querySelector<HTMLElement>('input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled])')
    if (!first) return
    first.focus({ preventScroll: true })
    first.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
  }, [section])

  const canSave = !saving && Object.keys(problems).length === 0 && form.title.trim() !== '' && form.description.trim() !== '' && form.license.trim() !== ''
    && form.authors.some((a) => !authorIsBlank(a)) && !form.authors.some(authorIsInvalid)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      const updated = await api.completeProductMetadata(inputDir, updatesOfForm(form) as never, sessionTaskId)
      onSaved(updated)
      setSaved(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the metadata.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mt-6 space-y-5">
      <h5 className="font-semibold text-zinc-900 dark:text-zinc-100">Describe the software</h5>
      <Notice kind="info">
        What you write is saved in the metadata of this publication. The repository is not changed: to keep it, add a <span className="font-mono">software.yaml</span> to it.
      </Notice>

      <div>
        <SectionTabs
          ariaLabel="Sections of the software" section={section} onChange={setSection}
          tabs={SOFTWARE_SECTIONS.map((item, index) => ({ id: item.id, title: item.title, status: status(index) }))}
        />
        <div
          key={section} ref={contentRef} id="section-tab-panel" role="tabpanel" aria-labelledby={tabId(SOFTWARE_SECTIONS[section].id)}
          className={`section-enter space-y-5 ${tabPanelClass}`}
        >

        {section === 0 && (
          <div className="space-y-5">
            {field('title', 'Title')}
            {field('description', 'Description', { rows: 3 })}
            {grid(<>
              {field('license', 'License', { hint: `An SPDX identifier, such as MIT or Apache-2.0. The version (${summary.version ?? 'none'}) comes from the CITATION.cff of the repository: change it there.`, mono: true })}
            </>)}
            {grid(<>
              {field('repository_code', 'Code repository', { placeholder: 'https://github.com/…', hint: 'The record is related to it, at the tag of the version.' })}
              {field('homepage', 'Home page', { placeholder: 'https://…' })}
              {field('documentation_url', 'Documentation', { placeholder: 'https://…' })}
              {field('issue_tracker', 'Issue tracker', { placeholder: 'https://…' })}
            </>)}
            <YoloLanguageField value={form} onChange={change} />
            {field('keywords', 'Keywords', { hint: 'Separated by commas.' })}
            {group('Technical details', (
              <div className="space-y-4">
                {grid(<>
                  {field('programming_languages', 'Programming languages', { hint: 'Separated by commas.', placeholder: 'Python' })}
                  {field('operating_systems', 'Operating systems', { hint: 'Separated by commas.', placeholder: 'Linux, Windows, macOS' })}
                  {field('development_status', 'Development status', { placeholder: 'active' })}
                </>)}
                {field('requirements', 'Requirements', { rows: 3, hint: 'One per line.', placeholder: 'Python >= 3.11' })}
                {grid(<>
                  {field('runtime_platform', 'Runtime platform', { hint: 'Separated by commas.', placeholder: 'Python 3.12' })}
                  {field('application_category', 'Category', { placeholder: 'ScientificApplication' })}
                </>)}
                {field('hardware', 'Hardware', { rows: 2, hint: 'One per line. Only if it needs something special.', placeholder: 'GPU with 8 GB of memory' })}
                {grid(<>
                  {field('build_instructions', 'Build instructions', { placeholder: 'https://… or the command' })}
                  {field('continuous_integration', 'Continuous integration', { placeholder: 'https://github.com/…/actions' })}
                </>)}
              </div>
            ), 'Zenodo has no field for them: they go to the README and to codemeta.json.')}
            {group('Install, use and contribute', (
              <div className="space-y-4">
                {field('installation', 'Installation', { rows: 3, placeholder: 'pip install my-app' })}
                {field('usage', 'Minimal example', { rows: 3, placeholder: 'my-app --help' })}
                {field('contributing', 'How to contribute and report errors', { rows: 3 })}
                {field('release_notes', 'Release notes', { rows: 3, hint: 'What is new in this version.' })}
              </div>
            ), 'They go to the README of the record. Release notes also go to codemeta.json.')}
          </div>
        )}

        {section === 1 && (
          <div className="space-y-5">
            <div>
              <p className={labelClass}>Authors</p>
              <div className="space-y-2">
                {form.authors.map((author, i) => (
                  <div key={i} className="space-y-2">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <input aria-label={`Author ${i + 1} given names`} placeholder="Given names" aria-invalid={authorIsInvalid(author)} className={authorIsInvalid(author) ? invalidInputClass : inputClass} value={author.given_names ?? ''} onChange={(e) => setAuthor(i, 'given_names', e.target.value)} />
                      <input aria-label={`Author ${i + 1} family names`} placeholder="Family names" aria-invalid={authorIsInvalid(author)} className={authorIsInvalid(author) ? invalidInputClass : inputClass} value={author.family_names ?? ''} onChange={(e) => setAuthor(i, 'family_names', e.target.value)} />
                    </div>
                    {authorIsNotSplit(author) && (
                      <p className={hintClass}>Saved as “{author.name}”. Fill in both fields so the repositories and the citation can tell the given names from the family names.</p>
                    )}
                    <div className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_1fr_auto] gap-2 items-center">
                      <input aria-label={`Affiliation of author ${i + 1}`} placeholder="Affiliation" className={inputClass} value={author.affiliation ?? ''} onChange={(e) => setAuthor(i, 'affiliation', e.target.value)} />
                      <input aria-label={`ORCID of author ${i + 1}`} placeholder="ORCID (optional)" className={`${inputClass} font-mono`} value={author.orcid ?? ''} onChange={(e) => setAuthor(i, 'orcid', e.target.value)} />
                      <input aria-label={`ROR of the affiliation of author ${i + 1}`} placeholder="ROR (optional)" className={`${inputClass} font-mono`} value={author.ror ?? ''} onChange={(e) => setAuthor(i, 'ror', e.target.value)} />
                      <button type="button" className={linkClass} disabled={form.authors.length === 1} onClick={() => change({ ...form, authors: form.authors.filter((_, j) => j !== i) })}>Remove</button>
                    </div>
                  </div>
                ))}
              </div>
              {form.authors.some(authorIsInvalid) && (
                <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">Every author needs both its given names and its family names.</p>
              )}
              <button type="button" className={`${linkClass} mt-2`} onClick={() => change({ ...form, authors: [...form.authors, { name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }] })}>+ Add an author</button>
            </div>
            {group('Contact', field('contact', 'Contact names', { rows: 2, hint: 'One per line. Who answers about the software: Zenodo records each as a contact person.' }))}
            {group('Other contributors', (
              <div>
                {form.contributors.map((c, i) => (
                  <div key={i} className="grid grid-cols-1 sm:grid-cols-[1fr_12rem_1fr_auto] gap-2 mb-2 items-center">
                    <input aria-label={`Name of contributor ${i + 1}`} placeholder="Name" className={inputClass} value={c.name} onChange={(e) => setContributor(i, 'name', e.target.value)} />
                    <select aria-label={`Role of contributor ${i + 1}`} className={inputClass} value={c.type} onChange={(e) => setContributor(i, 'type', e.target.value)}>
                      {CONTRIBUTOR_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
                    </select>
                    <input aria-label={`Affiliation of contributor ${i + 1}`} placeholder="Affiliation (optional)" className={inputClass} value={c.affiliation ?? ''} onChange={(e) => setContributor(i, 'affiliation', e.target.value)} />
                    <button type="button" className={btnOutline} aria-label={`Remove contributor ${i + 1}`} onClick={() => change({ ...form, contributors: form.contributors.filter((_, j) => j !== i) })}>✕</button>
                  </div>
                ))}
                <button type="button" className={btnOutline} onClick={() => change({ ...form, contributors: [...form.contributors, { name: '', type: 'ProjectLeader', affiliation: '' }] })}>+ Add a contributor</button>
              </div>
            ), 'Anyone else, with the role of the DataCite schema: a project leader, a rights holder…')}
          </div>
        )}

        {section === 2 && (
          <div className="space-y-5">
            <YoloGrantsEditor value={form} onChange={change} />
            {problems.grants && <p role="alert" className="text-xs text-red-600 dark:text-red-400">{problems.grants}</p>}
            {group('Related publications', (
              <div>
                {form.references.map((r, i) => (
                  <div key={i} className="flex gap-2 mb-2">
                    <input aria-label={`Citation of publication ${i + 1}`} className={inputClass} placeholder="Citation" value={r.citation} onChange={(e) => setReference(i, 'citation', e.target.value)} />
                    <input aria-label={`DOI of publication ${i + 1}`} className={`${inputClass} max-w-[14rem]`} placeholder="DOI" value={r.doi ?? ''} onChange={(e) => setReference(i, 'doi', e.target.value)} />
                    <button type="button" className={btnOutline} aria-label={`Remove publication ${i + 1}`} onClick={() => change({ ...form, references: form.references.filter((_, j) => j !== i) })}>✕</button>
                  </div>
                ))}
                <button type="button" className={btnOutline} onClick={() => change({ ...form, references: [...form.references, { citation: '', doi: '' }] })}>+ Add publication</button>
              </div>
            ))}
            {group('Related works', (
              <div>
                {form.related_works.map((w, i) => (
                  <div key={i} className="grid grid-cols-1 sm:grid-cols-[1fr_11rem_9rem_auto] gap-2 mb-2 items-center">
                    <input aria-label={`DOI or address of related work ${i + 1}`} placeholder="DOI or address" className={`${inputClass} font-mono`} value={w.identifier} onChange={(e) => setWork(i, 'identifier', e.target.value)} />
                    <select aria-label={`Relation of related work ${i + 1}`} className={inputClass} value={w.relation} onChange={(e) => setWork(i, 'relation', e.target.value)}>
                      {RELATION_TYPES.map((relation) => <option key={relation} value={relation}>{relation}</option>)}
                    </select>
                    <select aria-label={`Kind of related work ${i + 1}`} className={inputClass} value={w.resource_type} onChange={(e) => setWork(i, 'resource_type', e.target.value)}>
                      {RESOURCE_TYPES.map((kind) => <option key={kind} value={kind}>{kind}</option>)}
                    </select>
                    <button type="button" className={btnOutline} aria-label={`Remove related work ${i + 1}`} onClick={() => change({ ...form, related_works: form.related_works.filter((_, j) => j !== i) })}>✕</button>
                  </div>
                ))}
                <button type="button" className={btnOutline} onClick={() => change({ ...form, related_works: [...form.related_works, { identifier: '', relation: 'isSupplementedBy', resource_type: 'dataset' }] })}>+ Add a related work</button>
              </div>
            ), 'The datasets, models or papers of the ecosystem the software handles or is described in.')}
          </div>
        )}
        </div>
      </div>

      <div className="flex items-center gap-3 pt-2">
        <button type="button" className={btnPrimary} disabled={!canSave} onClick={save}>{saving ? 'Saving…' : 'Save the metadata'}</button>
        {saved && <span role="status" className="text-sm text-emerald-600 dark:text-emerald-400">Saved.</span>}
      </div>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
    </div>
  )
}
