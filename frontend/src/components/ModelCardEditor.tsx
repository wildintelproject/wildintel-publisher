import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { groupFilled, MODEL_LICENSES, MODEL_SECTIONS, modelFormProblems, type Group, type GroupName, type ModelForm } from '../modelCard'
import type { ProductAuthor } from '../types'
import { authorIsInvalid, authorIsNotSplit } from '../yoloMetadata'
import { isNewerVersion } from '../versions'
import SectionTabs from './SectionTabs'
import { tabId, tabPanelClass } from '../sectionTabs'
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

type TextKey = 'title' | 'description' | 'version' | 'license' | 'task' | 'architecture' | 'framework' | 'input_size'
  | 'classes' | 'metrics' | 'limitations' | 'training_dataset' | 'code_url' | 'code_license' | 'keywords'
  | 'parameters' | 'intended_use' | 'out_of_scope' | 'ethics'

interface Props {
  value: ModelForm
  onChange: (value: ModelForm) => void
  weights: { name: string; size: number }[]
  previousVersion: string | null
}

function size(bytes: number) {
  return bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`
}

/** How many fields of the section the user filled in. */
function filledOf(value: ModelForm, section: number): number {
  const text = (...values: string[]) => values.filter((v) => v.trim()).length
  if (section === 2) {
    return text(value.training_dataset, value.code_url, value.code_license, value.intended_use, value.out_of_scope, value.limitations, value.ethics)
      + value.grants.length + value.related_publications.length
  }
  if (section === 3) return groupFilled(value.training) + groupFilled(value.evaluation) + groupFilled(value.inference) + groupFilled(value.usage)
  return 0
}

/** The editor of model.yaml, in four sections like the one of a dataset. */
export default function ModelCardEditor({ value, onChange, weights, previousVersion }: Props) {
  const [section, setSection] = useState(0)
  const set = (key: TextKey, text: string) => onChange({ ...value, [key]: text })
  const setAuthor = (index: number, key: keyof ProductAuthor, text: string) =>
    onChange({ ...value, authors: value.authors.map((a, i) => (i === index ? { ...a, [key]: text } : a)) })
  const setGroup = (name: GroupName, key: string, text: string) => onChange({ ...value, [name]: { ...value[name], [key]: text } })
  const problems = modelFormProblems(value)

  const field = (key: TextKey, label: string, options: { required?: boolean; rows?: number; hint?: string; list?: string; placeholder?: string } = {}) => {
    const id = `model-${key}`
    const problem = problems[key as keyof typeof problems]
    const common = {
      id, value: value[key], className: inputClass, placeholder: options.placeholder,
      'aria-invalid': Boolean(problem), 'aria-required': options.required,
    }
    return (
      <div>
        <label htmlFor={id} className={labelClass}>{label}{options.required && <span className="font-normal text-zinc-500"> · Required</span>}</label>
        {options.rows
          ? <textarea {...common} rows={options.rows} onChange={(e) => set(key, e.target.value)} />
          : <input {...common} type="text" list={options.list} onChange={(e) => set(key, e.target.value)} />}
        {problem ? <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">{problem}</p>
          : options.hint && <p className={hintClass}>{options.hint}</p>}
      </div>
    )
  }

  /** A field of one of the sections with several fields. */
  const inGroup = (name: GroupName, key: string, label: string, options: { rows?: number; hint?: string; placeholder?: string; problem?: string; mono?: boolean } = {}) => {
    const id = `model-${name}-${key}`
    const common = {
      id, value: (value[name] as Group)[key] ?? '', placeholder: options.placeholder,
      className: `${inputClass} ${options.mono ? 'font-mono' : ''}`, 'aria-invalid': Boolean(options.problem),
    }
    return (
      <div>
        <label htmlFor={id} className={labelClass}>{label}</label>
        {options.rows
          ? <textarea {...common} rows={options.rows} onChange={(e) => setGroup(name, key, e.target.value)} />
          : <input {...common} type="text" onChange={(e) => setGroup(name, key, e.target.value)} />}
        {options.problem ? <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">{options.problem}</p>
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

  const requiredReady = [value.title, value.description, value.version, value.license].every((v) => v.trim())
    && isNewerVersion(value.version, previousVersion)
  const authorsReady = value.authors.some((a) => (a.name ?? '').trim() || ((a.given_names ?? '').trim() && (a.family_names ?? '').trim())) && !value.authors.some(authorIsInvalid)
  const status = (index: number): ReactNode => {
    if (index === 0) return requiredReady ? <Tick /> : <Pending text="Required" />
    if (index === 1) return authorsReady ? <Tick /> : <Pending text="Required" />
    const count = filledOf(value, index)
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

  const publications = value.related_publications
  const setPublication = (index: number, key: 'citation' | 'doi', text: string) =>
    onChange({ ...value, related_publications: publications.map((p, i) => (i === index ? { ...p, [key]: text } : p)) })

  return (
    <div className="space-y-5">
      <Notice kind="info">Your changes are saved to a working copy. The original folder is never changed.</Notice>

      <div>
        <SectionTabs
          ariaLabel="Sections of the model" section={section} onChange={setSection}
          tabs={MODEL_SECTIONS.map((item, index) => ({ id: item.id, title: item.title, status: status(index) }))}
        />
        <div
          key={section} ref={contentRef} id="section-tab-panel" role="tabpanel" aria-labelledby={tabId(MODEL_SECTIONS[section].id)}
          className={`section-enter space-y-5 ${tabPanelClass}`}
        >

        {section === 0 && (
          <div className="space-y-5">
            <div>
              <p className={labelClass}>Weights · {weights.length}</p>
              <ul className="rounded-lg border border-zinc-200 dark:border-zinc-700 divide-y divide-zinc-200 dark:divide-zinc-700 text-sm font-mono">
                {weights.map((w) => <li key={w.name} className="flex justify-between gap-3 px-3 py-1.5"><span className="break-all">{w.name}</span><span className="text-zinc-500">{size(w.size)}</span></li>)}
              </ul>
              <p className={hintClass}>The files are published as they are: they are never opened. Their format, size and SHA-256 go to the metadata. No source code is published.</p>
            </div>

            {field('title', 'Title', { required: true })}
            {field('description', 'Description', { required: true, rows: 3 })}
            {grid(<>
              <div>
                {field('version', 'Version', { required: true, placeholder: '1.0' })}
                {!isNewerVersion(value.version, previousVersion) && <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">It must be newer than {previousVersion}.</p>}
              </div>
              {field('license', 'License', { required: true, list: 'model-licenses', hint: 'An SPDX identifier. Check the license of the framework the model was trained with.' })}
            </>)}
            <datalist id="model-licenses">{MODEL_LICENSES.map((id) => <option key={id} value={id} />)}</datalist>
            {grid(<>
              {field('task', 'Task', { placeholder: 'object detection' })}
              {field('architecture', 'Architecture', { placeholder: 'YOLOv8x6' })}
              {field('framework', 'Framework', { placeholder: 'Ultralytics' })}
              {field('input_size', 'Input size', { placeholder: '832 x 832' })}
              {field('parameters', 'Parameters', { placeholder: '3.2M' })}
            </>)}
            {grid(<>
              {field('classes', 'Classes', { rows: 5, hint: 'One per line, in the order of their numbers.' })}
              {field('metrics', 'Metrics', { rows: 5, hint: 'One per line, as name: value.', placeholder: 'Macro F1: 0.89' })}
            </>)}
            <YoloLanguageField value={value} onChange={onChange} />
            {field('keywords', 'Keywords', { hint: 'Words that describe it, separated by commas. They go to the records and the citation.' })}
            {group('Base model', grid(<>
              {inGroup('base_model', 'name', 'Name', { placeholder: 'YOLOv8n' })}
              {inGroup('base_model', 'url', 'Address', { problem: problems.base_model_url, placeholder: 'https://…' })}
              {inGroup('base_model', 'license', 'Base model license', { placeholder: 'AGPL-3.0', hint: 'If it differs from the license of this model, preparing the record warns you.' })}
            </>), 'The model this one was trained from, if any.')}
            {group('The weights', grid(<>
              {inGroup('artifact', 'precision', 'Numerical precision', { placeholder: 'FP32' })}
              {inGroup('artifact', 'flops', 'FLOPs', { placeholder: '8.7 GFLOPs' })}
              {inGroup('artifact', 'date', 'Date they were generated', { placeholder: '2026-12-01' })}
            </>), 'What their files do not say. The format, size and SHA-256 are computed.')}
          </div>
        )}

        {section === 1 && (
          <div className="space-y-5">
            <div>
              <p className={labelClass}>Authors<span className="font-normal text-zinc-500"> · Required</span></p>
              <div className="space-y-2">
                {value.authors.map((author, i) => (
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
                      <button type="button" className={linkClass} disabled={value.authors.length === 1} onClick={() => onChange({ ...value, authors: value.authors.filter((_, j) => j !== i) })}>Remove</button>
                    </div>
                  </div>
                ))}
              </div>
              {value.authors.some(authorIsInvalid) && (
                <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">Every author needs both its given names and its family names.</p>
              )}
              <button type="button" className={`${linkClass} mt-2`} onClick={() => onChange({ ...value, authors: [...value.authors, { name: '', given_names: '', family_names: '', affiliation: '', orcid: '', ror: '' }] })}>+ Add an author</button>
            </div>
            {group('Contact', grid(<>
              {inGroup('contact', 'name', 'Contact name')}
              {inGroup('contact', 'email', 'Contact email', { problem: problems.contact_email, hint: 'Public: the records leave it out, but the model.yaml that is published keeps it.' })}
            </>), 'Who answers about the model. Zenodo records it as the contact person.')}
          </div>
        )}

        {section === 2 && (
          <div className="space-y-5">
            <YoloGrantsEditor value={value} onChange={onChange} />
            {problems.grants && <p role="alert" className="text-xs text-red-600 dark:text-red-400">{problems.grants}</p>}
            {field('training_dataset', 'Training dataset', { hint: 'Its DOI or its web address.' })}
            {grid(<>
              {field('code_url', 'Link to the code', { hint: 'Only the link: the code is not published.' })}
              {field('code_license', 'License of the code', { list: 'model-licenses', hint: 'If it is not the one of the weights. An SPDX identifier.' })}
            </>)}
            {group('Related publications', (
              <div>
                {publications.map((publication, index) => (
                  <div key={index} className="flex gap-2 mb-2">
                    <input aria-label={`Citation of publication ${index + 1}`} className={inputClass} placeholder="Citation" value={publication.citation} onChange={(e) => setPublication(index, 'citation', e.target.value)} />
                    <input aria-label={`DOI of publication ${index + 1}`} className={`${inputClass} max-w-[14rem]`} placeholder="DOI" value={publication.doi ?? ''} onChange={(e) => setPublication(index, 'doi', e.target.value)} />
                    <button type="button" className={btnOutline} aria-label={`Remove publication ${index + 1}`} onClick={() => onChange({ ...value, related_publications: publications.filter((_, i) => i !== index) })}>✕</button>
                  </div>
                ))}
                <button type="button" className={btnOutline} onClick={() => onChange({ ...value, related_publications: [...publications, { citation: '', doi: '' }] })}>+ Add publication</button>
              </div>
            ))}
            {group('Use and limits', (
              <div className="space-y-4">
                {field('intended_use', 'Intended use', { rows: 2 })}
                {field('out_of_scope', 'Out-of-scope use', { rows: 2 })}
                {field('limitations', 'Limitations', { rows: 2 })}
                {field('ethics', 'Ethical considerations', { rows: 2 })}
              </div>
            ))}
          </div>
        )}

        {section === 3 && (
          <div className="space-y-5">
            {group('Training', (
              <div className="space-y-4">
                {inGroup('training', 'methodology', 'Methodology', { rows: 2 })}
                {grid(<>
                  {inGroup('training', 'epochs', 'Epochs')}
                  {inGroup('training', 'duration', 'Duration', { placeholder: '35 minutes' })}
                  {inGroup('training', 'hardware', 'Hardware')}
                  {inGroup('training', 'seed', 'Random seed')}
                  {inGroup('training', 'optimizer', 'Optimizer')}
                  {inGroup('training', 'scheduler', 'Learning rate scheduler')}
                  {inGroup('training', 'code_commit', 'Commit of the training code', { mono: true, hint: 'With the dataset, it identifies what produced the weights.' })}
                  {inGroup('training', 'checkpoint_criterion', 'Criterion to choose the checkpoint')}
                </>)}
                {inGroup('training', 'split_strategy', 'How the dataset was split', { rows: 2 })}
                {inGroup('training', 'augmentation', 'Augmentation', { rows: 2 })}
                {grid(<>
                  {inGroup('training', 'hyperparameters', 'Hyperparameters', { rows: 4, hint: 'One per line, as name: value.', placeholder: 'batch: 16' })}
                  {inGroup('training', 'library_versions', 'Versions of the libraries', { rows: 4, hint: 'One per line, as name: version.', placeholder: 'torch: 2.2.1' })}
                </>)}
              </div>
            ))}
            {group('Evaluation', (
              <div className="space-y-4">
                {inGroup('evaluation', 'dataset', 'Data it was measured on', { rows: 2, hint: 'Data that was not used to train it.' })}
                {grid(<>
                  {inGroup('evaluation', 'images', 'Images')}
                  {inGroup('evaluation', 'objects', 'Objects')}
                  {inGroup('evaluation', 'thresholds', 'Thresholds', { placeholder: 'confidence 0.25, IoU 0.7' })}
                  {inGroup('evaluation', 'inference_time', 'Inference time', { placeholder: '4 ms per image' })}
                  {inGroup('evaluation', 'hardware', 'Hardware')}
                  {inGroup('evaluation', 'framework_version', 'Framework version')}
                </>)}
                {inGroup('evaluation', 'per_class', 'Results by class', { rows: 4, hint: 'One class per line: circle: precision=0.95, recall=0.91.' })}
                {inGroup('evaluation', 'comparison', 'Comparison with the base model', { rows: 2 })}
                {inGroup('evaluation', 'notes', 'Notes', { rows: 2 })}
              </div>
            ))}
            {group('Inference', (
              <div className="space-y-4">
                {grid(<>
                  {inGroup('inference', 'preprocessing', 'Preprocessing')}
                  {inGroup('inference', 'normalization', 'Normalization')}
                  {inGroup('inference', 'resize', 'Resize')}
                  {inGroup('inference', 'confidence_threshold', 'Confidence threshold')}
                  {inGroup('inference', 'iou_threshold', 'IoU threshold')}
                  {inGroup('inference', 'nms', 'Non-maximum suppression')}
                </>)}
                {inGroup('inference', 'output_format', 'Format of the predictions', { rows: 2 })}
                {inGroup('usage', 'inference_example', 'Example of inference', { rows: 5, mono: true, hint: 'Text only: it goes to inference.md.' })}
              </div>
            ), 'What the results depend on.')}
            {group('Usage and compatibility', (
              <div className="space-y-4">
                {grid(<>
                  {inGroup('usage', 'python', 'Python')}
                  {inGroup('usage', 'pytorch', 'PyTorch')}
                  {inGroup('usage', 'cuda', 'CUDA')}
                  {inGroup('usage', 'min_gpu', 'Minimum GPU')}
                  {inGroup('usage', 'ram', 'RAM')}
                  {inGroup('usage', 'vram', 'VRAM')}
                  {inGroup('usage', 'cpu', 'On CPU')}
                  {inGroup('usage', 'operating_systems', 'Operating systems', { hint: 'Separated by commas.' })}
                  {inGroup('usage', 'compatible_frameworks', 'Compatible frameworks', { hint: 'Separated by commas.' })}
                </>)}
                {inGroup('usage', 'dependencies', 'Dependencies', { rows: 3, hint: 'One per line, as it goes in a requirements file.', mono: true })}
              </div>
            ))}
          </div>
        )}
        </div>
      </div>
    </div>
  )
}

/** The green tick of a section that is ready. */
function Tick() {
  return <span role="img" aria-label="Complete" className="text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
}

/** What a section still lacks. */
function Pending({ text }: { text: string }) {
  return <span className="text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">{text}</span>
}
