import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import ChecksSteps, { useChecks, type CheckDef, type CheckStepNumber } from './ChecksSteps'
import DirectoryPicker from './DirectoryPicker'
import Notice from './Notice'
import WizardStep from './WizardStep'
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

/** Reads a source as a product of a type: what is written, what was found and what the app keeps of it. */
function useCardSource(kind: keyof typeof KINDS, props: Pick<Props, 'onSelectionChange' | 'initialPath' | 'initialSessionTaskId'>, forgotten: () => void) {
  const { onSelectionChange, initialPath, initialSessionTaskId } = props
  const product = KINDS[kind]
  const [path, setPath] = useState(initialPath ?? '')
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [read, setRead] = useState(false)
  const [workingDir, setWorkingDir] = useState<string | null>(null)
  const [picker, setPicker] = useState<'folder' | 'zip' | null>(null)
  const sessionTaskIdRef = useRef<string | undefined>(initialSessionTaskId)

  function change(text: string) {
    setPath(text); setRead(false); setError(null); setWorkingDir(null)
    forgotten()
    onSelectionChange(null)
  }

  async function resolve(source: string) {
    if (!source.trim()) return
    setReading(true); setError(null); setRead(false); setWorkingDir(null)
    onSelectionChange(null)
    try {
      const found = await product.resolve(source, sessionTaskIdRef.current)
      sessionTaskIdRef.current = found.taskId
      if (found.status !== 'valid' || !found.workingDir) {
        setError(found.error ?? product.notIt)
        return
      }
      setRead(true); setWorkingDir(found.workingDir)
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

  async function browse(chooser: 'folder' | 'zip') {
    const start = path && !isAddress(path) ? path : undefined
    try {
      const { path: chosen } = chooser === 'zip' ? await api.fsPickZip(start, ZIP_PICKER_TITLE) : await api.fsPickDirectory(start, PICKER_TITLE)
      if (chosen) choose(chosen)
    } catch {
      setPicker(chooser)
    }
  }

  return { product, path, reading, error, read, workingDir, picker, setPicker, sessionTaskIdRef, change, resolve, choose, browse }
}

type Source = ReturnType<typeof useCardSource>

/** The field with the source and what was found of it, the same in the one step of a type without checks and in the first of three. */
function SourceFields({ source }: { source: Source }) {
  const { product, path, reading, error, read, change, resolve, browse } = source
  return (
    <>
      <label htmlFor="card-source" className="block text-sm font-semibold mb-1 text-zinc-700 dark:text-zinc-300">Folder, zip file or URL</label>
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
    </>
  )
}

function SourcePicker({ source }: { source: Source }) {
  const { path, picker, setPicker, choose } = source
  return picker ? (
    <DirectoryPicker initialPath={path && !isAddress(path) ? path : undefined} zip={picker === 'zip'}
                     title={picker === 'zip' ? ZIP_PICKER_TITLE : PICKER_TITLE}
                     onSelect={choose} onClose={() => setPicker(null)} />
  ) : null
}

/** The first step of a type without checks: one screen, with Back, Read and Next. */
function SingleStep({ kind, onSelectionChange, onContinue, onBack, initialPath, initialSessionTaskId }: Props) {
  const source = useCardSource(kind, { onSelectionChange, initialPath, initialSessionTaskId }, () => undefined)
  const { path, reading, read, resolve } = source
  return (
    <div>
      <SourceFields source={source} />
      <div className="flex items-center justify-between gap-3 mt-8">
        <button type="button" className={btnOutline} disabled={reading} onClick={onBack}>Back</button>
        <div className="flex gap-2">
          <button type="button" className={btnOutline} disabled={reading || !path.trim() || read} onClick={() => resolve(path)}>Read</button>
          <button type="button" className={btnPrimary} disabled={!read} onClick={onContinue}>Next</button>
        </div>
      </div>
      <SourcePicker source={source} />
    </div>
  )
}

/** The first step of a type with checks: the same three steps as an AI Dataset — select the source, choose the checks, see the results. */
function ThreeSteps({ checks, ...props }: Props & { checks: CheckDef[] }) {
  const { kind, onContinue, onBack } = props
  const [open, setOpen] = useState<CheckStepNumber>(1)
  // The furthest step reached by going on: the ones after it stay locked, the ones before it are done (and editable).
  const [reached, setReached] = useState<CheckStepNumber>(1)
  const checksRef = useRef<{ forgetResults: () => void }>({ forgetResults: () => undefined })
  const source = useCardSource(kind, props, () => { checksRef.current.forgetResults(); setOpen(1); setReached(1) })
  const checksState = useChecks(checks, (ids, strictness) => api.runSourceChecks(kind, source.workingDir ?? '', ids, source.sessionTaskIdRef.current, strictness))
  checksRef.current = checksState
  const { path, reading, read, resolve, product } = source
  const { running } = checksState
  const status = (n: CheckStepNumber) => {
    if (n > reached) return 'locked'
    if (n === 3 && running) return 'running'
    if (n === 3 && checksState.runError) return 'error'
    return open === n ? 'open' : 'done'
  }
  const name = path.split(/[\\/]/).filter(Boolean).pop() ?? path
  return (
    <div>
      <div className="border-t border-zinc-200 dark:border-zinc-700" />
      <WizardStep n={1} title={`Select the ${product.noun}`} status={status(1)} canEdit={!reading && !running} onEdit={() => setOpen(1)}
                  description="A folder or a zip file on this computer, or the address of a zip."
                  summary={<>{name}<br />{product.read.split('.')[0]}.</>}>
        <Notice kind="info" className="mb-4">Your own files are never modified: the app works on a copy of them.</Notice>
        <SourceFields source={source} />
        <div className="flex items-center justify-between gap-3 mt-6">
          <button type="button" className={btnOutline} disabled={reading} onClick={onBack}><span aria-hidden="true">← </span>Back</button>
          <div className="flex gap-2">
            <button type="button" className={btnOutline} disabled={reading || !path.trim() || read} onClick={() => resolve(path)}>Read</button>
            <button type="button" aria-label="Continue to the checks" className={btnPrimary} disabled={!read || reading}
                    onClick={() => { setReached((r) => (r < 2 ? 2 : r)); setOpen(2) }}>
              Continue<span aria-hidden="true"> →</span>
            </button>
          </div>
        </div>
      </WizardStep>

      <ChecksSteps checks={checks} state={checksState} open={open} setOpen={setOpen} status={status}
                   onStarted={() => { setOpen(3); setReached(3) }} looking={`Going over the ${product.noun}…`}
                   chooseDescription={`Checks over the ${product.noun}, and how strict each one should be.`}
                   onContinue={onContinue} />
      <SourcePicker source={source} />
    </div>
  )
}

/** The first step of an AI model or an image gallery: a folder, a zip or the address of a zip. A type that has checks gets three steps. */
export default function CardSourceStep(props: Props) {
  const [checks, setChecks] = useState<CheckDef[] | null>(null)
  useEffect(() => {
    let current = true
    api.sourceChecks(props.kind)
      .then((found) => { if (current) setChecks(found.map((c) => ({ id: c.id, label: c.label, description: c.description, unit: c.unit, defaultStrictness: c.default }))) })
      .catch(() => { if (current) setChecks([]) })
    return () => { current = false }
  }, [props.kind])
  if (checks === null) return <p role="status" className="text-sm text-zinc-500 dark:text-zinc-400">Loading…</p>
  return checks.length > 0 ? <ThreeSteps {...props} checks={checks} /> : <SingleStep {...props} />
}
