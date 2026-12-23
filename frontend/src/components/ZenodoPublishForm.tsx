import { useEffect, useState } from 'react'
import { api } from '../api'
import { preparedCoreFiles } from '../productFiles'
import ChoiceCards, { type Choice } from './ChoiceCards'
import { LockedChoice, Section } from './FormSection'
import InstancePicker from './InstancePicker'
import type { OutputMode, ProductType, Publication } from '../types'

const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono'
const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-400 dark:border-zinc-500 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50 flex items-center gap-2'
const btnPrimary = 'px-6 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2'
const successPanel = 'flex items-start gap-2.5 px-3.5 py-2.5 rounded-lg border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 text-sm'

function SmallSpinner() {
  return <div className="w-4 h-4 border border-zinc-500 border-t-zinc-200 rounded-full animate-spin" />
}

function PrimarySpinner() {
  return <div className="w-4 h-4 border border-white/60 border-t-white rounded-full animate-spin" />
}

function CheckIcon() {
  return (
    <svg className="w-4 h-4 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
    </svg>
  )
}

/** Everything ZenodoPublishForm collects — handed to the wizard via
 * onConfigured, and later replayed by the wizard's own execution runner
 * (see WizardPage's runPublishSequence) to actually call
 * api.zenodoStartPublish once every selected repository has been
 * configured. hfhRepoId is deliberately NOT part of this: in link mode it's
 * only known once the previous repository in the publish order has
 * actually published, so the wizard resolves it live, right before this
 * repo's turn to publish — see WizardPage. */
export interface ZenodoPublishConfig {
  token: string
  environment: string
  communities: string
  mirrorImages: boolean
  outputMode: OutputMode
  outputDir: string
  /** Camtrap DP + Mirror only — see common.fit_images_to_size. Ignored
   * (no-op) for any other product type or mode. */
  fitArchiveSize: boolean
  /** GiB budget for camtrapdp.zip — undefined means "Zenodo's own real
   * per-file upload cap" (50 GiB). */
  maxZipFile?: number
  minImageEdge: number
  /** Numeric id of an already-published Zenodo deposition to create a
   * proper linked NEW VERSION of (shares its conceptrecid/conceptdoi) —
   * takes priority over creating a brand new, unrelated deposition. Blank
   * creates a new deposition instead. Pick one from the "Search existing
   * depositions" button below, or type it by hand. */
  existingDepositionId: string
}

interface Props {
  /** No token is required, and "Test token" is pointless, when the whole
   * publish is a simulation (see WizardPage's dryRun) — nothing is ever
   * actually sent to Zenodo; the DOI is faked instead (see
   * services.publish_orchestrator's dry-run branches). */
  dryRun?: boolean
  /** Changes the "Mode" section's copy for Software Application (no HFH
   * target — "Link" doesn't mean "point at an HFH copy" here, since there
   * isn't one; see the reworded labels below). Camtrap DP/YOLO's usual
   * wording is used whenever this is omitted or any other product type. */
  productType?: ProductType | null
  /** Reports this form's current output directory whenever it changes, so a
   * later step in the publish order can use it as its own inputDir. */
  onOutputDirChange?: (dir: string) => void
  /** A previously-collected config for this same repository — given when
   * the user goes Back to re-visit a step they already configured (see
   * WizardPage's Back button in the "configuring one repository at a time"
   * screen). Seeds every field from it instead of settings.toml/blank, so
   * going back doesn't throw away what was already typed. */
  initialConfig?: ZenodoPublishConfig
  /** Renders a "Back to X" button next to Continue, at the same height,
   * instead of Continue alone — omitted for the first repository in the
   * publish order (see WizardPage), which has nothing to go back to. */
  onBack?: () => void
  backLabel?: string
  /** Text of the button that confirms this form. */
  continueLabel?: string
  /** Called once the user confirms this repository's configuration is
   * complete — the wizard collects one of these per selected repository
   * before actually publishing anything (see WizardPage). */
  /** New dataset vs. new version (see PublicationKindPicker) — hides the
   * existing-record field for a new dataset, and pre-fills it (plus its
   * environment) from the previous version's own record otherwise. Omitted
   * (e.g. a resumed session) keeps the field as a plain optional one. */
  publication?: Publication | null
  onConfigured: (config: ZenodoPublishConfig) => void
}

type TestStatus = 'idle' | 'testing' | 'ok' | 'error'

export default function ZenodoPublishForm({ dryRun, productType, publication, onOutputDirChange, initialConfig, onBack, backLabel, continueLabel = 'Continue', onConfigured }: Props) {
  const found = publication?.kind === 'version' ? publication.previous?.zenodo ?? null : null
  const [form, setForm] = useState(() => ({
    outputDir: initialConfig?.outputDir ?? '',
    environment: initialConfig?.environment ?? found?.environment ?? 'sandbox',
    existingDepositionId: initialConfig?.existingDepositionId ?? found?.record_id ?? '',
  }))
  const [mirrorImages, setMirrorImages] = useState(productType === 'yolo' || productType === 'ai_model' || productType === 'image_gallery' || (initialConfig?.mirrorImages ?? true))
  const [outputMode, setOutputMode] = useState<OutputMode>(initialConfig?.outputMode ?? 'prepared')
  const [fitArchiveSize, setFitArchiveSize] = useState(initialConfig?.fitArchiveSize ?? true)
  const [maxZipFile, setMaxZipFile] = useState(initialConfig?.maxZipFile?.toString() ?? '')
  // Results of the "Search existing depositions" button below (see
  // handleSearchDepositions) — the token's own published depositions on
  // form.environment, so the user can pick an existingDepositionId from a
  // list instead of typing/tracking a numeric id by hand. Cleared (back to
  // 'idle') whenever the environment changes, since a stale result list
  // would no longer reflect it.
  const [depositionSearch, setDepositionSearch] = useState<{
    status: TestStatus; message: string; results: { id: string; title: string }[]
  }>({ status: 'idle', message: '', results: [] })
  const [minImageEdge, setMinImageEdge] = useState(initialConfig?.minImageEdge?.toString() ?? '640')
  // Saved per environment (sandbox/production have their own token and communities).
  const [savedTokens, setSavedTokens] = useState<Record<'sandbox' | 'production', boolean>>({ sandbox: false, production: false })
  const [savedCommunities, setSavedCommunities] = useState<Record<string, string | null>>({})
  const hasSavedToken = savedTokens[form.environment as 'sandbox' | 'production'] ?? false


  // Prefill from settings.toml — the same file 'zenodo config' reads/writes
  // on the CLI. The token itself is never sent to the frontend; leaving it
  // blank later reuses whatever is already saved. Form fields are left
  // alone when initialConfig is given (going Back) — those values are
  // already known-good, no need to re-fetch them. hasSavedToken is fetched
  // regardless, though: it isn't a form field the user could have typed
  // over, and going Back with an initialConfig whose own token was left
  // blank (relying on the saved one) would otherwise leave canContinue
  // permanently false — the Continue button stuck disabled with no way to
  // re-enable it short of typing a token that was never needed in the
  // first place.
  useEffect(() => {
    api.zenodoGetConfig()
      .then((config) => {
        setSavedTokens(config.has_token_by_environment)
        setSavedCommunities(config.communities_by_environment)
        if (initialConfig) return
        const environment = found?.environment ?? config.environment
        setForm((f) => ({
          ...f,
          outputDir: config.output_dir,
          environment,
        }))
      })
      .catch(() => {})
  }, [initialConfig])

  // Deliberately depends only on form.outputDir, not onOutputDirChange: the
  // parent passes a fresh inline function on every render, so including it
  // here would refire this effect (and the parent setState it triggers) on
  // every render, looping forever.
  useEffect(() => {
    onOutputDirChange?.(form.outputDir)
  }, [form.outputDir])

  function setField(key: keyof typeof form, value: string) {
    setForm((f) => ({ ...f, [key]: value }))
    // A stale result list would no longer reflect the environment it was
    // searched under.
    if (key === 'environment') setDepositionSearch({ status: 'idle', message: '', results: [] })
  }

  const canContinue = (dryRun ? form.outputDir !== '' : form.outputDir !== '' && hasSavedToken)
    // A new version must be created from the previous version's own record.
    && !(found && form.existingDepositionId.trim() === '')

  async function handleSearchDepositions() {
    setDepositionSearch({ status: 'testing', message: '', results: [] })
    try {
      const results = await api.zenodoDepositions(form.environment, '')
      setDepositionSearch({
        status: 'ok',
        message: results.length === 0 ? 'No published depositions found yet.' : '',
        results,
      })
    } catch (e) {
      setDepositionSearch({
        status: 'error', results: [],
        message: e instanceof Error ? e.message : 'Could not search for existing depositions.',
      })
    }
  }

  function handleContinue() {
    onConfigured({
      token: '', environment: form.environment, communities: savedCommunities[form.environment] ?? '',
      mirrorImages, outputMode, outputDir: form.outputDir,
      fitArchiveSize, maxZipFile: maxZipFile !== '' ? Number(maxZipFile) : undefined,
      minImageEdge: minImageEdge !== '' ? Number(minImageEdge) : 640,
      existingDepositionId: form.existingDepositionId,
    })
  }

  // Only Camtrap DP's own self-contained camtrapdp.zip risks hitting
  // Zenodo's per-file upload cap — Software's whole-repo mirror and YOLO's
  // already-local images/ tree are both a no-op here either way (see
  // common.fit_images_to_size/zenodo.prepare_zenodo_export), so there's
  // nothing useful to show for them.
  const showArchiveSizeOptions = mirrorImages && productType === 'camtrapdp'

  // An AI Dataset has no choice: its images are local files with no other host to link to.
  const modeOptions: Choice<'self-contained' | 'link'>[] = productType === 'yolo' ? [
    { value: 'self-contained', title: 'Self-contained', description: 'Images and labels are always included in full.' },
    { value: 'link', title: 'Link', description: 'Not available: the images are local files with no other host to link to.', disabled: true },
  ] : productType === 'software' ? [
    { value: 'self-contained', title: 'Self-contained', description: 'Bundles the whole repository (at the version cited in CITATION.cff) into a single zip.' },
    { value: 'link', title: 'Reference only', description: 'The generated README.md, CITATION.cff, LICENSE, codemeta.json and checksums are uploaded, citing the GitHub repository directly — the source code itself is not copied here.' },
  ] : [
    { value: 'self-contained', title: 'Self-contained', description: "Downloads the public images and bundles them inside Zenodo's own camtrapdp.zip, so the record doesn't depend on any other host." },
    { value: 'link', title: 'Link', description: "The repository stores links to where the product's items (the images) already live on Hugging Face Hub, instead of a copy." },
  ]

  return (
    <div>
      {!mirrorImages && (
        <p className={hintClass + ' mb-4'}>
          The linked Hugging Face Hub repository will be detected automatically once the previous
          repository in the publish order has published — nothing to fill in here.
        </p>
      )}

      <Section title="Where to publish">
        <div>
          <InstancePicker
            name="zenodo-environment" repository="Zenodo"
            value={form.environment} onChange={(env) => setField('environment', env)}
            hasToken={savedTokens} communities={savedCommunities} dryRun={dryRun}
          />
        </div>

        {(publication?.kind === 'version' || (!publication && form.existingDepositionId.trim() !== '')) && (
          <div className="mb-6">
            <label className={labelClass} htmlFor="zenodo-existing-deposition-id">
              {found ? `Previous version's Zenodo record ID` : 'Zenodo record ID (leave blank to create a new deposition)'}
            </label>
            <div className="flex gap-2">
              <input
                id="zenodo-existing-deposition-id"
                className={inputClass}
                placeholder="Numeric id — leave blank to create a new deposition"
                value={form.existingDepositionId}
                onChange={(e) => setField('existingDepositionId', e.target.value)}
              />
              <button
                type="button" className={btnOutline}
                disabled={!hasSavedToken || depositionSearch.status === 'testing'}
                onClick={handleSearchDepositions}
              >
                {depositionSearch.status === 'testing' && <SmallSpinner />}
                {depositionSearch.status === 'testing' ? 'Searching…' : 'Search existing depositions'}
              </button>
            </div>
            <p className={hintClass}>
              Publishing this run creates a proper linked new version of that exact deposition instead
              of an unrelated one — takes priority over creating a brand new deposition. Search looks up
              your own already-published depositions on the selected environment.
            </p>
            {depositionSearch.status === 'error' && (
              <p className="text-sm text-red-600 dark:text-red-400 mt-1">{depositionSearch.message}</p>
            )}
            {depositionSearch.status === 'ok' && depositionSearch.message && (
              <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">{depositionSearch.message}</p>
            )}
            {depositionSearch.status === 'ok' && depositionSearch.results.length > 0 && (
              <ul className="mt-2 border border-zinc-300 dark:border-zinc-700 rounded divide-y divide-zinc-200 dark:divide-zinc-700 max-h-48 overflow-y-auto">
                {depositionSearch.results.map((d) => (
                  <li key={d.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setField('existingDepositionId', d.id)
                        setDepositionSearch({ status: 'idle', message: '', results: [] })
                      }}
                      className="w-full text-left px-3 py-2 text-sm hover:bg-blue-50 dark:hover:bg-blue-950/30"
                    >
                      <div className="text-zinc-900 dark:text-zinc-100">{d.title}</div>
                      <div className="text-xs text-zinc-500 dark:text-zinc-400 font-mono">{d.id}</div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          {found && (
            <p className={hintClass}>
              Pre-filled from the previous version{found.version ? ` (${found.version})` : ''}: this run publishes a new
              version of that record.
            </p>
          )}
          {publication?.kind === 'version' && !found && (
            <p className={hintClass}>
              No Zenodo record was found for the previous version — leave this blank to give the dataset its first
              Zenodo record.
            </p>
          )}
          {found && form.environment !== found.environment && (
            <p className="text-sm text-amber-600 dark:text-amber-400 mt-1">
              ⚠ The previous version is on Zenodo's {found.environment} environment, not {form.environment}.
            </p>
          )}
          </div>
        )}


      </Section>

      <Section title="What gets uploaded">
        {productType === 'ai_model' ? (
          <LockedChoice
            title="The whole model, in one zip."
            description="model.yaml, the weights and any additional information. No source code."
          />
        ) : productType === 'image_gallery' ? (
          <LockedChoice title="All the images, in one zip." description="Linking isn't available because they are local files with no other host." />
        ) : productType === 'yolo' ? (
          <LockedChoice
            title="Images and labels, in full."
            description="Linking to the images isn't available because they are local files with no other host."
          />
        ) : (
          <ChoiceCards
            name="zenodo-mode" label="What gets uploaded" layout="row"
            value={mirrorImages ? 'self-contained' : 'link'}
            onChoose={(mode) => setMirrorImages(mode === 'self-contained')}
            options={modeOptions}
          />
        )}

        {showArchiveSizeOptions && (
          <div className="mb-4">
            <label className="flex items-start gap-2 text-sm text-zinc-700 dark:text-zinc-300 cursor-pointer mb-2">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={fitArchiveSize}
                onChange={(e) => setFitArchiveSize(e.target.checked)}
              />
              <span><strong>Resize images to fit the archive size limit</strong> - if the downloaded
                images would push camtrapdp.zip over the limit below, downscale them all uniformly
                (never below the minimum edge) before bundling. Zenodo's own upload still fails
                (with a clear error, before anything is sent) if the result is still too big.</span>
            </label>
            {fitArchiveSize && (
              <div className="grid grid-cols-2 gap-4 pl-6">
                <div>
                  <label className={labelClass} htmlFor="zenodo-max-zip-file">Archive size limit (GiB)</label>
                  <input
                    id="zenodo-max-zip-file"
                    type="number" min="0.01" step="any"
                    className={inputClass}
                    placeholder="50 (Zenodo's own limit)"
                    value={maxZipFile}
                    onChange={(e) => setMaxZipFile(e.target.value)}
                  />
                  <p className={hintClass}>Leave blank to use Zenodo's own real per-file upload cap (50 GiB).</p>
                </div>
                <div>
                  <label className={labelClass} htmlFor="zenodo-min-image-edge">Minimum image edge (px)</label>
                  <input
                    id="zenodo-min-image-edge"
                    type="number" min="1" step="1"
                    className={inputClass}
                    value={minImageEdge}
                    onChange={(e) => setMinImageEdge(e.target.value)}
                  />
                  <p className={hintClass}>Never shrink an image's longest edge below this.</p>
                </div>
              </div>
            )}
          </div>
        )}


      </Section>

      <Section title="What you get back when it finishes" hint="The next repository starts from this.">
        <div className="mb-4">
          <ChoiceCards
            name="zenodo-output-mode" label="Flow mode" layout="row"
            value={outputMode}
            onChoose={setOutputMode}
            options={[
              {
                value: 'prepared', title: 'Prepared package',
                description: `Just ${preparedCoreFiles(productType).what} with the changes made while preparing and uploading, plus the Zenodo record data (needed to sync the DOI here later) — no README, LICENSE, CITATION.cff, checksums, ${preparedCoreFiles(productType).imagesSeparate ? 'images or zip' : 'or zip'}.`,
              },
              { value: 'passthrough', title: 'Unchanged copy', description: 'Exactly what you started with, unchanged.' },
            ]}
          />
        </div>

      </Section>

      <div className="flex justify-between items-start">
        {onBack && (
          <button type="button" className={btnOutline} onClick={onBack}>
            {backLabel ?? '← Back'}
          </button>
        )}
        <button type="button" className={`${btnOutline} ml-auto`} disabled={!canContinue} onClick={handleContinue}>
          {continueLabel}<span aria-hidden="true"> →</span>
        </button>
      </div>
    </div>
  )
}

type SyncStatus = 'idle' | 'running' | 'done' | 'error'

/** Rendered by the wizard's final "All done!" screen for any Zenodo
 * repository that actually published in this run (see WizardPage) —
 * reflects the just-obtained DOI into an already-published HFH export's
 * CITATION.cff. Self-contained: only needs the Zenodo output directory,
 * everything else (HFH export dir/username/token) is read from settings.toml
 * or typed in here. */
export function SyncDoiSection({ initialRecordId = '' }: { initialRecordId?: string }) {
  const [environment, setEnvironment] = useState('sandbox')
  const [recordId, setRecordId] = useState(initialRecordId)
  const [published, setPublished] = useState<{ id: string; title: string }[]>([])
  const [listError, setListError] = useState<string | null>(null)
  const [hfUser, setHfUser] = useState('')
  const [repoName, setRepoName] = useState('')
  const [token, setToken] = useState('')
  const [hasSavedToken, setHasSavedToken] = useState(false)
  const [sync, setSync] = useState<{ status: SyncStatus; repoUrl: string | null; error: string | null }>(
    { status: 'idle', repoUrl: null, error: null },
  )

  const hfhRepoId = hfUser && repoName ? `${hfUser}/${repoName}` : ''

  useEffect(() => {
    api.zenodoGetConfig().then((config) => setEnvironment(config.environment)).catch(() => {})
    api.hfhGetConfig()
      .then((config) => {
        setHfUser(config.username || '')
        setHasSavedToken(config.has_token)
      })
      .catch(() => {})
  }, [])

  const canSync = recordId.trim() !== '' && hfhRepoId !== '' && (token !== '' || hasSavedToken) && sync.status !== 'running'

  async function handleList() {
    setListError(null)
    try {
      setPublished(await api.zenodoDepositions(environment, ''))
    } catch (e) {
      setListError(e instanceof Error ? e.message : 'Could not list what you published there.')
    }
  }

  async function handleSync() {
    setSync({ status: 'running', repoUrl: null, error: null })
    try {
      const result = await api.zenodoSyncDoi({ environment, depositionId: recordId.trim(), hfhRepoId, hfhToken: token })
      setSync({ status: 'done', repoUrl: result.repo_url, error: null })
    } catch (e) {
      setSync({ status: 'error', repoUrl: null, error: e instanceof Error ? e.message : 'Could not sync the DOI.' })
    }
  }

  if (sync.status === 'done') {
    return (
      <div className={successPanel + ' mt-6'}>
        <CheckIcon />
        <span>
          DOI synced to{' '}
          <a href={sync.repoUrl ?? ''} target="_blank" rel="noreferrer" className="underline font-mono">
            {sync.repoUrl}
          </a>
        </span>
      </div>
    )
  }

  return (
    <div className="mt-8">
      <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
      <h5 className="text-base font-semibold mb-1 text-zinc-700 dark:text-zinc-300">Sync DOI to Hugging Face Hub</h5>
      <p className={hintClass + ' mb-4'}>
        Reflects the DOI of a Zenodo record, read from Zenodo itself, in the CITATION.cff of an already-published Hugging Face Hub dataset.
      </p>

      <div className="grid grid-cols-2 gap-4 mb-4">
        <div>
          <label className={labelClass} htmlFor="sync-zenodo-environment">Zenodo environment</label>
          <select
            id="sync-zenodo-environment"
            className={inputClass}
            value={environment}
            onChange={(e) => { setEnvironment(e.target.value); setPublished([]) }}
          >
            <option value="sandbox">Sandbox</option>
            <option value="production">Production</option>
          </select>
        </div>
        <div>
          <label className={labelClass} htmlFor="sync-zenodo-record">Zenodo record ID</label>
          <input
            id="sync-zenodo-record"
            className={inputClass}
            placeholder="1234567"
            value={recordId}
            onChange={(e) => setRecordId(e.target.value)}
          />
        </div>
      </div>
      <div className="mb-4">
        <button type="button" className={btnOutline} onClick={handleList}>List what I published there</button>
        {published.length > 0 && (
          <select
            aria-label="Published records"
            className={inputClass + ' mt-2'}
            value=""
            onChange={(e) => setRecordId(e.target.value)}
          >
            <option value="">Pick one…</option>
            {published.map((r) => <option key={r.id} value={r.id}>{r.title} ({r.id})</option>)}
          </select>
        )}
        {listError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{listError}</p>}
      </div>

      <div className="grid grid-cols-2 gap-4 mb-4">
        <div>
          <label className={labelClass} htmlFor="sync-hfh-user">User or organization</label>
          <input
            id="sync-hfh-user"
            className={inputClass}
            placeholder="user_or_org"
            value={hfUser}
            onChange={(e) => setHfUser(e.target.value)}
          />
        </div>
        <div>
          <label className={labelClass} htmlFor="sync-hfh-repo-name">Repository name</label>
          <input
            id="sync-hfh-repo-name"
            className={inputClass}
            placeholder="dataset"
            value={repoName}
            onChange={(e) => setRepoName(e.target.value)}
          />
        </div>
      </div>

      <div className="mb-4">
        <label className={labelClass} htmlFor="sync-hfh-token">HuggingFace Hub token</label>
        <input
          id="sync-hfh-token"
          type="password"
          className={inputClass}
          placeholder="••••••••"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          autoComplete="current-password"
        />
        {hasSavedToken && token === '' && (
          <p className={hintClass}>Already saved — leave blank to reuse it.</p>
        )}
        <p className={hintClass}>
          Get one at{' '}
          <a href="https://huggingface.co/settings/tokens" target="_blank" rel="noreferrer" className="underline">
            huggingface.co/settings/tokens
          </a>{' '}
          (write permission).
        </p>
      </div>

      <div className="flex justify-end">
        <button type="button" className={btnPrimary} disabled={!canSync} onClick={handleSync}>
          {sync.status === 'running' && <PrimarySpinner />}
          {sync.status === 'running' ? 'Syncing…' : 'Sync DOI'}
        </button>
      </div>
      {sync.status === 'error' && (
        <p className="text-sm text-red-600 dark:text-red-400 text-right mt-2">{sync.error}</p>
      )}
    </div>
  )
}
