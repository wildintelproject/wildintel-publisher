import { useState, type ReactNode } from 'react'
import { api } from '../api'
import DirectoryPicker from './DirectoryPicker'

const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50 inline-flex items-center gap-2'
const inputClass = 'flex-1 px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono focus:outline-none focus:ring-1 focus:ring-blue-500'

const FOLDER_TITLE = 'Select the directory'

/** Whether a text is the address of something on the web. */
export const isAddress = (text: string) => /^https?:\/\//i.test(text.trim())

interface Props {
  /** What is selected: a path on this computer or an address, or nothing. */
  value: string
  /** The address field is being typed in: what was read of the source is no longer valid. */
  onType: (text: string) => void
  /** A folder or a file was chosen with a button, or an address was imported: read it. */
  onChoose: (source: string) => void
  /** Something is being read. */
  busy: boolean
  /** Whether a file may also be an NDJSON file (an AI Dataset), not only a zip. */
  ndjson?: boolean
  /** What is looked for in a folder, said in the box: "a folder with the images". */
  what: string
  /** The label and the example of the address field, where the address may be of something else than a zip. */
  address?: { label: string; placeholder: string }
  /** What goes under the box. */
  children?: ReactNode
}

/** The way to choose where a product comes from: a folder or a file on this computer, with two buttons, or the address of a zip.
 *
 * The box is only a frame: a browser does not tell where a dropped folder is on the disk, and the app works on paths of this computer,
 * so nothing is dropped on it. */
export default function SourceSelector({ value, onType, onChoose, busy, ndjson = false, what, address: addressText, children }: Props) {
  const [picker, setPicker] = useState<'folder' | 'zip' | null>(null)
  const [browsing, setBrowsing] = useState(false)
  const [address, setAddress] = useState(isAddress(value) ? value : '')
  const local = value.trim() && !isAddress(value) ? value : ''
  const files = ndjson ? '.zip, .ndjson' : '.zip'
  const zipTitle = ndjson ? 'Select the zip or NDJSON file' : 'Select the zip file'

  function choose(source: string) {
    setAddress(isAddress(source) ? source : '')
    onChoose(source)
  }

  async function browse(kind: 'folder' | 'zip') {
    setBrowsing(true)
    try {
      const { path } = kind === 'zip'
        ? await api.fsPickZip(local || undefined, zipTitle, ndjson) : await api.fsPickDirectory(local || undefined, FOLDER_TITLE)
      if (path) choose(path)
    } catch {
      // Where the system's own window cannot be opened, the app's list of folders is.
      setPicker(kind)
    } finally {
      setBrowsing(false)
    }
  }

  return (
    <div>
      <div className="rounded-xl border-2 border-dashed border-zinc-300 dark:border-zinc-700 px-6 py-8 text-center">
        <div aria-hidden="true" className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800 text-blue-500">
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 16V5m0 0l-4 4m4-4l4 4M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" />
          </svg>
        </div>
        <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">Select {what}, or a file (<code className="font-mono text-xs">{files}</code>)</p>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400 break-all">
          {local ? <>Selected: <code className="font-mono">{local}</code></> : 'On this computer: it is read where it is.'}
        </p>
        <div className="mt-4 flex justify-center gap-2">
          <button type="button" className={btnOutline} disabled={busy || browsing} onClick={() => void browse('folder')}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinejoin="round"><path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" /></svg>
            Select folder
          </button>
          <button type="button" className={btnOutline} disabled={busy || browsing} onClick={() => void browse('zip')}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinejoin="round"><path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8l-5-5zM14 3v5h5" /></svg>
            Select file
          </button>
        </div>
      </div>

      <div className="my-4 flex items-center gap-3 text-xs text-zinc-500 dark:text-zinc-400" aria-hidden="true">
        <span className="h-px flex-1 bg-zinc-200 dark:bg-zinc-700" /> or <span className="h-px flex-1 bg-zinc-200 dark:bg-zinc-700" />
      </div>

      <label htmlFor="source-address" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">{addressText?.label ?? 'Import from a direct URL'}</label>
      <div className="flex gap-2">
        <input id="source-address" type="text" className={inputClass} value={address} placeholder={addressText?.placeholder ?? 'https://example.com/dataset.zip'}
               onChange={(e) => { setAddress(e.target.value); onType(e.target.value) }}
               onKeyDown={(e) => { if (e.key === 'Enter' && address.trim()) choose(address.trim()) }} />
        <button type="button" className={btnOutline} disabled={busy || !address.trim()} onClick={() => choose(address.trim())}>Import</button>
      </div>
      {children && <div className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">{children}</div>}

      {picker && (
        <DirectoryPicker initialPath={local || undefined} zip={picker === 'zip'} ndjson={picker === 'zip' && ndjson}
                         title={picker === 'zip' ? zipTitle : FOLDER_TITLE}
                         onSelect={(chosen) => { setPicker(null); choose(chosen) }} onClose={() => setPicker(null)} />
      )}
    </div>
  )
}
