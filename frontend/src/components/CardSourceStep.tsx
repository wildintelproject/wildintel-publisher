import { useRef, useState } from 'react'
import { api } from '../api'
import DirectoryPicker from './DirectoryPicker'
import Notice from './Notice'
import type { LocalSourceSelection } from './LocalDirectoryForm'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono'
const btnPrimary = 'px-4 py-2 text-sm rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'

const PICKER_TITLE = 'Select the directory'
const ZIP_PICKER_TITLE = 'Select the zip file'
const isAddress = (text: string) => /^https?:\/\//i.test(text.trim())

const KINDS = {
  ai_model: {
    resolve: api.modelResolveSource, noun: 'model', read: 'Model read. Go on to describe it.', example: '/path/to/my-model',
    notIt: 'That does not hold an AI model.',
    hint: <>It needs the weights in <code>weights/</code>. <code>model.yaml</code> and <code>additional_info/</code> are optional; nothing else is published.</>,
  },
  image_gallery: {
    resolve: api.galleryResolveSource, noun: 'gallery', read: 'Images read. Go on to describe them.', example: '/path/to/my-images',
    notIt: 'That does not hold images.',
    hint: <>A folder of images, or one with them in <code>images/</code>. <code>gallery.yaml</code> is optional; only the images and it are published.</>,
  },
}

interface Props {
  kind: keyof typeof KINDS
  /** Called with the working copy once the source is read, or null while it is not. */
  onSelectionChange: (selection: LocalSourceSelection | null) => void
  onContinue: () => void
  onBack: () => void
  initialPath?: string
  initialSessionTaskId?: string
}

/** The first step of an AI model or an image gallery: a folder, a zip or the address of a zip. */
export default function CardSourceStep({ kind: productKind, onSelectionChange, onContinue, onBack, initialPath, initialSessionTaskId }: Props) {
  const product = KINDS[productKind]
  const [path, setPath] = useState(initialPath ?? '')
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [read, setRead] = useState(false)
  const [picker, setPicker] = useState<'folder' | 'zip' | null>(null)
  const sessionTaskIdRef = useRef<string | undefined>(initialSessionTaskId)

  function change(text: string) {
    setPath(text); setRead(false); setError(null)
    onSelectionChange(null)
  }

  async function resolve(source: string) {
    if (!source.trim()) return
    setReading(true); setError(null); setRead(false)
    onSelectionChange(null)
    try {
      const found = await product.resolve(source, sessionTaskIdRef.current)
      sessionTaskIdRef.current = found.taskId
      if (found.status !== 'valid' || !found.workingDir) {
        setError(found.error ?? product.notIt)
        return
      }
      setRead(true)
      onSelectionChange({ path: found.workingDir, sourcePath: source, sessionTaskId: found.taskId })
    } catch (e) {
      setError(e instanceof Error ? e.message : `The ${product.noun} could not be read.`)
    } finally {
      setReading(false)
    }
  }

  function choose(chosen: string) {
    change(chosen)
    void resolve(chosen)
  }

  async function browse(kind: 'folder' | 'zip') {
    const start = path && !isAddress(path) ? path : undefined
    try {
      const { path: chosen } = kind === 'zip' ? await api.fsPickZip(start, ZIP_PICKER_TITLE) : await api.fsPickDirectory(start, PICKER_TITLE)
      if (chosen) choose(chosen)
    } catch {
      setPicker(kind)
    }
  }

  return (
    <div>
      <label htmlFor="card-source" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Folder, zip file or URL</label>
      <div className="flex gap-2">
        <input
          id="card-source" type="text" className={inputClass} value={path} placeholder={product.example}
          onChange={(e) => change(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void resolve(path) }}
        />
        <button type="button" className={btnOutline} disabled={reading} onClick={() => browse('folder')}>Folder…</button>
        <button type="button" className={btnOutline} disabled={reading} onClick={() => browse('zip')}>ZIP…</button>
      </div>
      <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
        {product.hint}
      </p>

      {reading && <p role="status" className="text-sm text-zinc-500 dark:text-zinc-400 mt-3">Reading the {product.noun}…</p>}
      {error && <Notice kind="error" role="alert" className="mt-3">{error}</Notice>}
      {read && <Notice kind="info" role="status" className="mt-3">{product.read}</Notice>}

      <div className="flex items-center justify-between gap-3 mt-8">
        <button type="button" className={btnOutline} disabled={reading} onClick={onBack}>Back</button>
        <div className="flex gap-2">
          <button type="button" className={btnOutline} disabled={reading || !path.trim() || read} onClick={() => resolve(path)}>Read</button>
          <button type="button" className={btnPrimary} disabled={!read} onClick={onContinue}>Next</button>
        </div>
      </div>

      {picker && (
        <DirectoryPicker initialPath={path && !isAddress(path) ? path : undefined} zip={picker === 'zip'}
                         title={picker === 'zip' ? ZIP_PICKER_TITLE : PICKER_TITLE}
                         onSelect={choose} onClose={() => setPicker(null)} />
      )}
    </div>
  )
}
