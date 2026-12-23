import { useRef, useState } from 'react'
import { api } from '../api'
import type { StructureCheck } from '../types'
import ChecksSteps, { useChecks, type CheckDef, type CheckStepNumber } from './ChecksSteps'
import DirectoryPicker from './DirectoryPicker'
import Notice, { BadgeIcon, StatusIcon } from './Notice'
import WizardStep from './WizardStep'
import type { LocalSourceSelection } from './LocalDirectoryForm'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const btnPrimary = 'px-4 py-2 text-sm rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'

const PICKER_TITLE = 'Select the directory'
const ZIP_PICKER_TITLE = 'Select the zip or NDJSON file'

/** What a text stands for, as the backend reads it (see products/domain/yolo_source.py). */
function sourceKind(text: string): 'folder' | 'zip' | 'url' {
  const value = text.trim().toLowerCase()
  if (value.startsWith('http://') || value.startsWith('https://')) return 'url'
  return value.endsWith('.zip') || value.endsWith('.ndjson') ? 'zip' : 'folder'
}

/** Whether the text names an Ultralytics NDJSON file (or the address of one), whose images are downloaded. */
function isNdjson(text: string): boolean {
  return text.trim().toLowerCase().split(/[?#]/)[0].endsWith('.ndjson')
}

const KIND_HINT = {
  folder: 'A folder: the images and labels are read where they are.',
  zip: 'A zip file: it is extracted into a folder of the app, which takes disk space until the publication ends.',
  url: 'The address of a zip: it is downloaded and extracted, which takes time and disk space. Direct links only, with no password.',
}
const NDJSON_HINT = 'An NDJSON file: it lists the address of each image, and the images are downloaded from there, which takes time and disk space. Addresses that expire (such as those of the Ultralytics Platform) must still be valid.'
function SmallSpinner() {
  return <div className="w-4 h-4 border border-zinc-500 border-t-zinc-200 rounded-full animate-spin" />
}

/** The deeper checks, each over every image or label file — see yolo_adapter.DEEP_CHECKS in the backend. */
const DEEP_CHECKS: CheckDef[] = [
  { id: 'image_labels', unit: { one: 'image', many: 'images' }, label: 'Every image has a label file', defaultStrictness: 'warn',
    description: 'An image with no label file is read as a background image, which is fine only if that is what it is' },
  { id: 'orphan_labels', unit: { one: 'label file', many: 'label files' }, label: 'Every label file has an image', defaultStrictness: 'warn',
    description: 'A label file with no image of the same name in its split has nothing to describe, and is published as it is' },
  { id: 'class_use', unit: { one: 'class', many: 'classes' }, label: 'Every declared class appears in the labels', defaultStrictness: 'warn',
    description: 'A class listed in data.yaml that no label uses has no examples to learn from' },
  { id: 'class_ids', unit: { one: 'label line', many: 'label lines' }, label: 'Every label uses a declared class', defaultStrictness: 'must',
    description: 'A label with a class id that data.yaml does not list cannot be published' },
  { id: 'split_leakage', unit: { one: 'image', many: 'images' }, label: 'No image is in more than one split', defaultStrictness: 'warn',
    description: 'The same image in train and in val or test: the evaluation then sees what the model trained on, and its numbers look better than they are' },
  { id: 'repeated_images', unit: { one: 'image', many: 'images' }, label: 'No image is repeated inside a split', defaultStrictness: 'warn',
    description: 'The same image twice in a split weighs more in the training and counts twice in the evaluation' },
  { id: 'near_duplicates', unit: { one: 'image', many: 'images' }, label: 'No image has a look-alike in another split', defaultStrictness: 'skip',
    description: 'Photos that look alike (a burst of the same animal) shared out between splits leak as well. It decodes every image, so it takes longer, and it can flag photos that merely look similar' },
  { id: 'gps_images', unit: { one: 'image', many: 'images' }, label: 'No image carries GPS coordinates', defaultStrictness: 'must',
    description: 'The EXIF data of a photo can say where it was taken, and it is published with the image. Remove it from the images, or choose Warn if you mean to publish the position' },
]

interface Props {
  /** Called with the working copy once the folder is read and resolved, or null while it is not. */
  onSelectionChange: (selection: LocalSourceSelection | null) => void
  /** Go on to the next step of the wizard. */
  onContinue: () => void
  /** Back to the previous step of the wizard. */
  onBack: () => void
  initialPath?: string
  initialSessionTaskId?: string
}

type StepNumber = CheckStepNumber

/** A YOLO dataset's first step: pick the folder and see its structure read, choose the deeper checks, and see how they went
 * — three steps in the shape of wildintel-uploader's "Select the folder / Choose the checks / Results". */
export default function YoloFolderSteps({ onSelectionChange, onContinue, onBack, initialPath, initialSessionTaskId }: Props) {
  const [open, setOpen] = useState<StepNumber>(1)
  // The furthest step reached by going on: the ones after it stay locked, the ones before it are done (and editable).
  const [reached, setReached] = useState<StepNumber>(1)
  const [path, setPath] = useState(initialPath ?? '')
  const [browsing, setBrowsing] = useState(false)
  const [picker, setPicker] = useState<'folder' | 'zip' | null>(null)
  const sessionTaskIdRef = useRef<string | undefined>(initialSessionTaskId)

  const [reading, setReading] = useState(false)
  const [readError, setReadError] = useState<string | null>(null)
  const [structure, setStructure] = useState<StructureCheck[] | null>(null)
  const [title, setTitle] = useState<string | null>(null)
  const [workingDir, setWorkingDir] = useState<string | null>(null)

  const checksState = useChecks(DEEP_CHECKS, (ids, strictness) => api.yoloDeepChecks(workingDir ?? '', ids, sessionTaskIdRef.current, strictness))
  const { running } = checksState
  const structureOk = structure !== null && structure.every((c) => c.ok)

  function forget() {
    setStructure(null); setTitle(null); setWorkingDir(null); setReadError(null)
    checksState.forgetResults(); setOpen(1); setReached(1)
    onSelectionChange(null)
  }

  async function read(dir: string = path) {
    if (!dir.trim()) return
    setReading(true); setReadError(null); setStructure(null); setTitle(null); setWorkingDir(null); checksState.forgetResults()
    onSelectionChange(null)
    try {
      const asFolder = sourceKind(dir) === 'folder'
      // The source is resolved first, and the structure is read on what comes out: the working copy, the dataset as it
      // will be read (a Roboflow folder or zip is arranged there, and an NDJSON file is built there). Only when there is
      // none is the folder itself read, to say what is wrong with it.
      const resolved = await api.yoloResolveLocalSource(dir, sessionTaskIdRef.current)
      sessionTaskIdRef.current = resolved.taskId
      const checked = resolved.workingDir ?? (asFolder ? dir : resolved.datasetDir)
      if (checked) {
        const found = await api.yoloStructureCheck(checked)
        // Without a data.yaml there is no list worth showing: the error of the source says what is missing.
        const hasConfig = found.checks.some((c) => c.check === 'data_yaml' && c.ok)
        if (resolved.status === 'valid' || hasConfig) {
          setStructure(found.checks)
          if (!found.ok) return
        }
      }
      if (resolved.status !== 'valid' || !resolved.workingDir) {
        setReadError(resolved.error ?? 'Not a valid YOLO dataset.')
        return
      }
      const summary = await api.generateProductMetadata(resolved.workingDir, 'yolo', undefined, undefined, undefined, undefined, resolved.taskId)
      setTitle(summary.title ?? null)
      setWorkingDir(resolved.workingDir)
      onSelectionChange({ path: resolved.workingDir, sourcePath: dir, sessionTaskId: resolved.taskId })
    } catch (e) {
      setReadError(e instanceof Error ? e.message : 'Could not read this directory.')
    } finally {
      setReading(false)
    }
  }

  async function handleBrowse(kind: 'folder' | 'zip') {
    setBrowsing(true)
    // Start where what is written is, unless it is an address.
    const start = path && sourceKind(path) !== 'url' ? path : undefined
    try {
      const { path: chosen } = kind === 'zip'
        ? await api.fsPickZip(start, ZIP_PICKER_TITLE, true) : await api.fsPickDirectory(start, PICKER_TITLE)
      if (chosen) { setPath(chosen); forget(); void read(chosen) }
    } catch {
      setPicker(kind)
    } finally {
      setBrowsing(false)
    }
  }

  const status = (n: StepNumber) => {
    if (n > reached) return 'locked'
    if (n === 3 && running) return 'running'
    if (n === 3 && checksState.runError) return 'error'
    return open === n ? 'open' : 'done'
  }
  const folderName = path.split(/[\\/]/).filter(Boolean).pop() ?? path

  return (
    <div>
      <div className="border-t border-zinc-200 dark:border-zinc-700" />

      <WizardStep n={1} title="Select the dataset" status={status(1)} canEdit={!reading && !running} onEdit={() => setOpen(1)}
                  description="A folder, a zip file or an Ultralytics NDJSON file on this computer, or the address of a zip or an NDJSON."
                  summary={<>{title ?? folderName}<br />{structure?.find((c) => c.check === 'images')?.message}</>}>
        <Notice kind="info" className="mb-4">
          Your original folder is never modified: the app works on a copy of data.yaml, and the images and labels stay where they are.
        </Notice>
        <div className="mb-4">
          <label className={labelClass} htmlFor="yolo-source-dir">Folder, zip file or URL</label>
          <div className="flex gap-2">
            <input id="yolo-source-dir" className={`${inputClass} flex-1`} placeholder="/path/to/dataset  ·  /path/to/dataset.zip  ·  /path/to/dataset.ndjson  ·  https://…/dataset.zip" value={path}
                   onChange={(e) => { setPath(e.target.value); forget() }} />
            <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={browsing || reading} onClick={() => void handleBrowse('folder')}>
              {browsing && <SmallSpinner />}
              Folder…
            </button>
            <button type="button" className={btnOutline} disabled={browsing || reading} onClick={() => void handleBrowse('zip')}>ZIP / NDJSON…</button>
          </div>
          {path.trim() && <p className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-400">{isNdjson(path) ? NDJSON_HINT : KIND_HINT[sourceKind(path)]}</p>}
        </div>
        {reading ? (
          <div className="flex items-center gap-3 rounded border border-zinc-300 dark:border-zinc-700 px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">
            <SmallSpinner /> {sourceKind(path) === 'url' ? 'Downloading and reading the dataset…' : 'Reading the structure of the dataset…'}
          </div>
        ) : structure ? (
          <div className={`rounded border px-4 py-3 ${structureOk && !readError
            ? 'border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40'
            : 'border-red-300 dark:border-red-800 bg-red-50 dark:bg-red-950/40'}`} role={structureOk && !readError ? 'status' : 'alert'}>
            <div className="flex items-center gap-3">
              <div aria-hidden="true" className={`w-8 h-8 shrink-0 rounded-full flex items-center justify-center text-white font-bold ${structureOk && !readError ? 'bg-emerald-600' : 'bg-red-600'}`}>
                <BadgeIcon kind={structureOk && !readError ? 'tick' : 'alert'} className="h-4 w-4" />
              </div>
              <div className="flex-1 min-w-0 text-sm">
                <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                  {structureOk && !readError ? 'The YOLO structure was read correctly' : 'The YOLO structure has problems'}
                </p>
                {title && <p className="text-zinc-600 dark:text-zinc-400">{title}</p>}
              </div>
              <button type="button" className={btnOutline} onClick={() => read()}>Check again</button>
            </div>
            <ul className="mt-3 space-y-1.5 text-sm">
              {structure.map((c) => (
                <li key={c.check} className="flex items-start gap-2">
                  <StatusIcon kind={c.ok ? 'success' : 'error'} className={`h-4 w-4 mt-0.5 ${c.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'}`} />
                  <span className="min-w-0">
                    <span className="font-medium text-zinc-800 dark:text-zinc-200">{c.label}</span>
                    <span className={`block break-words ${c.ok ? 'text-zinc-600 dark:text-zinc-400' : 'text-red-700 dark:text-red-400'}`}>{c.message}</span>
                  </span>
                </li>
              ))}
            </ul>
            {readError && <p className="mt-2 text-sm text-red-700 dark:text-red-400 break-words">{readError}</p>}
          </div>
        ) : readError ? (
          <p className="text-sm text-red-600 dark:text-red-400">{readError}</p>
        ) : path.trim() ? (
          <button type="button" className={btnOutline} onClick={() => read()}>Check the structure</button>
        ) : null}
        <div className="flex justify-between items-center mt-4">
          <button type="button" className={btnOutline} disabled={reading} onClick={onBack}><span aria-hidden="true">← </span>Back</button>
          <button type="button" aria-label="Continue to the checks" className={btnPrimary} disabled={!structureOk || !workingDir || reading} onClick={() => { setReached((r) => (r < 2 ? 2 : r)); setOpen(2) }}>
            Continue<span aria-hidden="true"> →</span>
          </button>
        </div>
      </WizardStep>

      <ChecksSteps checks={DEEP_CHECKS} state={checksState} open={open} setOpen={setOpen} status={status}
                   onStarted={() => { setOpen(3); setReached(3) }} looking="Going over the images and labels…"
                   chooseDescription="Deeper checks over every image and label file, and how strict each one should be."
                   onContinue={onContinue} />

      {picker && (
        <DirectoryPicker initialPath={path && sourceKind(path) !== 'url' ? path : undefined} zip={picker === 'zip'} ndjson
                         title={picker === 'zip' ? ZIP_PICKER_TITLE : PICKER_TITLE}
                         onSelect={(chosen) => { setPath(chosen); forget(); void read(chosen) }} onClose={() => setPicker(null)} />
      )}
    </div>
  )
}
