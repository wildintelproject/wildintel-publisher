import { useRef, useState } from 'react'
import { api } from '../api'
import type { DeepCheckResult, StructureCheck } from '../types'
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
/** How many of the failures of a check are listed before "Show all". */
const SHOWN = 20

function SmallSpinner() {
  return <div className="w-4 h-4 border border-zinc-500 border-t-zinc-200 rounded-full animate-spin" />
}

function Figure({ tone, value, label }: { tone: string; value: number; label: string }) {
  return (
    <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 px-4 py-3">
      <p className={`text-2xl font-bold leading-tight ${tone}`}>{value.toLocaleString()}</p>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">{label}</p>
    </div>
  )
}

type Strictness = 'skip' | 'warn' | 'must'

const STRICTNESS_CHOICES: { value: Strictness; label: string }[] = [
  { value: 'skip', label: 'Skip' }, { value: 'warn', label: 'Warn' }, { value: 'must', label: 'Must pass' },
]
const STRICTNESS_ACTIVE: Record<Strictness, string> = {
  skip: 'bg-zinc-200 dark:bg-zinc-600 text-zinc-800 dark:text-zinc-100',
  warn: 'bg-amber-500 text-white',
  must: 'bg-red-600 text-white',
}
const STRICTNESS_SOFT: Record<Strictness, string> = {
  skip: 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300',
  warn: 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300',
  must: 'bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-300',
}

/** The deeper checks, each over every image or label file — see yolo_adapter.DEEP_CHECKS in the backend. */
const DEEP_CHECKS: { id: string; unit: { one: string; many: string }; label: string; description: string; defaultStrictness: Strictness }[] = [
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

type StepNumber = 1 | 2 | 3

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

  const [strictness, setStrictness] = useState<Record<string, Strictness>>(
    () => Object.fromEntries(DEEP_CHECKS.map((c) => [c.id, c.defaultStrictness])),
  )
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  const [results, setResults] = useState<DeepCheckResult[] | null>(null)
  const [reportId, setReportId] = useState<string | null>(null)
  const [openCheck, setOpenCheck] = useState<string | null>(null)
  const [showAll, setShowAll] = useState<Set<string>>(new Set())

  const structureOk = structure !== null && structure.every((c) => c.ok)
  const runnable = DEEP_CHECKS.filter((c) => strictness[c.id] !== 'skip')
  const mustFailed = (results ?? []).some((r) => !r.ok && strictness[r.check] === 'must')

  function forget() {
    setStructure(null); setTitle(null); setWorkingDir(null); setReadError(null)
    setResults(null); setReportId(null); setRunError(null); setOpen(1); setReached(1)
    onSelectionChange(null)
  }

  async function read(dir: string = path) {
    if (!dir.trim()) return
    setReading(true); setReadError(null); setStructure(null); setTitle(null); setWorkingDir(null); setResults(null); setReportId(null)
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

  async function runChecks() {
    if (!workingDir) return
    setRunning(true); setRunError(null); setResults(null); setReportId(null); setOpen(3); setReached(3)
    try {
      // How strict each one is goes along, so that a repetition runs them the same way.
      const done = await api.yoloDeepChecks(workingDir, runnable.map((c) => c.id), sessionTaskIdRef.current, strictness)
      setResults(done.results)
      setReportId(done.report_id)
      setOpenCheck(null)
      setShowAll(new Set())
    } catch (e) {
      setRunError(e instanceof Error ? e.message : 'Could not run the checks.')
    } finally {
      setRunning(false)
    }
  }

  const status = (n: StepNumber) => {
    if (n > reached) return 'locked'
    if (n === 3 && running) return 'running'
    if (n === 3 && runError) return 'error'
    return open === n ? 'open' : 'done'
  }
  const resultOf = (id: string) => results?.find((r) => r.check === id)
  const problems = (results ?? []).filter((r) => !r.ok)
  const blocking = problems.filter((r) => strictness[r.check] === 'must')
  const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
  const opened = openCheck ? resultOf(openCheck) : undefined
  const folderName = path.split(/[\\/]/).filter(Boolean).pop() ?? path
  const toggle = (set: Set<string>, id: string) => { const next = new Set(set); next.has(id) ? next.delete(id) : next.add(id); return next }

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

      <WizardStep n={2} title="Choose the checks" status={status(2)} canEdit={!running} onEdit={() => setOpen(2)}
                  description="Deeper checks over every image and label file, and how strict each one should be."
                  summary={<>{runnable.length} {runnable.length === 1 ? 'check' : 'checks'} to run</>}>
        <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 mb-3 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-zinc-50 dark:bg-zinc-800 text-xs font-medium text-zinc-500 dark:text-zinc-400">
                <th scope="col" className="px-4 py-2.5 text-left">Check</th><th scope="col" className="px-4 py-2.5 text-center">How strict</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
              {DEEP_CHECKS.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                    <span className="font-medium">{c.label}</span>
                    <span className="block text-xs text-zinc-500 dark:text-zinc-400">{c.description}.</span>
                  </td>
                  <td className="px-4 py-3 text-center">
                    <div role="radiogroup" aria-label={`How strict: ${c.label}`} className="inline-flex rounded-md border border-zinc-300 dark:border-zinc-600 overflow-hidden">
                      {STRICTNESS_CHOICES.map((choice) => (
                        <button key={choice.value} type="button" role="radio" aria-checked={strictness[c.id] === choice.value}
                                className={`px-3 py-1.5 text-xs font-medium leading-tight transition-colors ${strictness[c.id] === choice.value ? STRICTNESS_ACTIVE[choice.value] : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-700'}`}
                                onClick={() => setStrictness((s) => ({ ...s, [c.id]: choice.value }))}>{choice.label}</button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-2">
          <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Skip</strong> doesn't run the check · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Warn</strong> shows the problems but lets you continue · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Must pass</strong> blocks you until it passes.
        </p>
        <div className="flex items-center justify-between gap-3 mt-4">
          <button type="button" className={btnOutline} onClick={() => setOpen(1)}><span aria-hidden="true">← </span>Back</button>
          <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={running} onClick={runChecks}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-3.5 w-3.5 fill-current"><path d="M6 4l14 8-14 8z" /></svg>
            {runnable.length === 0 ? 'Go on without checks' : 'Run checks'}
          </button>
        </div>
      </WizardStep>

      <WizardStep n={3} title="Results" status={status(3)} canEdit={!running} onEdit={() => setOpen(3)}
                  description={reportId && !running
                    ? <>Last run just now · <a className="font-medium text-blue-600 dark:text-blue-400 hover:underline" href={api.reportUrl(reportId, 'csv')} download>Download report</a></>
                    : 'How each check went, and what failed it.'}
                  summary={results && (mustFailed ? 'A check set to Must pass failed' : 'Checks run — you can continue')}
                  badge={running ? 'Checking…' : undefined} expanded={open === 3}
                  action={results && open === 3 ? (
                    <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={running} onClick={runChecks}>
                      {running ? <SmallSpinner /> : null}{running ? 'Checking…' : 'Run again'}
                    </button>
                  ) : undefined}>
        {running && (
          <div className="flex items-center gap-3 rounded border border-zinc-300 dark:border-zinc-700 px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">
            <SmallSpinner /> Going over the images and labels…
          </div>
        )}
        {runError && <Notice kind="error" role="alert" className="mb-3">{runError}</Notice>}
        {results && !running && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4" aria-label="Summary">
              <Figure tone="text-zinc-900 dark:text-zinc-100" value={results.length} label="Checks run" />
              <Figure tone="text-emerald-600 dark:text-emerald-400" value={results.length - problems.length} label="Checks passed" />
              <Figure tone="text-amber-600 dark:text-amber-400" value={problems.length} label={problems.length === 1 ? 'Check with problems' : 'Checks with problems'} />
              <Figure tone="text-amber-600 dark:text-amber-400" value={problems.reduce((sum, r) => sum + r.total, 0)} label="Problems found" />
            </div>
            <Notice role="status" className="mb-4" kind={problems.length === 0 ? 'success' : blocking.length > 0 ? 'error' : 'warning'}>
              {results.length === 0
                ? 'No check was run.'
                : problems.length === 0
                  ? 'Every check passed.'
                  : <>{plural(problems.length, 'check found', 'checks found')} problems. {
                      blocking.length > 0
                        ? `${plural(blocking.length, 'is', 'are')} set to Must pass — resolve ${blocking.length === 1 ? 'it' : 'them'} to continue.`
                        : DEEP_CHECKS.some((c) => strictness[c.id] === 'must') ? 'The ones set to Must pass passed, so you can continue.' : 'None is set to Must pass, so you can continue.'
                    }</>}
            </Notice>
            <div className="max-h-[36rem] overflow-y-auto rounded-lg border border-zinc-200 dark:border-zinc-700 mb-3">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-zinc-50 dark:bg-zinc-800 text-xs font-medium text-zinc-500 dark:text-zinc-400">
                    <th scope="col" className="px-4 py-2.5 w-12"><span className="sr-only">Status</span></th>
                    <th scope="col" className="px-4 py-2.5 text-left">Check</th>
                    <th scope="col" className="px-4 py-2.5 text-center">How strict</th>
                    <th scope="col" className="px-4 py-2.5 text-right">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
                  {DEEP_CHECKS.map((c) => {
                    const level = strictness[c.id]
                    const r = resultOf(c.id)
                    return (
                      <tr key={c.id}>
                        <td className="pl-4 py-3 text-center align-middle">
                          {!r
                            ? <span aria-hidden="true" className="text-zinc-400 dark:text-zinc-600">–</span>
                            : r.ok
                              ? <span role="img" aria-label={`${c.label}: passed`} title="Passed" className="inline-flex text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
                              : level === 'must'
                                ? <span role="img" aria-label={`${c.label}: failed`} title="Failed — it is required to continue" className="inline-flex text-red-500"><StatusIcon kind="error" className="h-5 w-5" /></span>
                                : <span role="img" aria-label={`${c.label}: failed`} title="Failed" className="inline-flex text-amber-500"><StatusIcon kind="warning" className="h-5 w-5" /></span>}
                        </td>
                        <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                          <span className="font-medium">{c.label}</span>
                          <span className="block text-xs text-zinc-500 dark:text-zinc-400">{r ? r.message : `${c.description}.`}</span>
                        </td>
                        <td className="px-4 py-3 text-center">
                          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STRICTNESS_SOFT[level]}`}>{STRICTNESS_CHOICES.find((x) => x.value === level)!.label}</span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {!r ? <span className="text-xs text-zinc-400 dark:text-zinc-500">Skipped</span> : (
                            <button type="button" disabled={r.ok} aria-expanded={r.ok ? undefined : openCheck === c.id}
                                    aria-label={r.ok ? undefined : `${openCheck === c.id ? 'Close' : 'Open'} the failures of ${c.label}`}
                                    className="inline-flex flex-col items-end gap-0.5 enabled:hover:opacity-80" onClick={() => setOpenCheck((cur) => (cur === c.id ? null : c.id))}>
                              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${r.ok ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300' : 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300'}`}>
                                {r.ok ? 'Passed' : 'Failed'}
                              </span>
                              <span className="text-xs text-zinc-500 dark:text-zinc-400">{r.ok ? '0' : `${r.total.toLocaleString('en-US')} ${r.total === 1 ? c.unit.one : c.unit.many}`}</span>
                            </button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {opened && !opened.ok && (
              <section aria-label={`Failures of ${opened.label}`} className="rounded-lg border border-zinc-200 dark:border-zinc-700 p-4 mb-3">
                <div className="flex items-start justify-between gap-3 mb-2">
                  <div>
                    <h5 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{opened.label}</h5>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">{opened.failure_message}</p>
                  </div>
                  <button type="button" className={btnOutline} onClick={() => setOpenCheck(null)}><span aria-hidden="true">← </span>Back</button>
                </div>
                <ul className="max-h-60 overflow-y-auto rounded border border-zinc-200 dark:border-zinc-800 divide-y divide-zinc-200 dark:divide-zinc-800 text-xs font-mono">
                  {(showAll.has(opened.check) ? opened.failures : opened.failures.slice(0, SHOWN)).map((item) => <li key={item} className="px-2 py-1 break-all">{item}</li>)}
                </ul>
                {!showAll.has(opened.check) && opened.failures.length > SHOWN && (
                  <button type="button" className="mt-2 text-xs text-blue-600 dark:text-blue-400 hover:underline" onClick={() => setShowAll((cur) => toggle(cur, opened.check))}>
                    Show all {opened.failures.length.toLocaleString('en-US')}
                  </button>
                )}
                {opened.truncated && <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{opened.total.toLocaleString('en-US')} in all — the report lists the first {opened.failures.length.toLocaleString('en-US')}.</p>}
              </section>
            )}
          </>
        )}
        <div className="flex items-center justify-between gap-3 mt-4">
          <button type="button" className={btnOutline} disabled={running} onClick={() => setOpen(2)}><span aria-hidden="true">← </span>Back</button>
          <button type="button" aria-label="Continue to the metadata" className={btnPrimary} disabled={running || !results || mustFailed} onClick={onContinue}>
            Continue<span aria-hidden="true"> →</span>
          </button>
        </div>
      </WizardStep>

      {picker && (
        <DirectoryPicker initialPath={path && sourceKind(path) !== 'url' ? path : undefined} zip={picker === 'zip'} ndjson
                         title={picker === 'zip' ? ZIP_PICKER_TITLE : PICKER_TITLE}
                         onSelect={(chosen) => { setPath(chosen); forget(); void read(chosen) }} onClose={() => setPicker(null)} />
      )}
    </div>
  )
}
