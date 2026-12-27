import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import ChecksSteps, { useChecks, type CheckDef, type CheckStepNumber } from './ChecksSteps'
import SourceSelector, { isAddress } from './SourceSelector'
import Notice from './Notice'
import WizardStep from './WizardStep'
import type { LocalSourceSelection } from './LocalDirectoryForm'

const btnPrimary = 'px-4 py-2 text-sm rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'


const pause = (ms: number) => new Promise((done) => setTimeout(done, ms))

/** Whether an address is that of a git repository, which is cloned, and not that of a zip, which is downloaded.
 * What is given says which it is: an address whose path ends in .zip is a zip; ssh, git and scp-like addresses, and any other
 * http(s) address (github.com/user/repo, with or without .git), are repositories. */
export function isGitAddress(text: string): boolean {
  const value = text.trim()
  if (/^(git|ssh):\/\/\S+$/i.test(value) || /^[\w.-]+@[\w.-]+:\S+$/.test(value)) return true
  if (!/^https?:\/\//i.test(value)) return false
  try {
    return !new URL(value).pathname.toLowerCase().endsWith('.zip')
  } catch {
    return false
  }
}

/** Takes a software application from what is given: a repository is cloned, and a folder, a zip or the address of a zip is copied. */
async function resolveSoftware(path: string, sessionTaskId?: string) {
  if (!isGitAddress(path)) return api.softwareResolveSource(path, sessionTaskId)
  const source = path.trim()
  try {
    const { task_id } = await api.softwareCloneStart(source)
    for (;;) {
      await pause(1500)
      const status = await api.softwareCloneStatus(task_id)
      if (status.status === 'done' && status.path) return { status: 'valid' as const, workingDir: status.path, sourceDir: source, taskId: task_id, error: null }
      if (status.status === 'error' || status.status === 'done') return { status: 'invalid' as const, workingDir: null, sourceDir: source, taskId: task_id, error: status.error ?? 'The clone failed.' }
    }
  } catch (e) {
    return { status: 'invalid' as const, workingDir: null, sourceDir: source, taskId: sessionTaskId ?? '', error: e instanceof Error ? e.message : 'Could not start the clone.' }
  }
}

/** Takes a Camtrap DP from what is given: the address of a zip is fetched, and a folder or a zip on this computer is copied. */
async function resolveCamtrapDP(path: string, sessionTaskId?: string) {
  if (!isAddress(path)) return api.resolveLocalSource(path, sessionTaskId)
  const source = path.trim()
  // The task that was started, which is the session of the source, is kept even if asking how it goes fails.
  let taskId = sessionTaskId ?? ''
  try {
    taskId = (await api.camtrapdpFetchArchiveStart(source)).task_id
    for (;;) {
      await pause(1500)
      const status = await api.camtrapdpFetchArchiveStatus(taskId)
      // What the wizard keeps as the place of the package is the folder the zip was extracted in, as for a fetch of any address.
      if (status.status === 'done' && status.path) return { status: 'valid' as const, workingDir: status.path, sourceDir: status.path, taskId, error: null }
      if (status.status === 'error' || status.status === 'done') return { status: 'invalid' as const, workingDir: null, sourceDir: source, taskId, error: status.error ?? 'The fetch failed.' }
    }
  } catch (e) {
    return { status: 'invalid' as const, workingDir: null, sourceDir: source, taskId, error: e instanceof Error ? e.message : 'The fetch failed.' }
  }
}

const KINDS = {
  camtrapdp: {
    resolve: resolveCamtrapDP, noun: 'package', what: 'the folder with the Camtrap DP package', read: 'Package read. Go on to describe it.', example: '/path/to/my-package',
    notIt: 'That does not hold a Camtrap DP package.',
    address: { label: 'Import from a URL', placeholder: 'https://example.org/camtrapdp.zip' },
    hint: <>It needs <code>datapackage.json</code> and its three tables (<code>deployments.csv</code>, <code>media.csv</code> and <code>observations.csv</code>), in the folder or at the root of the zip. The images are not copied: they stay where <code>media.csv</code> says they are.</>,
  },
  ai_model: {
    resolve: api.modelResolveSource, noun: 'model', what: 'the folder with the model', read: 'Model read. Go on to describe it.', example: '/path/to/my-model',
    notIt: 'That does not hold an AI model.',
    hint: <>It needs the weights in <code>weights/</code>. <code>model.yaml</code> and <code>additional_info/</code> are optional; nothing else is published.</>,
  },
  software: {
    resolve: resolveSoftware, noun: 'application', what: 'the folder with the code', read: 'Application read. Go on to describe it.', example: '/path/to/my-code',
    notIt: 'That does not hold a software application.',
    address: { label: 'Import from a URL', placeholder: 'https://github.com/user/repo.git  ·  https://example.org/code.zip' },
    hint: <>It needs a <code>CITATION.cff</code> at its root. A git repository (a folder with <code>.git</code> or an address) is published at the tag of its version; a folder or a zip with no git history is taken as the code of that version.</>,
  },
  image_gallery: {
    resolve: api.galleryResolveSource, noun: 'gallery', what: 'the folder with the images', read: 'Images read. Go on to describe them.', example: '/path/to/my-images',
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
      // What is kept as the place of the source is the typed one, except for the address of a Camtrap DP, which is the folder it was got to.
      onSelectionChange({ path: found.workingDir, sourcePath: kind === 'camtrapdp' && isAddress(source) ? found.sourceDir : source, sessionTaskId: found.taskId, address: isAddress(source) ? source.trim() : undefined })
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

  return { product, path, reading, error, read, workingDir, sessionTaskIdRef, change, resolve, choose }
}

type Source = ReturnType<typeof useCardSource>

/** What chooses the source and what was found of it, the same in the one step of a type without checks and in the first of three. */
function SourceFields({ source }: { source: Source }) {
  const { product, path, reading, error, read, change, resolve, choose } = source
  return (
    <>
      <SourceSelector value={path} onType={change} onChoose={choose} busy={reading} what={product.what} address={'address' in product ? product.address : undefined}>{product.hint}</SourceSelector>
      {reading && <p role="status" className="text-sm text-zinc-500 dark:text-zinc-400 mt-3">Reading the {product.noun}…</p>}
      {error && <Notice kind="error" role="alert" className="mt-3">{error}</Notice>}
      {read && <Notice kind="info" role="status" className="mt-3">{product.read}</Notice>}
      {!read && !reading && !error && path.trim() && (
        <button type="button" className={`${btnOutline} mt-3`} onClick={() => resolve(path)}>Read</button>
      )}
    </>
  )
}

/** The first step of a type without checks: one screen, with Back, Read and Next. */
function SingleStep({ kind, onSelectionChange, onContinue, onBack, initialPath, initialSessionTaskId }: Props) {
  const source = useCardSource(kind, { onSelectionChange, initialPath, initialSessionTaskId }, () => undefined)
  const { reading, read } = source
  return (
    <div>
      <SourceFields source={source} />
      <div className="flex items-center justify-between gap-3 mt-8">
        <button type="button" className={btnOutline} disabled={reading} onClick={onBack}>Back</button>
        <div className="flex gap-2">
          <button type="button" className={btnPrimary} disabled={!read} onClick={onContinue}>Next</button>
        </div>
      </div>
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
  const { path, reading, read, product } = source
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
                  description={kind === 'software' ? 'A folder or a zip file on this computer, or the address of a zip or of a git repository.' : 'A folder or a zip file on this computer, or the address of a zip.'}
                  summary={<>{name}<br />{product.read.split('.')[0]}.</>}>
        <Notice kind="info" className="mb-4">Your own files are never modified: the app works on a copy of them.</Notice>
        <SourceFields source={source} />
        <div className="flex items-center justify-between gap-3 mt-6">
          <button type="button" className={btnOutline} disabled={reading} onClick={onBack}><span aria-hidden="true">← </span>Back</button>
          <div className="flex gap-2">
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
