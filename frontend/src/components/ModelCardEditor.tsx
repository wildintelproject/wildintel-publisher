import { MODEL_LICENSES, modelFormProblems, type ModelForm } from '../modelCard'
import type { ProductAuthor } from '../types'
import { isNewerVersion } from '../versions'
import Notice from './Notice'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
const linkClass = 'text-sm text-blue-600 dark:text-blue-400 hover:underline'

type TextKey = 'title' | 'description' | 'version' | 'license' | 'task' | 'architecture' | 'framework' | 'input_size'
  | 'classes' | 'metrics' | 'limitations' | 'training_dataset' | 'code_url' | 'keywords'

interface Props {
  value: ModelForm
  onChange: (value: ModelForm) => void
  weights: { name: string; size: number }[]
  previousVersion: string | null
}

function size(bytes: number) {
  return bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1e3))} KB`
}

/** The small editor of model.yaml. */
export default function ModelCardEditor({ value, onChange, weights, previousVersion }: Props) {
  const set = (key: TextKey, text: string) => onChange({ ...value, [key]: text })
  const setAuthor = (index: number, key: keyof ProductAuthor, text: string) =>
    onChange({ ...value, authors: value.authors.map((a, i) => (i === index ? { ...a, [key]: text } : a)) })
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

  return (
    <div className="space-y-5">
      <Notice kind="info">Your changes are saved to a working copy. The original folder is never changed.</Notice>

      <div>
        <p className={labelClass}>Weights · {weights.length}</p>
        <ul className="rounded border border-zinc-200 dark:border-zinc-700 divide-y divide-zinc-200 dark:divide-zinc-700 text-sm font-mono">
          {weights.map((w) => <li key={w.name} className="flex justify-between gap-3 px-3 py-1.5"><span className="break-all">{w.name}</span><span className="text-zinc-500">{size(w.size)}</span></li>)}
        </ul>
        <p className={hintClass}>The files are published as they are: they are never opened. No source code is published.</p>
      </div>

      {field('title', 'Title', { required: true })}
      {field('description', 'Description', { required: true, rows: 3 })}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          {field('version', 'Version', { required: true, placeholder: '1.0' })}
          {!isNewerVersion(value.version, previousVersion) && <p role="alert" className="text-xs text-red-600 dark:text-red-400 mt-1">It must be newer than {previousVersion}.</p>}
        </div>
        {field('license', 'License', { required: true, list: 'model-licenses', hint: 'An SPDX identifier. Check the license of the framework the model was trained with.' })}
      </div>
      <datalist id="model-licenses">{MODEL_LICENSES.map((id) => <option key={id} value={id} />)}</datalist>

      <div>
        <p className={labelClass}>Authors<span className="font-normal text-zinc-500"> · Required</span></p>
        <div className="space-y-2">
          {value.authors.map((author, i) => (
            <div key={i} className="grid grid-cols-[1fr_1fr_1fr_auto] gap-2 items-center">
              <input aria-label={`Name of author ${i + 1}`} placeholder="Name" className={inputClass} value={author.name ?? ''} onChange={(e) => setAuthor(i, 'name', e.target.value)} />
              <input aria-label={`Affiliation of author ${i + 1}`} placeholder="Affiliation" className={inputClass} value={author.affiliation ?? ''} onChange={(e) => setAuthor(i, 'affiliation', e.target.value)} />
              <input aria-label={`ORCID of author ${i + 1}`} placeholder="ORCID (optional)" className={`${inputClass} font-mono`} value={author.orcid ?? ''} onChange={(e) => setAuthor(i, 'orcid', e.target.value)} />
              <button type="button" className={linkClass} disabled={value.authors.length === 1} onClick={() => onChange({ ...value, authors: value.authors.filter((_, j) => j !== i) })}>Remove</button>
            </div>
          ))}
        </div>
        <button type="button" className={`${linkClass} mt-2`} onClick={() => onChange({ ...value, authors: [...value.authors, { name: '', affiliation: '', orcid: '' }] })}>+ Add an author</button>
      </div>

      <h5 className="text-sm font-semibold text-zinc-500 dark:text-zinc-400 pt-2">Optional</h5>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {field('task', 'Task', { placeholder: 'object detection' })}
        {field('architecture', 'Architecture', { placeholder: 'YOLOv8x6' })}
        {field('framework', 'Framework', { placeholder: 'Ultralytics' })}
        {field('input_size', 'Input size', { placeholder: '832 x 832' })}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {field('classes', 'Classes', { rows: 5, hint: 'One per line, in the order of their numbers.' })}
        {field('metrics', 'Metrics', { rows: 5, hint: 'One per line, as name: value.', placeholder: 'Macro F1: 0.89' })}
      </div>
      {field('limitations', 'Limitations', { rows: 2 })}
      {field('training_dataset', 'Training dataset', { hint: 'Its DOI or its web address.' })}
      {field('code_url', 'Link to the code', { hint: 'Only the link: the code is not published.' })}
      {field('keywords', 'Keywords', { hint: 'Words that describe it, separated by commas. They go to the records and the citation.' })}
    </div>
  )
}
