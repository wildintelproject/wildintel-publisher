import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import B2SharePublishForm, { SyncPidSection } from '../components/B2SharePublishForm'
import type { B2SharePublishConfig } from '../components/B2SharePublishForm'
import CamtrapDPArchiveForm from '../components/CamtrapDPArchiveForm'
import CompleteMetadataForm from '../components/CompleteMetadataForm'
import SoftwareMetadataEditor from '../components/SoftwareMetadataEditor'
import GBIFPublishForm, { GBIFSyncDoiSection } from '../components/GBIFPublishForm'
import type { GBIFPublishConfig } from '../components/GBIFPublishForm'
import GitCloneForm from '../components/GitCloneForm'
import HFHPublishForm from '../components/HFHPublishForm'
import PublicationKindPicker, { PreviousPublicationFinder } from '../components/PublicationKindPicker'
import type { LookupRepo } from '../components/PublicationKindPicker'
import S3ImageUploadPicker, { EMPTY_S3_CONFIG } from '../components/S3ImageUploadPicker'
import type { S3Config } from '../components/S3ImageUploadPicker'
import type { HfhPublishConfig } from '../components/HFHPublishForm'
import LocalDirectoryForm from '../components/LocalDirectoryForm'
import YoloFolderSteps from '../components/YoloFolderSteps'
import CardSourceStep from '../components/CardSourceStep'
import CompletenessPanel from '../components/CompletenessPanel'
import GalleryCardEditor from '../components/GalleryCardEditor'
import { formOfGallery, galleryFormComplete, galleryOfForm, type GalleryForm } from '../galleryCard'
import ModelCardEditor from '../components/ModelCardEditor'
import { cardOfForm, formOfCard, modelFormComplete, type ModelForm } from '../modelCard'
import ChoiceCards from '../components/ChoiceCards'
import RepoPanel from '../components/RepoPanel'
import ReorderList from '../components/ReorderList'
import WizardStep from '../components/WizardStep'
import type { LocalSourceSelection } from '../components/LocalDirectoryForm'
import AgoutiConnectionForm from '../components/AgoutiConnectionForm'
import TrapperConnectionForm from '../components/TrapperConnectionForm'
import YoloMetadataEditor from '../components/YoloMetadataEditor'
import ZenodoPublishForm, { SyncDoiSection } from '../components/ZenodoPublishForm'
import type { ZenodoPublishConfig } from '../components/ZenodoPublishForm'
import { api } from '../api'
import type { S3UploadStatus } from '../api'
import { DEFAULT_LICENSE_ID, initialLicense } from '../licenses'
import { isNewerVersion, nextVersion } from '../versions'
import Notice from '../components/Notice'
import { titlesUnrelated } from '../titles'
import { PAGE_CLASS, PageTitle } from '../components/PageBar'
import ProductCards, { type ProductChoice } from '../components/ProductCards'
import StepBar from '../components/StepBar'
import StepChips from '../components/StepChips'
import { TRAIL_ICONS, usePageTrail } from '../components/Trail'
import RecordSourcePanel, { type Credentials } from '../components/RecordSourcePanel'
import { ComparisonNotice, ConflictNotices } from '../components/RecordNotices'
import { identifierToLookUp, lastVersion } from '../publications'
import { withOrganizationDefaults, YOLO_SECTIONS, yoloMetadataForSave, yoloMetadataValid, yoloRequirements } from '../yoloMetadata'
import { missingRequiredFields } from '../types'
import { CAMTRAPDP_CONTRIBUTOR_ROLES, PUBLISHABLE_PRODUCTS } from '../types'
import type {
  Organization, ProductAuthor, DatapackageContributor, DatapackageSummary, ProductType, PublishSessionSummary,
  Publication, SessionFetch, SessionPreprocessing, SessionSummary, AgoutiDownloadSelection, TrapperDownloadSelection, YoloDataYamlFields,
  YoloDataYamlMetadata, ChangeConflict, PublicationComparison, PublicationRecord,
} from '../types'

const STEP_LABELS = ['Product Type', 'Source', 'Metadata', 'Package', 'Publish']

// Data Package spec's own constraints on these two fields (the others —
// title/description/homepage — are free text, nothing to validate).
const DP_NAME_PATTERN = /^[a-z0-9._-]+$/
const DP_VERSION_PATTERN = /^\d+(\.\d+){0,2}$/

// Publisher and rights holder are both selected from the SAME list —
// settings.toml's own PRODUCT.organizations (see the backend's
// wildintel_publisher.config.ProductSettings), fetched once on mount
// (see organizationOptions state) — never hardcoded here, so adding/
// removing a selectable organization is a settings.toml edit, not a
// frontend code change. Absent a match from the source's own
// datapackage.json (see the effect that loads its contributors), the
// wizard defaults publisher to organizationOptions[0] and rightsHolder to
// organizationOptions[1] — order settings.toml with the project's own
// umbrella organization first and its partner institutions after to get
// that same split.

// "publisher" and "rightsHolder" are reserved for the two fixed rows above
// — every OTHER contributor (from the source itself, e.g. Trapper) can
// only ever be assigned one of these three roles.
const EDITABLE_CONTRIBUTOR_ROLES = CAMTRAPDP_CONTRIBUTOR_ROLES.filter(
  (role) => role !== 'publisher' && role !== 'rightsHolder',
)

// The contributors that are authors of the citation (see resolve_authors): a person can carry givenName and familyName, the names
// Data Package v2 gives its contributors; one of the two alone is not used.
function contributorIsAuthor(contributor: DatapackageContributor): boolean {
  const role = contributor.role ?? 'contributor'
  return role === 'contributor' || role === 'principalInvestigator'
}

function contributorNamesAreHalf(contributor: DatapackageContributor): boolean {
  return !!String(contributor.givenName ?? '').trim() !== !!String(contributor.familyName ?? '').trim()
}

function withContributorNames(contributor: DatapackageContributor, change: { givenName?: string; familyName?: string }): DatapackageContributor {
  const next: DatapackageContributor = { ...contributor, ...change }
  for (const key of ['givenName', 'familyName'] as const) {
    if (!String(next[key] ?? '').trim()) delete next[key]
  }
  return next
}

// EBV has no adapter (or wizard/backend wiring) of
// its own yet — flip to true once one exists (see developer-guide.md's
// "Adding a new product type").
const PRODUCT_OPTIONS: ProductChoice[] = [
  { value: 'yolo', title: 'AI Dataset', description: 'An image dataset in YOLO training format (images/train, val, test + data.yaml).', available: true, source: 'YOLO folder, zip or URL' },
  { value: 'ai_model', title: 'AI Model', description: 'A trained AI model: its weights and what it does.', available: true, source: 'Folder, zip or URL' },
  { value: 'software', title: 'Software Application', description: 'A software application: its code, with the CITATION.cff that describes it.', available: true, source: 'Git repository, folder or zip' },
  { value: 'camtrapdp', title: 'Camtrap DP', description: 'A camera-trap data package fetched from TRAPPER.', available: true, source: 'TRAPPER' },
  { value: 'image_gallery', title: 'Image Gallery', description: 'A curated gallery of camera-trap images.', available: true, source: 'Folder, zip or URL' },
  { value: 'ebv', title: 'EBV', description: 'Essential Biodiversity Variables derived from the project data.', available: false },
]

type SourceType = 'local' | 'trapper' | 'agouti' | 'git' | 'archive'

interface SourceOption {
  value: SourceType
  emoji: string
  title: string
  description: string
  available: boolean
}

// Trapper fetch is only relevant for productType === 'camtrapdp' — other
// product types (e.g. YOLO) only support a local directory the user already
// has on this machine, so this is a lookup keyed by productType rather than
// a single flat list.
const SOURCE_OPTIONS_BY_PRODUCT_TYPE: Record<ProductType, SourceOption[]> = {
  camtrapdp: [
    { value: 'local', emoji: '📁', title: 'Folder, zip or URL', description: 'Use a Camtrap DP package that is a folder or a zip on this machine, or the address of a zip.', available: true },
    { value: 'trapper', emoji: '🌐', title: 'Trapper Instance', description: 'Fetch a Camtrap DP package from a Trapper classification project.', available: true },
    { value: 'agouti', emoji: '🦌', title: 'Agouti Project', description: 'Fetch the Camtrap DP export of an Agouti project.', available: true },
  ],
  yolo: [
    { value: 'local', emoji: '📁', title: 'Local Directory', description: 'Use a YOLO dataset already available on this machine.', available: true },
  ],
  software: [],
  ai_model: [
    { value: 'local', emoji: '📁', title: 'Local Directory', description: 'Use a model already available on this machine.', available: true },
  ],
  ebv: [],
  image_gallery: [
    { value: 'local', emoji: '📁', title: 'Local Directory', description: 'Use images already available on this machine.', available: true },
  ],
}

type RepoId = 'hfh' | 'zenodo' | 'b2share' | 'gbif'

interface RepoOption {
  value: RepoId
  emoji: string
  title: string
  description: string
  implemented: boolean
}

const REPO_OPTIONS: RepoOption[] = [
  { value: 'hfh', emoji: '🤗', title: 'Hugging Face Hub', description: 'Publish as a repository on Hugging Face Hub.', implemented: true },
  { value: 'zenodo', emoji: '📚', title: 'Zenodo', description: 'Archive the package with a DOI on Zenodo.', implemented: true },
  { value: 'b2share', emoji: '🗄️', title: 'B2SHARE', description: 'Deposit the package into a EUDAT B2SHARE record.', implemented: true },
  { value: 'gbif', emoji: '🌐', title: 'GBIF', description: 'Register a Camtrap DP already hosted elsewhere with GBIF, so it gets crawled and indexed.', implemented: true },
]

// Which repositories accept which product type. GBIF only ever accepts
// Camtrap DP (biodiversity occurrence data) — YOLO training datasets/models
// aren't a fit (see docs/publishing-gbif.md). Camtrap DP itself now offers
// all four repositories (Zenodo/B2SHARE joined Hugging Face Hub + GBIF here
// — see GBIFPublishForm's own suggestedArchiveUrl wiring below for how its
// Archive URL behaves when Zenodo/B2SHARE publish without Hugging Face Hub
// in the same run). A software application has no biodiversity/media
// content to speak of, so HFH and GBIF aren't a fit for it either — it only
// ever goes to Zenodo/B2SHARE (see MANDATORY_REPOS_BY_PRODUCT_TYPE: Zenodo
// is required for it, since its DOI is always the one that ends up citing
// the software). The other product types aren't selectable yet, so they
// have no supported repositories of their own for now.
const REPOS_BY_PRODUCT_TYPE: Record<ProductType, RepoId[]> = {
  camtrapdp: ['hfh', 'zenodo', 'b2share', 'gbif'],
  yolo: ['hfh', 'zenodo', 'b2share'],
  software: ['zenodo', 'b2share'],
  ai_model: ['hfh', 'zenodo', 'b2share'],
  ebv: [],
  image_gallery: ['hfh', 'zenodo', 'b2share'],
}

// Repos that, once their product type is picked, are pre-selected and
// can't be deselected — Zenodo is always published for both AI Dataset
// and Software Application (its DOI is the one used to cite the dataset/
// software), and for Camtrap DP, GBIF is always registered (see the
// "Required" badge in the repo-selection grid, and toggleRepo's own guard
// below). Every other product type has none.
const MANDATORY_REPOS_BY_PRODUCT_TYPE: Partial<Record<ProductType, RepoId[]>> = {
  camtrapdp: ['gbif'],
  yolo: ['zenodo'],
  software: ['zenodo'],
  ai_model: ['zenodo'],
  image_gallery: ['zenodo'],
}

/** Whether a product's source is typed or picked and read on the spot (a folder, a zip or a URL), with no package to prepare. */
function isPickedAsSource(productType: string | null | undefined) {
  return productType === 'yolo' || productType === 'ai_model' || productType === 'image_gallery'
}

/** The repositories of the last version of a record, Hugging Face Hub before GBIF as publishing requires. */
function reposOfRecord(record: PublicationRecord | undefined): RepoId[] {
  if (!record) return []
  const repos = (lastVersion(record)?.targets ?? []).map((t) => t.repo as RepoId)
    .filter((r) => REPOS_BY_PRODUCT_TYPE[record.product_type].includes(r))
  return repos.includes('hfh') && repos.includes('gbif') ? ['hfh' as const, ...repos.filter((r) => r !== 'hfh')] : repos
}

/** The documentation sections of data.yaml that hold a mapping, which an empty value leaves as null. */
const YOLO_DOCUMENTATION_OBJECTS = ['acquisition', 'annotation', 'usage', 'contact']

/** Fields of data.yaml as the record keeps them, with the empty ones as the form holds them. */
function forYoloForm(values: Record<string, unknown>): Partial<YoloDataYamlMetadata> {
  return Object.fromEntries(Object.entries(values).map(([key, value]) => [
    key, value ?? (
      key === 'authors' || key === 'copyright_holders' || key === 'related_publications' || key === 'grants' ? []
        : key === 'publisher' || YOLO_DOCUMENTATION_OBJECTS.includes(key) ? null : ''
    ),
  ]))
}

const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'
const btnPrimary = 'px-6 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-blue-600 flex items-center gap-2'

/** The spinner of what is running, on a light background (SmallSpinner is the one of a button). */
function BlueSpinner() {
  return <span aria-hidden="true" className="inline-block w-5 h-5 shrink-0 border-2 border-blue-200 dark:border-blue-900 border-t-blue-600 dark:border-t-blue-300 rounded-full animate-spin" />
}

/** The card and the heading of a review, as wildintel-uploader draws "What is going to be saved". */
const REVIEW_CARD = 'rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5'
const REVIEW_HEAD = 'flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100'
const BTN_BIG = '!h-14 !px-6 text-lg flex items-center justify-center gap-2'

/** A line icon, 24x24, drawn with the colour of the text around it. */
function Glyph({ className = 'h-5 w-5', children }: { className?: string; children: ReactNode }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className={`${className} fill-none stroke-current`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{children}</svg>
}

/** A figure with its label, as wildintel-uploader shows the totals of an upload. */
function Tile({ value, label, tone }: { value: string; label: string; tone?: 'green' | 'amber' }) {
  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/40 px-4 py-3">
      <p className={`text-2xl font-bold ${tone === 'green' ? 'text-emerald-600 dark:text-emerald-400' : tone === 'amber' ? 'text-amber-600 dark:text-amber-400' : 'text-zinc-900 dark:text-zinc-100'}`}>{value}</p>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">{label}</p>
    </div>
  )
}

function SmallSpinner() {
  return <div className="w-4 h-4 border border-white/60 border-t-white rounded-full animate-spin" />
}

function DryRunBadge() {
  return (
    <span className="text-[10px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded bg-amber-200 dark:bg-amber-900 text-amber-800 dark:text-amber-200">
      Dry run
    </span>
  )
}

type DownloadStatus = 'idle' | 'running' | 'done' | 'error'

interface DownloadState {
  status: DownloadStatus
  path: string | null
  // Where locally-referenced media actually lives — only different from
  // `path` when sourceType === 'local' (path is then an app-owned working
  // copy of just the core files; sourcePath is the user's original
  // directory, never mutated — see LocalDirectoryForm/resolveLocalSource).
  // Equal to `path` for every other source type.
  sourcePath: string | null
  error: string | null
}

function sleep(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms))
}

const IMAGE_TIMEOUT = 60

const STAGE_LABELS: Record<string, string> = {
  downloading: 'Downloading images…',
  hashing: 'Hashing images…',
  uploading: 'Uploading…',
  rewriting: 'Rewriting media.csv…',
  preparing: 'Preparing…',
  finalizing: 'Saving output…',
  finalized: 'Waiting to publish…',
  releasing: 'Publishing…',
  done: 'Done',
}

type RepoProgressStatus = 'pending' | 'running' | 'done' | 'error'

interface RepoProgress {
  status: RepoProgressStatus
  stage: string
  error: string | null
  repoUrl: string | null
  doi: string | null
  pid: string | null
  doiSyncedToHfh: boolean | null
}

/** The record id a repository's URL ends with (".../records/1234"), to prefill the Sync forms. */
function recordIdFromUrl(url: string | null | undefined): string {
  return url?.replace(/\/+$/, '').split('/').pop() ?? ''
}

const IDLE_PROGRESS: RepoProgress = {
  status: 'pending', stage: '', error: null, repoUrl: null, doi: null, pid: null, doiSyncedToHfh: null,
}

interface RepoConfigs {
  hfh?: HfhPublishConfig
  zenodo?: ZenodoPublishConfig
  b2share?: B2SharePublishConfig
  gbif?: GBIFPublishConfig
}

// Pre-fills each selected repo's own configuration form from a session an
// earlier interrupted run left on disk (see PublishSessionSummary's own
// docstring) — every field EXCEPT token/password, which the session never
// carries: those stay blank, so the user must retype them (or, for HFH/
// Zenodo/B2SHARE, leave the field blank to reuse whatever token is already
// saved in settings.toml — same fallback a fresh configure already offers).
function repoConfigsFromSession(session: PublishSessionSummary): RepoConfigs {
  const configs: RepoConfigs = {}
  for (const r of session.repos) {
    if (r.repo === 'hfh') {
      configs.hfh = {
        repoId: r.repo_id ?? '', token: '', priv: r.private ?? true,
        mirrorImages: r.mirror_images ?? true, outputMode: r.output_mode ?? 'prepared',
        outputDir: r.output_dir ?? '',
      }
    } else if (r.repo === 'zenodo') {
      configs.zenodo = {
        token: '', environment: r.environment ?? 'sandbox', communities: r.communities ?? '',
        mirrorImages: r.mirror_images ?? true, outputMode: r.output_mode ?? 'prepared',
        outputDir: r.output_dir ?? '', fitArchiveSize: r.fit_archive_size ?? true,
        maxZipFile: r.max_zip_file ?? undefined, minImageEdge: r.min_image_edge ?? 640,
        existingDepositionId: r.existing_deposition_id ?? '',
      }
    } else if (r.repo === 'b2share') {
      configs.b2share = {
        token: '', environment: r.environment ?? 'sandbox', communityId: r.community_id ?? '',
        mirrorImages: r.mirror_images ?? true, outputMode: r.output_mode ?? 'prepared',
        outputDir: r.output_dir ?? '', fitArchiveSize: r.fit_archive_size ?? true,
        maxZipFile: r.max_zip_file ?? undefined, minImageEdge: r.min_image_edge ?? 640,
        existingRecordId: r.existing_record_id ?? '',
      }
    } else if (r.repo === 'gbif') {
      configs.gbif = {
        archiveUrl: r.archive_url ?? '', environment: r.environment ?? 'sandbox',
        publishingOrganizationKey: r.publishing_organization_key ?? '',
        installationKey: r.installation_key ?? '', registryLanguage: r.registry_language ?? 'eng',
        username: r.username ?? '', password: '', outputDir: r.output_dir ?? '',
        datasetKey: r.dataset_key ?? '',
      }
    }
  }
  return configs
}

// Builds datapackage.json's own publisher/rightsHolder contributor entry
// from a configured organization (see organizationOptions) — path/email
// are only included when actually set: Camtrap DP's own schema requires
// "path"/"email" to be strings whenever present at all, so sending `null`
// for an organization that simply doesn't have one (most of
// settings.toml's own PRODUCT.organizations, besides whichever the
// deployment gave an email to) fails frictionless validation with
// something like "None is not of type 'string' at property
// 'contributors/0/email'" — omitting the key entirely is what the schema
// actually wants for "not set".
function organizationContributor(org: Organization, role: 'publisher' | 'rightsHolder'): DatapackageContributor {
  const contributor: DatapackageContributor = { title: org.title, role }
  if (org.path) contributor.path = org.path
  if (role === 'publisher' && org.email) contributor.email = org.email
  return contributor
}

// A session's own "fetch"/"preprocessing" sections exist on every variant
// except a bare FetchSession-before-any-fetch-completed... in practice all
// three SessionSummary members carry `fetch` once past the "fetching"
// phase, and PublishSessionSummary carries it too (informational) if this
// same session started earlier than the publish phase — these two
// accessors just narrow the union once, in one place, instead of at every
// call site.
function sessionFetch(session: SessionSummary | undefined): SessionFetch | undefined {
  if (!session) return undefined
  return 'fetch' in session ? session.fetch : undefined
}

function sessionPreprocessing(session: SessionSummary | undefined): SessionPreprocessing | null | undefined {
  if (!session) return undefined
  return 'preprocessing' in session ? session.preprocessing : undefined
}

// Which wizard step a resumed session should land on — mirrors the step
// each phase is normally REACHED at during a fresh run (see
// handleContinueToPreprocessing/handleNext's own setStep calls below).
function initialStepForPhase(phase: SessionSummary['phase'] | undefined): number {
  switch (phase) {
    case 'publishing': return 4
    case 'preprocessed': return 3
    case 'fetched':
    case 'preprocessing': return 2
    case 'fetching': return 1
    default: return 0
  }
}

interface Props {
  /** Which sources of a Camtrap DP are offered: Settings can turn Trapper and Agouti off. Both when not given. */
  sources?: { trapper: boolean; agouti: boolean }
  /** Which products are offered: Settings can turn them off. All when not given. */
  products?: ProductType[]
  /** "Done" on the final screen — back to the start page. */
  onFinish?: () => void
  /** A session an earlier interruption left on disk — when given, the
   * wizard lands on whichever step that session's own phase was reached at
   * (see initialStepForPhase), pre-filled with whatever it had already
   * done:
   * - "fetching": lands on step 1 (source) with a "resume this fetch?"
   *   prompt instead of the normal pick-a-source flow (see resumingFetch).
   * - "fetched"/"preprocessing": lands on step 2 (metadata review) with
   *   download already marked done from the session's own fetch.input_dir.
   * - "preprocessed": lands on step 3 (download summary), re-running
   *   generateProductMetadata isn't needed — see the effect that repopulates
   *   `summary` via api.datapackageSummary instead.
   * - "publishing": lands on step 4 (publish), pre-selects the same repos
   *   in the same order, and pre-fills each one's own configuration form
   *   (see repoConfigsFromSession) — the user only has to retype
   *   credentials, then the whole per-repo "configure" flow works exactly
   *   as it would for a brand new publish.
   * Never changes after the initial render (App.tsx mounts a fresh
   * WizardPage per resume choice). */
  resumeSession?: SessionSummary
  /** The published product this run makes a new version of: it starts from the source of its last version and puts the
   * changes made then over what the source gives now. Never changes after the initial render. */
  fromRecord?: PublicationRecord
  /** Leaves the wizard from its first step, back to where it was opened from; there is no Back button there when it is not given. */
  onBack?: () => void
  /** False while another page (the settings) is shown over the wizard, which stays mounted. */
  active?: boolean
}

export default function WizardPage({ resumeSession, fromRecord, onFinish, onBack, sources = { trapper: true, agouti: true }, products = PUBLISHABLE_PRODUCTS, active = true }: Props) {
  // A YOLO dataset has no "Package" step: its metadata is all there is to review, so the step after
  // the metadata is where to publish (see skipsPackageStep).
  const [step, setStep] = useState(() => {
    if (fromRecord) return 1
    const initial = initialStepForPhase(resumeSession?.phase)
    return isPickedAsSource(resumeSession?.product_type) && initial === 3 ? 4 : initial
  })
  const [productType, setProductType] = useState<ProductType | null>(resumeSession?.product_type ?? fromRecord?.product_type ?? null)
  const [sourceType, setSourceType] = useState<SourceType | null>(
    (isPickedAsSource(resumeSession?.product_type ?? fromRecord?.product_type)
      ? 'local' : resumeSession?.source_type ?? fromRecord?.source?.kind ?? null) as SourceType | null)
  const [trapperSelection, setTrapperSelection] = useState<TrapperDownloadSelection | null>(null)
  const [agoutiSelection, setAgoutiSelection] = useState<AgoutiDownloadSelection | null>(null)
  const [localSelection, setLocalSelection] = useState<LocalSourceSelection | null>(null)
  // The metadata step of a Camtrap DP or a YOLO dataset has two parts: what is being published, then its metadata.
  // For a new version there is one more in between: finding the publication it follows.
  const [metadataPart, setMetadataPart] = useState<'kind' | 'find' | 'review'>('kind')
  const [metadataReached, setMetadataReached] = useState<'kind' | 'find' | 'review'>('kind')
  const [gitUrl, setGitUrl] = useState<string | null>(null)
  // The URL used to fetch a Camtrap DP directly (sourceType === 'archive')
  // — kept around (not just used to fetch) so it can be suggested straight
  // back as GBIF's own archive_url later, when GBIF publishes standalone:
  // it's already confirmed public and a valid Camtrap DP by the same fetch
  // (see WizardPage's suggestedArchiveUrl for the GBIF form).
  const [archiveSourceUrl, setArchiveSourceUrl] = useState<string | null>(null)
  // The address a Camtrap DP was fetched from, whether it was given as the one of a zip in the source box or fetched by the older way.
  const fetchedAddress = sourceType === 'archive' ? archiveSourceUrl : productType === 'camtrapdp' ? localSelection?.address ?? null : null
  // The session this run's source came from (see the backend's
  // services.session_store) — seeded from an earlier interruption's own
  // task_id when resuming ANY phase, set fresh the moment a Trapper/git/
  // archive fetch starts (see handleNext below), or carried over from
  // LocalDirectoryForm's own resolve call (see localSelection.sessionTaskId
  // above — minted the moment the user picks a local directory, same as
  // every other source). Threaded into generateProductMetadata/
  // publishAllStart so the fetched source, preprocessing, and publish
  // build dirs all end up under the same session_dir.
  const [sessionTaskId, setSessionTaskId] = useState<string | null>(resumeSession?.task_id ?? null)
  // True while step 1 should offer to resume an interrupted fetch instead
  // of the normal pick-a-source flow — only ever true right after mounting
  // with a resumeSession whose phase is still "fetching" (see
  // handleResumeFetch/its own JSX block below). Never true for a Local
  // Directory source: resolving one is synchronous, so "fetching" there
  // only ever means the resolve itself failed (there's no background task
  // to resume) — the normal flow handles that instead, by pre-filling
  // LocalDirectoryForm's own path from this same session (see its
  // initialPath/initialSessionTaskId props below). "Start a new source
  // instead" sets this back to false, falling through to the normal flow.
  const [resumingFetch, setResumingFetch] = useState(
    resumeSession?.phase === 'fetching' && resumeSession.source_type !== 'local' && !isPickedAsSource(resumeSession.product_type))
  // Trapper's own username/password are never persisted (see
  // services.session_store's own docstring) — the resume-fetch prompt asks
  // for just these two fields again, not the full TrapperConnectionForm.
  const [resumeFetchUsername, setResumeFetchUsername] = useState('')
  const [resumeFetchPassword, setResumeFetchPassword] = useState('')
  // Camtrap DP only — rounds deployments.csv's latitude/longitude, once, as
  // part of generateProductMetadata (a product-level preprocessing step —
  // see the useEffect below), so every repo that later prepares its own
  // export from this same download.path inherits the same already-
  // anonymized coordinates automatically, with no flag of its own.
  const [anonymizeCoordinates, setAnonymizeCoordinates] = useState(sessionPreprocessing(resumeSession)?.anonymize_coordinates ?? fromRecord?.options.anonymize_coordinates ?? false)
  const [coordinateDecimals, setCoordinateDecimals] = useState(sessionPreprocessing(resumeSession)?.coordinate_decimals ?? fromRecord?.options.coordinate_decimals ?? 2)
  // Camtrap DP only — replaces every mediaID that isn't already a UUID,
  // once, as part of generateProductMetadata, same shape as
  // anonymizeCoordinates above.
  const [randomizeMediaIds, setRandomizeMediaIds] = useState(sessionPreprocessing(resumeSession)?.randomize_media_ids ?? fromRecord?.options.randomize_media_ids ?? false)
  // Namespace for those derived UUIDs — auto-suggested from the chosen
  // source (see the effect below) unless the user has edited it by hand.
  const [mediaIdDomain, setMediaIdDomain] = useState(sessionPreprocessing(resumeSession)?.media_id_domain ?? fromRecord?.options.media_id_domain ?? 'localhost')
  const [mediaIdDomainEdited, setMediaIdDomainEdited] = useState(Boolean(fromRecord?.options.media_id_domain))
  // Camtrap DP only — asked right before PublicationKindPicker (see step
  // === 2 below): whether to upload every public image to a S3-compatible
  // bucket before publishing metadata anywhere, so every repo published
  // afterwards treats this package as already publicly hosted (see
  // S3ImageUploadPicker's own docstring). null until answered; the
  // Continue button (step === 2's own) stays disabled until answered. The
  // actual download+upload runs from that same Continue button (see
  // handleContinueToPreprocessing), right after the datapackage.json edits
  // and generateProductMetadata have been applied — so by the time the user
  // picks where to publish, the images are already in the bucket.
  const [s3Wanted, setS3Wanted] = useState<boolean | null>(null)
  const [s3Config, setS3Config] = useState<S3Config>(EMPTY_S3_CONFIG)
  // The upload's own live status while it runs (null before it starts).
  const [s3Progress, setS3Progress] = useState<S3UploadStatus | null>(null)
  // Which package + bucket config the images were last uploaded for — going
  // Back and pressing Continue again with the same ones doesn't redo it
  // (media.csv's filePath already points at the bucket by then).
  const [s3UploadedKey, setS3UploadedKey] = useState<string | null>(null)
  // Camtrap DP only — datapackage.json's own name/title/description/
  // homepage/version, editable in the new step between download and
  // preprocessing (see step === 2 below). Pre-filled from
  // api.datapackageFields once the source resolves; edits are written back
  // with api.updateDatapackageFields BEFORE generateProductMetadata runs,
  // so metadata.json (and everything generated from it) picks them up too —
  // see services.common.update_datapackage_fields's own docstring.
  const [dpName, setDpName] = useState('')
  const [dpTitle, setDpTitle] = useState('')
  const [dpDescription, setDpDescription] = useState('')
  const [dpHomepage, setDpHomepage] = useState('')
  const [dpVersion, setDpVersion] = useState('')
  // Every OTHER contributor from datapackage.json (i.e. not the fixed
  // publisher/rightsHolder rows below) — the wizard only ever edits each
  // entry's own "role" (see the dropdown in step === 2 below); everything
  // else about each contributor round-trips untouched.
  const [dpContributors, setDpContributors] = useState<DatapackageContributor[]>([])
  // settings.toml's own PRODUCT.organizations (see the backend's
  // wildintel_publisher.config.ProductSettings) — fetched once on mount
  // (see the effect below), offered as the options for BOTH dpPublisher
  // and dpRightsHolder's own dropdowns (and YOLO's own publisher/rights
  // holder — see YoloMetadataEditor). Empty until that fetch resolves —
  // the Continue button stays disabled for both until it does (see
  // its own disabled= below), so neither dropdown is ever shown, or a
  // contributor list built, with nothing to choose from.
  const [organizationOptions, setOrganizationOptions] = useState<Organization[]>([])
  const [authorOptions, setAuthorOptions] = useState<ProductAuthor[]>([])
  // The single selected publisher/rightsHolder organization's own title —
  // always one of organizationOptions. Both start blank (organizationOptions
  // itself starts empty) and get their real default once BOTH that fetch
  // and datapackage.json's own fields have loaded — see the effect below.
  const [dpPublisher, setDpPublisher] = useState('')
  const [dpRightsHolder, setDpRightsHolder] = useState('')
  // Explains, when non-empty, which of the source's own contributors got
  // silently excluded above (a "publisher"/"rightsHolder" not one of
  // organizationOptions) — set once by the effect that loads
  // datapackage.json's contributors below.
  const [dpContributorWarnings, setDpContributorWarnings] = useState<string[]>([])
  // Both fields are optional — only validated once the user has actually
  // typed something in them (an empty value just means "leave as-is").
  const dpNameValid = dpName === '' || DP_NAME_PATTERN.test(dpName)
  const dpVersionValid = dpVersion === '' || DP_VERSION_PATTERN.test(dpVersion)
  // YOLO only — step 2's metadata editor (see YoloMetadataEditor): the
  // dataset facts/warnings read from the working copy's data.yaml
  // (api.yoloDataYamlFields), and the editable metadata keys, written back
  // with api.updateYoloDataYaml BEFORE generateProductMetadata runs — same
  // shape as Camtrap DP's own dp* fields above.
  // Whether this run publishes a brand new dataset or a new version of an
  // already-published one — asked at the top of the metadata step (see
  // PublicationKindPicker), before its editor. For a new version, what the
  // lookup found pre-fills every repository's form and the version number.
  const [publication, setPublication] = useState<Publication | null>(fromRecord ? { kind: 'version', previous: null } : null)
  const previousVersion = publication?.kind === 'version' ? publication.previous?.version ?? null : null
  // Read by the editors' own loaders (effects that shouldn't re-run just
  // because a lookup finished) to apply the version suggestion themselves.
  const publicationReady = publication !== null && (publication.kind === 'new' || publication.previous !== null)
  const previousTitle = publication?.kind === 'version' ? publication.previous?.title ?? null : null
  const previousVersionRef = useRef<string | null>(null)
  previousVersionRef.current = previousVersion
  // The version the editors should start from: the one already there if
  // it's newer than the last published one, else the next major version.
  function suggestVersion(current: string | null | undefined): string {
    const previous = previousVersionRef.current
    return previous && !isNewerVersion(current, previous) ? nextVersion(previous) : current ?? ''
  }
  const [yoloDataset, setYoloDataset] = useState<YoloDataYamlFields | null>(null)
  const [yoloMetadata, setYoloMetadata] = useState<YoloDataYamlMetadata>({ authors: [], copyright_holders: [] })
  // Which of the sections of the metadata editor is shown (see YOLO_SECTIONS); the Back and Continue of the step move between them.
  const [yoloSection, setYoloSection] = useState(0)
  const [yoloOrganizationWarnings, setYoloOrganizationWarnings] = useState<string[]>([])
  const [yoloDatasetError, setYoloDatasetError] = useState<string | null>(null)
  // AI model — the editor of model.yaml, written back before generateProductMetadata, which reads it from there.
  const [modelForm, setModelForm] = useState<ModelForm | null>(null)
  const [modelWeights, setModelWeights] = useState<{ name: string; size: number }[]>([])
  const [modelError, setModelError] = useState<string | null>(null)
  // The same for an image gallery and its gallery.yaml.
  const [galleryForm, setGalleryForm] = useState<GalleryForm | null>(null)
  // The catalog has changes that are not saved: going on would leave them out.
  const [galleryCatalogDirty, setGalleryCatalogDirty] = useState(false)
  const [galleryImages, setGalleryImages] = useState({ count: 0, size: 0, with_gps: 0 })
  const [galleryError, setGalleryError] = useState<string | null>(null)
  // True while handleContinueToPreprocessing (step === 2's "Continue"
  // button) is running.
  const [preprocessing, setPreprocessing] = useState(false)
  const [download, setDownload] = useState<DownloadState>(() => {
    if (resumeSession?.phase === 'publishing') {
      return { status: 'done', path: resumeSession.input_dir, sourcePath: resumeSession.media_dir ?? resumeSession.input_dir, error: null }
    }
    const fetch = sessionFetch(resumeSession)
    if (fetch?.input_dir) {
      return { status: 'done', path: fetch.input_dir, sourcePath: fetch.input_dir, error: null }
    }
    return { status: 'idle', path: null, sourcePath: null, error: null }
  })
  const [summary, setSummary] = useState<DatapackageSummary | null>(null)
  // Set whenever generateProductMetadata itself fails (e.g. a Software
  // Application git clone with no CITATION.cff at its root — see
  // ProductAdapter.validate) — without this, summary just stays null and
  // Next stays silently, permanently disabled, with no indication why.
  const [metadataError, setMetadataError] = useState<string | null>(null)
  const [folderError, setFolderError] = useState<string | null>(null)
  const [selectedRepos, setSelectedRepos] = useState<Set<RepoId>>(
    () => new Set(resumeSession?.phase === 'publishing' ? resumeSession.repos.map((r) => r.repo) : reposOfRecord(fromRecord)),
  )
  // The order in which the selected repos will be published — determines
  // each step's input: the first uses the original downloaded package, each
  // next one uses whatever the previous step wrote to its own output
  // directory (see outputDirs/getInputDirFor below).
  const [publishOrder, setPublishOrder] = useState<RepoId[]>(
    () => resumeSession?.phase === 'publishing' ? resumeSession.repos.map((r) => r.repo) : reposOfRecord(fromRecord),
  )
  const [outputDirs, setOutputDirs] = useState<Partial<Record<RepoId, string>>>({})
  // Simulates the whole publish flow with no real uploads/creations on any
  // repository — Zenodo/B2SHARE's DOI is faked so the cross-repo DOI
  // populate step still has something real to cross-reference (see
  // services.publish_orchestrator's dry-run branches). No token is required
  // in this mode.
  const [dryRun, setDryRun] = useState(resumeSession?.phase === 'publishing' ? resumeSession.dry_run : false)

  // Once the user starts publishing, the wizard first COLLECTS each
  // repository's configuration (token, mode, etc.), one at a time, without
  // publishing anything yet — only once every selected repository has been
  // configured does a confirmation screen appear, and only after that does
  // the actual publish sequence run, automatically and without further
  // pauses, one repository after another (see runPublishSequence). Only
  // true for a resumeSession already past repo selection (phase
  // "publishing") — a "fetched"/"preprocessed" one still needs the normal
  // step 4 (pick repos, configure each) like a fresh run, it just starts
  // from an already-fetched/preprocessed source instead of from scratch.
  const [publishStarted, setPublishStarted] = useState(resumeSession?.phase === 'publishing')
  // The settings check: which repositories the user has reviewed ("Looks good"), and which card is open.
  // The running publication: its task (for Stop) and when it began and ended (for "took 3 min").
  const [publishTaskId, setPublishTaskId] = useState<string | null>(null)
  const [stopping, setStopping] = useState(false)
  const [openFolderError, setOpenFolderError] = useState<string | null>(null)
  const [syncOpen, setSyncOpen] = useState(false)
  const [stoppedNotice, setStoppedNotice] = useState(false)
  const [publishTimes, setPublishTimes] = useState<{ start: number; end: number | null } | null>(null)
  const [reviewedRepos, setReviewedRepos] = useState<RepoId[]>([])
  const [openRepo, setOpenRepo] = useState<RepoId | null>(resumeSession?.phase === 'publishing' ? publishOrder[0] ?? null : null)
  // Step 4's two parts: which repositories, then in what order.
  const [repoPart, setRepoPart] = useState<'where' | 'order'>('where')
  // Reopened the settings once they were all reviewed, to change one.
  const [settingsEditing, setSettingsEditing] = useState(false)
  const [repoConfigs, setRepoConfigs] = useState<RepoConfigs>(
    () => resumeSession?.phase === 'publishing' ? repoConfigsFromSession(resumeSession) : {},
  )
  // The interrupted session's own task_id, when resuming a run already
  // past repo selection (phase "publishing") — every publish() call for
  // the rest of this page's lifetime goes through api.resumePublishStart
  // instead of api.publishAllStart while this is set (see publish()
  // below), so a retry after a SECOND failure still continues the very
  // same backend session instead of starting a brand new (non-resumable)
  // one. null for any earlier phase: session_store's own manifest has no
  // "repos"/"repo_status" yet at that point (see publish_orchestrator.
  // resume_publish_all_task), so there's nothing there to resume — that
  // run instead flows through publishAllStart's own sessionTaskId (see
  // WizardPage's own sessionTaskId state), which reuses the session
  // without pretending it was already publishing.
  const [resumeTaskId, setResumeTaskId] = useState<string | null>(
    resumeSession?.phase === 'publishing' ? resumeSession.task_id : null,
  )
  // The version every not-yet-finished repo was originally being published
  // as — session.json persists it per-repo (see RepoPublishConfig), but
  // it's the same value across all of them within one run.
  const [resumeVersion, setResumeVersion] = useState<string | undefined>(
    resumeSession?.phase === 'publishing' ? resumeSession.repos[0]?.version ?? undefined : undefined,
  )
  // Only relevant for Camtrap DP with hfh + zenodo + b2share ALL selected
  // (see needsPrimaryDoiChoice) — HFH never has a DOI of its own, so with
  // two possible DOI sources the user picks which one is primary (see the
  // "choose primary DOI" screen below). Stays null (never asked)
  // otherwise, and publishAllStart's own primary_doi_source ends up
  // undefined, leaving the choice to the backend.
  const [primaryDoiSource, setPrimaryDoiSource] = useState<'zenodo' | 'b2share' | null>(
    resumeSession?.phase === 'publishing' ? resumeSession.primary_doi_source : null,
  )
  const [executing, setExecuting] = useState(false)
  const [executionDone, setExecutionDone] = useState(false)
  const [executionError, setExecutionError] = useState<string | null>(null)
  const [progress, setProgress] = useState<Partial<Record<RepoId, RepoProgress>>>({})

  // A product type's own mandatory repos (e.g. GBIF for Camtrap DP) are
  // normally seeded into selectedRepos/publishOrder by step 0's own
  // product-type button (see its onClick below) — but a resumed session
  // (any phase before "publishing", which already carries its own repos)
  // skips step 0 entirely, landing straight on step 4's repo-picker with
  // productType already set and nothing seeded. Without this, a mandatory
  // repo showed up marked "Required" and permanently disabled, yet never
  // actually selected — toggleRepo itself refuses to change a mandatory
  // repo's own selection, so there was no way to turn it on by hand either.
  // Purely additive (never resets an existing selection, unlike step 0's
  // own handler) so it's a safe no-op once step 0 (or an earlier run of
  // this same effect) has already seeded it. Skipped entirely for a
  // "publishing"-phase resume: selectedRepos/publishOrder there are
  // already the session's own authoritative, persisted repo list (see
  // their own initializers) — injecting a mandatory repo that wasn't
  // actually part of that original run would desync it from what
  // resume_publish_all_task validates against on the backend.
  useEffect(() => {
    if (!productType || resumeSession?.phase === 'publishing') return
    const mandatory = MANDATORY_REPOS_BY_PRODUCT_TYPE[productType] ?? []
    if (mandatory.length === 0) return
    setSelectedRepos((prev) => {
      const missing = mandatory.filter((r) => !prev.has(r))
      return missing.length === 0 ? prev : new Set([...prev, ...missing])
    })
    setPublishOrder((prev) => {
      const missing = mandatory.filter((r) => !prev.includes(r))
      if (missing.length === 0) return prev
      const next = [...prev, ...missing]
      return next.includes('hfh') && next.includes('gbif')
        ? ['hfh' as const, ...next.filter((r) => r !== 'hfh')]
        : next
    })
  }, [productType])

  // A run from a record: reading its source again, and what to tell about it.
  // "Publish again" leaves the record, and so does choosing another type of product.
  const [recordLeft, setRecordLeft] = useState(false)
  const record = fromRecord && !recordLeft && productType === fromRecord.product_type ? fromRecord : undefined
  const [refetching, setRefetching] = useState(Boolean(fromRecord?.source))
  const [refetchError, setRefetchError] = useState<string | null>(null)
  const [lookupError, setLookupError] = useState<string | null>(null)
  const [conflicts, setConflicts] = useState<ChangeConflict[]>([])
  const [changesError, setChangesError] = useState<string | null>(null)
  const [comparison, setComparison] = useState<PublicationComparison | null>(null)
  const [recordError, setRecordError] = useState<string | null>(null)
  // Choosing "New dataset" leaves the record: what is published is then another thing.
  const recordId = publication?.kind === 'version' ? record?.id : undefined

  useEffect(() => {
    const known = fromRecord && identifierToLookUp(fromRecord)
    if (!known) return
    api.previousVersion(known.repo, known.identifier)
      // Not over what the user has found or chosen meanwhile.
      .then((previous) => setPublication((p) => (p?.kind === 'version' && !p.previous ? { kind: 'version', previous } : p)))
      .catch((e) => setLookupError(e instanceof Error ? e.message : 'The last version could not be looked up.'))
  }, [fromRecord])

  useEffect(() => {
    setComparison(null)
    if (!recordId || !summary || !download.path) return
    api.comparePublication(recordId, download.path).then(setComparison).catch(() => { /* the numbers are only a help */ })
  }, [recordId, summary, download.path])

  /** The changes of the record over some fields of the source, noting where they part. */
  async function changesOfRecord(section: 'datapackage' | 'data_yaml', fields: object): Promise<Record<string, unknown>> {
    if (!record) return {}
    setChangesError(null)
    try {
      const applied = await api.applyPublicationChanges(record.id, section, fields)
      setConflicts(applied.conflicts)
      return applied.values
    } catch (e) {
      setChangesError(`${e instanceof Error ? e.message : 'Your earlier changes could not be applied.'} What you see below does not include them.`)
      return {}
    }
  }

  /** Puts values of the datapackage, by the names the record keeps them, in the form. */
  function setDatapackageValues(values: Record<string, unknown>) {
    const text = (value: unknown) => (typeof value === 'string' ? value : '')
    if ('name' in values) setDpName(text(values.name))
    if ('title' in values) setDpTitle(text(values.title))
    if ('description' in values) setDpDescription(text(values.description))
    if ('homepage' in values) setDpHomepage(text(values.homepage))
    if (organizationOptions.some((o) => o.title === values.publisher)) setDpPublisher(text(values.publisher))
    if (organizationOptions.some((o) => o.title === values.rights_holder)) setDpRightsHolder(text(values.rights_holder))
    const roles = values.roles as Record<string, DatapackageContributor['role']> | null | undefined
    if (roles) {
      setDpContributors((all) => all.map((c) => {
        const role = roles[String(c.title || c.email)]
        return role ? { ...c, role } : c
      }))
    }
  }

  function takeSourceValue(conflict: ChangeConflict) {
    if (productType === 'camtrapdp') setDatapackageValues({ [conflict.field]: conflict.theirs })
    else setYoloMetadata((m) => ({ ...m, ...forYoloForm({ [conflict.field]: conflict.theirs }) }))
    setConflicts((all) => all.filter((c) => c.field !== conflict.field))
  }

  /** Reads the source of the record again. */
  async function refetch({ username, password }: Credentials) {
    const source = record?.source
    if (!source) return
    setRefetchError(null)
    const param = (key: string) => String(source.params[key] ?? '')
    const nothing = { localSelection: null, gitUrl: null, archiveSourceUrl: null, agoutiSelection: null, trapperSelection: null }
    if (source.kind === 'local') {
      try {
        const resolve = productType === 'yolo' ? api.yoloResolveLocalSource : productType === 'ai_model' ? api.modelResolveSource
          : productType === 'image_gallery' ? api.galleryResolveSource : api.resolveLocalSource
        const found = await resolve(param('path'))
        if (found.status !== 'valid' || !found.workingDir) {
          setRefetchError(found.error ?? 'That folder does not hold this product.')
          return
        }
        const selection = { path: found.workingDir, sourcePath: found.sourceDir, sessionTaskId: found.taskId }
        setLocalSelection(selection)
        await fetchFrom({ ...nothing, localSelection: selection })
      } catch (e) {
        setRefetchError(e instanceof Error ? e.message : 'The folder could not be read.')
      }
      return
    }
    if (source.kind === 'git') {
      setGitUrl(param('url'))
      await fetchFrom({ ...nothing, gitUrl: param('url') })
    } else if (source.kind === 'archive') {
      setArchiveSourceUrl(param('url'))
      await fetchFrom({ ...nothing, archiveSourceUrl: param('url') })
    } else if (source.kind === 'agouti') {
      await fetchFrom({ ...nothing, agoutiSelection: { url: param('url'), apiKey: '', projectId: param('project_id') } }, true)
    } else {
      const trapper = {
        url: param('url'), username, password, projectId: Number(source.params.project_id),
        deploymentId: param('deployment_id'), includeEvents: source.params.include_events !== false,
      }
      setTrapperSelection(trapper)
      await fetchFrom({ ...nothing, trapperSelection: trapper }, true)
    }
  }

  const canProceed = (sourceType === 'trapper' && trapperSelection !== null) || (sourceType === 'agouti' && agoutiSelection !== null) || (sourceType === 'local' && localSelection !== null) || (sourceType === 'git' && gitUrl !== null) || (sourceType === 'archive' && archiveSourceUrl !== null)
  const isDownloading = download.status === 'running'
  const supportedRepos = productType ? REPOS_BY_PRODUCT_TYPE[productType] : []
  const sourceOptions = (productType ? SOURCE_OPTIONS_BY_PRODUCT_TYPE[productType] : [])
    .filter((option) => (option.value !== 'trapper' || sources.trapper) && (option.value !== 'agouti' || sources.agouti))
  const metadataComplete = summary !== null && missingRequiredFields(summary).length === 0
  // For a new version: whatever version the product ended up with (the
  // editor's, or — for Software — its own CITATION.cff's) must be newer
  // than the last published one, or every repository would refuse it.
  const versionIsNewer = isNewerVersion(summary?.version, previousVersion)
  // A software application is published only at the tag of its version.
  const softwareTag = summary?.checked_out_tag ?? summary?.release_tag ?? null
  // A snapshot with no git history (a folder or a zip) has no tag: it is the version of its CITATION.cff.
  const softwareSnapshot = productType === 'software' && summary?.source_snapshot === true
  const softwareWithoutTag = productType === 'software' && !!summary && !softwareTag && !softwareSnapshot
  const allConfigured = publishStarted && publishOrder.every((repo) => reviewedRepos.includes(repo))
  // Where the Publish step is: choosing the repositories, their order, checking their settings, running or done.
  const publishStage: 'where' | 'order' | 'settings' | 'running' | 'done' =
    executionDone ? 'done' : executing ? 'running' : publishStarted ? 'settings' : repoPart
  // The settings are done once every repository has been reviewed, unless one is being changed.
  const settingsDone = publishStage === 'settings' && allConfigured && !settingsEditing
  // Camtrap DP only — for every other product type, HFH's primary DOI is
  // always Zenodo's if selected, else B2SHARE's (decided by the backend,
  // see publish_orchestrator._default_primary_doi_source).
  const needsPrimaryDoiChoice = productType === 'camtrapdp'
    && publishOrder.includes('hfh') && publishOrder.includes('zenodo') && publishOrder.includes('b2share')
  const readyToConfirm = allConfigured && (!needsPrimaryDoiChoice || primaryDoiSource !== null)
  // When HFH+GBIF are the only two repos selected, toggleRepo already forces
  // HFH first — so there's genuinely nothing to reorder for that specific
  // pair. Once Zenodo/B2SHARE join the selection too, the general reorder
  // UI below takes over instead (toggleRepo still keeps HFH ahead of GBIF
  // within it).
  const hfhGbifOrderLocked = publishOrder.length === 2 && publishOrder.includes('hfh') && publishOrder.includes('gbif')
  // One line for a repository's card: where it publishes and what comes back — from what the user confirmed.
  function repoSummary(repo: RepoId): string | null {
    const config = repoConfigs[repo]
    if (!config || !reviewedRepos.includes(repo)) return null
    const back = 'outputMode' in config
      ? (config.outputMode === 'prepared' ? 'you get back the prepared package' : 'you get back an unchanged copy')
      : null
    const where = repo === 'hfh' ? (config as HfhPublishConfig).repoId
      : repo === 'gbif' ? `GBIF ${(config as GBIFPublishConfig).environment}`
      : (config as ZenodoPublishConfig | B2SharePublishConfig).environment === 'production' ? 'Production' : 'Sandbox'
    return back ? `${where} · ${back}` : where
  }

  // The steps of one repository's publication, from the stage the backend reports (see publish_orchestrator).
  function publishSteps(repo: RepoId, title: string, repoProgress: RepoProgress) {
    const labels = repo === 'hfh' ? ['Prepare the files', `Upload to ${title}`, 'Publish the repository']
      : repo === 'gbif' ? ['Prepare the files', 'Send it to GBIF', 'Get the result']
      : ['Prepare the files', `Upload to ${title}`, 'Get the DOI']
    const reached = { preparing: 0, downloading: 0, hashing: 0, rewriting: 0, uploading: 1, uploaded: 1, finalizing: 2, finalized: 2, releasing: 2, done: 3 }[repoProgress.stage as string] ?? 0
    return labels.map((label, i) => {
      const state = i < reached ? 'done' : i === reached ? 'active' : 'pending'
      const detail = state === 'done' ? 'Done'
        : state === 'active' ? (STAGE_LABELS[repoProgress.stage] ?? 'Working…')
        : 'Starts when the step before ends.'
      return { label, state, detail } as const
    })
  }

  function toggleRepo(repo: RepoId) {
    if (productType && MANDATORY_REPOS_BY_PRODUCT_TYPE[productType]?.includes(repo)) return
    setSelectedRepos((prev) => {
      const next = new Set(prev)
      if (next.has(repo)) next.delete(repo)
      else next.add(repo)
      return next
    })
    setPublishOrder((prev) => {
      const next = prev.includes(repo) ? prev.filter((r) => r !== repo) : [...prev, repo]
      // GBIF's archive URL is deterministically derived from HFH's own
      // repo_id once HFH has published in this same run — there's no valid
      // order other than HFH first, so it's enforced here rather than left
      // to manual reordering (see the "Publish order" section below, which
      // hides its reorder controls for exactly this pair).
      if (next.includes('hfh') && next.includes('gbif')) {
        return ['hfh' as const, ...next.filter((r) => r !== 'hfh')]
      }
      return next
    })
  }

  function moveOrderTo(from: number, to: number) {
    setPublishOrder((prev) => {
      if (from === to || from < 0 || to < 0 || from >= prev.length || to >= prev.length) return prev
      const next = [...prev]
      next.splice(to, 0, next.splice(from, 1)[0])
      return next
    })
  }

  function startConfiguring() {
    setSettingsEditing(false)
    setReviewedRepos([])
    setOpenRepo(publishOrder[0] ?? null)
    setRepoConfigs({})
    setPublishStarted(true)
  }

  function handleConfigured(repo: RepoId, config: HfhPublishConfig | ZenodoPublishConfig | B2SharePublishConfig | GBIFPublishConfig) {
    setRepoConfigs((c) => ({ ...c, [repo]: config }))
    const reviewed = reviewedRepos.includes(repo) ? reviewedRepos : [...reviewedRepos, repo]
    setReviewedRepos(reviewed)
    // On to the next card that still needs a look.
    setOpenRepo(publishOrder.find((r) => !reviewed.includes(r)) ?? null)
    if (publishOrder.every((r) => reviewed.includes(r))) setSettingsEditing(false)
  }

  // Back on a repository's settings: the card before it, or the publish order when it is the first.
  function panelBack(i: number) {
    if (i === 0) setPublishStarted(false)
    else setOpenRepo(publishOrder[i - 1])
  }

  // Resets every piece of wizard state back to its initial value, so
  // "Publish again" starts from a completely clean step 0 — same as a fresh
  // page load, rather than reusing anything from the just-finished publish.
  function handlePublishAgain() {
    setPublication(null)
    setRecordLeft(true)
    setRefetching(false)
    setRefetchError(null)
    setLookupError(null)
    setConflicts([])
    setChangesError(null)
    setComparison(null)
    setRecordError(null)
    setResumeTaskId(null)
    setResumeVersion(undefined)
    setStep(0)
    setProductType(null)
    setSourceType(null)
    setTrapperSelection(null)
    setAgoutiSelection(null)
    setLocalSelection(null)
    setGitUrl(null)
    setArchiveSourceUrl(null)
    setAnonymizeCoordinates(false)
    setCoordinateDecimals(2)
    setRandomizeMediaIds(false)
    setMediaIdDomain('localhost')
    setMediaIdDomainEdited(false)
    setDpName('')
    setDpTitle('')
    setDpDescription('')
    setDpHomepage('')
    setDpVersion('')
    setDpContributors([])
    setDpPublisher(organizationOptions[0]?.title ?? '')
    setDpRightsHolder(organizationOptions[1]?.title ?? organizationOptions[0]?.title ?? '')
    setDpContributorWarnings([])
    setPreprocessing(false)
    setDownload({ status: 'idle', path: null, sourcePath: null, error: null })
    setSummary(null)
    setMetadataError(null)
    setFolderError(null)
    setSelectedRepos(new Set())
    setPublishOrder([])
    setOutputDirs({})
    setDryRun(false)
    setPublishStarted(false)
    setSettingsEditing(false)
    setReviewedRepos([])
    setOpenRepo(null)
    setRepoPart('where')
    setRepoConfigs({})
    setPrimaryDoiSource(null)
    setExecuting(false)
    setExecutionDone(false)
    setExecutionError(null)
    setProgress({})
    setS3Wanted(null)
    setS3Progress(null)
    setS3UploadedKey(null)
  }

  // Builds one repo's config payload for publishAllStart, from whatever
  // that repo's own PublishForm collected during configuration (see
  // handleConfigured) — hfhRepoId is deliberately never included here: in
  // link mode it's resolved server-side, live, right before that repo's
  // own turn to prepare/upload (see the backend's
  // services.publish_orchestrator._detect_hfh_repo_id).
  function buildRepoPayload(repo: RepoId) {
    if (repo === 'hfh') {
      const cfg = repoConfigs.hfh!
      return {
        repo: 'hfh' as const, outputDir: cfg.outputDir, token: cfg.token,
        mirrorImages: cfg.mirrorImages, outputMode: cfg.outputMode, repoId: cfg.repoId, private: cfg.priv,
      }
    }
    if (repo === 'zenodo') {
      const cfg = repoConfigs.zenodo!
      return {
        repo: 'zenodo' as const, outputDir: cfg.outputDir, token: cfg.token,
        mirrorImages: cfg.mirrorImages, outputMode: cfg.outputMode, environment: cfg.environment, communities: cfg.communities,
        fitArchiveSize: cfg.fitArchiveSize, maxZipFile: cfg.maxZipFile, minImageEdge: cfg.minImageEdge,
        existingDepositionId: cfg.existingDepositionId || undefined,
      }
    }
    if (repo === 'b2share') {
      const cfg = repoConfigs.b2share!
      return {
        repo: 'b2share' as const, outputDir: cfg.outputDir, token: cfg.token,
        mirrorImages: cfg.mirrorImages, outputMode: cfg.outputMode, environment: cfg.environment, communityId: cfg.communityId,
        fitArchiveSize: cfg.fitArchiveSize, maxZipFile: cfg.maxZipFile, minImageEdge: cfg.minImageEdge,
        existingRecordId: cfg.existingRecordId || undefined,
      }
    }
    const cfg = repoConfigs.gbif!
    return {
      repo: 'gbif' as const, outputDir: cfg.outputDir, mirrorImages: true, outputMode: 'prepared' as const,
      archiveUrl: cfg.archiveUrl, environment: cfg.environment,
      publishingOrganizationKey: cfg.publishingOrganizationKey, installationKey: cfg.installationKey,
      registryLanguage: cfg.registryLanguage, username: cfg.username, password: cfg.password,
      datasetKey: cfg.datasetKey,
    }
  }

  // Publishes `repos` (a subset of, or the full, publishOrder) in one
  // backend call: upload phase for all of them, then a cross-repo DOI
  // populate pass, then release/lock for all of them (see
  // services.publish_orchestrator) — polls a single task_id for a per-repo
  // progress dict. Only touches `progress`/`outputDirs` entries for the
  // repos actually being (re)run here, so a retry of just the failed ones
  // (see retryFailedRepos) doesn't clobber what earlier repos already
  // reported — e.g. Hugging Face Hub's "✓ Done" and its repo_url stay
  // exactly as they were while GBIF alone retries.
  async function publish(repos: RepoId[], inputDir: string, mediaDir?: string, resumeId: string | null = resumeTaskId) {
    setExecuting(true)
    setExecutionError(null)
    setStopping(false)
    setStoppedNotice(false)
    setPublishTimes({ start: Date.now(), end: null })
    // Resuming an interrupted session (see resumeTaskId) always replays the
    // FULL publishOrder — the backend's resume_publish_all_task validates
    // the resumed repo list against the original session as a whole and
    // skips whatever it already finished on its own; unlike a fresh
    // api.publishAllStart call, it doesn't accept a partial subset (so a
    // retry after a SECOND failure, mid-resume, still goes through here
    // too — see retryFailedRepos).
    const reposThisCall = resumeId ? publishOrder : repos
    setProgress((p) => ({ ...p, ...Object.fromEntries(reposThisCall.map((repo) => [repo, IDLE_PROGRESS])) }))
    try {
      const { task_id } = resumeId
        ? await api.resumePublishStart(resumeId, reposThisCall.map(buildRepoPayload), resumeVersion ?? summary?.version, IMAGE_TIMEOUT)
        : await api.publishAllStart({
            inputDir,
            mediaDir,
            version: summary?.version,
            timeout: IMAGE_TIMEOUT,
            repos: reposThisCall.map(buildRepoPayload),
            primaryDoiSource: primaryDoiSource ?? undefined,
            dryRun,
            sessionTaskId: sessionTaskId ?? undefined,
          })

      setPublishTaskId(task_id)
      while (true) {
        await sleep(2000)
        const status = await api.publishAllStatus(task_id)
        setRecordError(status.record_error ?? null)

        // progressRef captures what THIS poll makes the full picture look
        // like (untouched repos keep their prior — already-rendered —
        // state, since `progress` here closes over the value from whenever
        // `publish` was called) — used below to decide whether every
        // repository in publishOrder is now actually done, not just the
        // subset this particular call covered.
        const progressAfterThisPoll = { ...progress }
        for (const repo of reposThisCall) {
          const r = status.repos?.[repo]
          if (!r) continue
          progressAfterThisPoll[repo] = {
            status: r.status, stage: r.stage ?? '', error: r.error ?? null,
            repoUrl: r.repo_url ?? null, doi: r.doi ?? null, pid: r.pid ?? null,
            doiSyncedToHfh: r.doi_synced_to_hfh ?? null,
          }
        }
        setProgress((p) => ({ ...p, ...progressAfterThisPoll }))
        setOutputDirs((o) => {
          const next = { ...o }
          for (const repo of reposThisCall) {
            const outputDir = status.repos?.[repo]?.output_dir
            if (outputDir) next[repo] = outputDir
          }
          return next
        })

        if (status.status === 'done') {
          const allDone = publishOrder.every((repo) => progressAfterThisPoll[repo]?.status === 'done')
          setExecutionDone(allDone)
          if (!allDone) setExecuting(false)
          setPublishTimes((t) => (t ? { ...t, end: Date.now() } : t))
          return
        }
        if (status.status === 'cancelled') {
          // Stopped by the user: back to the settings check, with a note.
          setStoppedNotice(true)
          setExecuting(false)
          return
        }
        if (status.status === 'error') {
          setExecutionError(status.error ?? 'The publish failed.')
          return
        }
      }
    } catch (e) {
      setExecutionError(e instanceof Error ? e.message : 'Could not start publishing.')
    }
  }

  async function stopPublishing() {
    if (!publishTaskId) return
    setStopping(true)
    try {
      await api.publishCancel(publishTaskId)
    } catch {
      setStopping(false)
    }
  }

  function runPublishSequence() {
    return publish(publishOrder, download.path ?? '', download.sourcePath ?? undefined)
  }

  // Retrying a publication that ran is resuming its session: what is done is skipped, and what was already made at a
  // repository (a tag, a draft) is not made again. Only when no run got to start is there nothing to resume.
  function retryFailedRepos() {
    if (publishTaskId) return publish(publishOrder, download.path ?? '', download.sourcePath ?? undefined, publishTaskId)
    return runPublishSequence()
  }

  // Suggests a domain for randomize-media-ids as soon as the chosen source
  // resolves one — the actual Trapper server's host, or the public
  // archive URL's host — without overwriting anything the user already
  // typed by hand. Local/git sources have no server of their own, so they
  // keep the "localhost" default (still editable).
  useEffect(() => {
    if (mediaIdDomainEdited) return
    const urlToHost = (url: string) => {
      try { return new URL(url).hostname } catch { return null }
    }
    if (sourceType === 'trapper' && trapperSelection?.url) {
      const host = urlToHost(trapperSelection.url)
      if (host) setMediaIdDomain(host)
    } else if (fetchedAddress) {
      const host = urlToHost(fetchedAddress)
      if (host) setMediaIdDomain(host)
    }
  }, [sourceType, trapperSelection, fetchedAddress, mediaIdDomainEdited])

  // Camtrap DP and YOLO — settings.toml's own selectable publisher/
  // rightsHolder organizations (see organizationOptions above), fetched
  // once on mount regardless of productType (cheap, and productType can
  // still change later via step 0's own product-type buttons).
  // What the settings give an AI Dataset: its license when data.yaml has none, and a text added to the acknowledgements. A ref,
  // so that it arriving never runs the pre-fill again over what the user already edited.
  const yoloDefaults = useRef({ license: DEFAULT_LICENSE_ID })
  const [acknowledgementsSuffix, setAcknowledgementsSuffix] = useState('')
  useEffect(() => {
    api.getSettings().then((s) => {
      yoloDefaults.current = { license: s.PRODUCT.yolo?.default_license || DEFAULT_LICENSE_ID }
      setAcknowledgementsSuffix(s.PRODUCT.yolo?.acknowledgements_suffix ?? '')
    }).catch(() => { /* the usual defaults stay */ })
    api.organizations().then(setOrganizationOptions).catch(() => { /* dropdowns just stay empty */ })
    api.authors().then(setAuthorOptions).catch(() => { /* the quick-add just stays empty */ })
  }, [])

  // Pre-fills datapackage.json's own name/title/description/homepage/
  // version as soon as the source resolves, so the user can review/edit
  // them (step === 2 below) before preprocessing runs. Camtrap DP only —
  // other product types have no datapackage.json of their own. Also
  // depends on organizationOptions (empty until its own fetch above
  // resolves) so publisher/rightsHolder matching below always has
  // something to match against — the effect just re-runs, harmlessly, once
  // both are ready, whichever settled first. Otherwise only depends on
  // download.path, so it won't clobber the user's edits on a later
  // re-render (e.g. going Back and Next again without re-downloading).
  useEffect(() => {
    if (download.status !== 'done' || !download.path || productType !== 'camtrapdp' || organizationOptions.length === 0) return
    api.datapackageFields(download.path).then(async (fields) => {
      setDpName(fields.name ?? '')
      setDpTitle(fields.title ?? '')
      setDpDescription(fields.description ?? '')
      setDpHomepage(fields.homepage ?? '')
      setDpVersion(suggestVersion(fields.version))
      const allContributors = fields.contributors ?? []
      // Pre-select whichever configured organization is already the
      // publisher/rightsHolder, if any — otherwise fall back to
      // organizationOptions[0]/[1] (see their own docstring above). Any
      // OTHER publisher/rightsHolder (not one of organizationOptions) gets
      // excluded below: neither role is ever left in the generic,
      // per-contributor list. Warn about it whenever that actually changes
      // something, so it's never a silent surprise once "Continue"
      // overwrites it.
      const defaultPublisher = organizationOptions[0]
      const defaultRightsHolder = organizationOptions[1] ?? organizationOptions[0]
      const warnings: string[] = []
      const existingPublisher = allContributors.find((c) => c.role === 'publisher')
      const matchedPublisher = organizationOptions.find((o) => o.title === existingPublisher?.title)
      if (existingPublisher && !matchedPublisher) {
        warnings.push(
          `"${existingPublisher.title || 'Unnamed'}" was listed as publisher in the source, but isn't one of ` +
          `the selectable organizations — choose one below, or it will default to "${defaultPublisher.title}" ` +
          'when you continue.',
        )
      }
      const existingRightsHolder = allContributors.find((c) => c.role === 'rightsHolder')
      const matchedRightsHolder = organizationOptions.find((o) => o.title === existingRightsHolder?.title)
      if (existingRightsHolder && !matchedRightsHolder) {
        warnings.push(
          `"${existingRightsHolder.title || 'Unnamed'}" was listed as rights holder in the source, but isn't ` +
          `one of the selectable organizations — choose one below, or it will default to ` +
          `"${defaultRightsHolder.title}" when you continue.`,
        )
      }
      setDpContributorWarnings(warnings)
      setDpPublisher(matchedPublisher?.title ?? defaultPublisher.title)
      setDpRightsHolder(matchedRightsHolder?.title ?? defaultRightsHolder.title)
      setDpContributors(allContributors.filter((c) => c.role !== 'publisher' && c.role !== 'rightsHolder'))
      if (record) setDatapackageValues(await changesOfRecord('datapackage', fields))
    }).catch(() => { /* best-effort — the fields just stay blank/editable */ })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the record never changes, and the rest only writes state
  }, [download.status, download.path, productType, organizationOptions])

  // YOLO's counterpart of the datapackage.json pre-fill above — same
  // dependencies (including organizationOptions, for the publisher/rights
  // holder defaults), so going Back and Next again never clobbers the
  // user's edits.
  useEffect(() => {
    if (download.status !== 'done' || !download.path || productType !== 'yolo' || organizationOptions.length === 0) return
    setYoloDataset(null)
    setYoloDatasetError(null)
    setYoloSection(0)
    api.yoloDataYamlFields(download.path)
      .then(async (fields) => {
        const { metadata, warnings } = withOrganizationDefaults({
          title: fields.title ?? '', description: fields.description ?? '', version: fields.version ?? '',
          homepage: fields.homepage ?? '', keywords: fields.keywords ?? [], funding: fields.funding ?? '', acknowledgements: fields.acknowledgements ?? '', license: initialLicense(fields.license, yoloDefaults.current.license),
          authors: fields.authors.length > 0 ? fields.authors : [{ name: '', affiliation: '' }],
          publisher: fields.publisher ?? null, copyright_holders: fields.copyright_holders ?? [],
          // The documentation sections travel with the rest: saving without them would remove them from data.yaml.
          acquisition: fields.acquisition ?? null, annotation: fields.annotation ?? null,
          inclusion_criteria: fields.inclusion_criteria ?? '', preprocessing: fields.preprocessing ?? '',
          limitations: fields.limitations ?? '', intended_use: fields.intended_use ?? '', personal_data: fields.personal_data ?? '',
          known_biases: fields.known_biases ?? '', split_method: fields.split_method ?? '', usage: fields.usage ?? null,
          related_publications: fields.related_publications ?? [], contact: fields.contact ?? null,
          language: fields.language ?? '', grants: fields.grants ?? [],
        }, organizationOptions)
        setYoloDataset(fields)
        const mine = record ? await changesOfRecord('data_yaml', fields) : {}
        setYoloMetadata({ ...metadata, ...forYoloForm(mine), version: suggestVersion(metadata.version) })
        setYoloOrganizationWarnings(warnings)
      })
      .catch((e) => setYoloDatasetError(e instanceof Error ? e.message : 'Could not read data.yaml.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the record never changes, and the rest only writes state
  }, [download.status, download.path, productType, organizationOptions])

  // The same for a model.yaml.
  useEffect(() => {
    if (download.status !== 'done' || !download.path || productType !== 'ai_model') return
    setModelForm(null)
    setModelError(null)
    api.modelCard(download.path)
      .then(({ card, weights }) => {
        const form = formOfCard(card)
        setModelWeights(weights)
        setModelForm({ ...form, version: suggestVersion(form.version) })
      })
      .catch((e) => setModelError(e instanceof Error ? e.message : 'Could not read model.yaml.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- suggestVersion reads a ref
  }, [download.status, download.path, productType])

  // The same for a gallery.yaml.
  useEffect(() => {
    if (download.status !== 'done' || !download.path || productType !== 'image_gallery') return
    setGalleryForm(null)
    setGalleryError(null)
    api.galleryCard(download.path)
      .then(({ card, images }) => {
        const form = formOfGallery(card)
        setGalleryImages(images)
        setGalleryForm({ ...form, version: suggestVersion(form.version) })
      })
      .catch((e) => setGalleryError(e instanceof Error ? e.message : 'Could not read gallery.yaml.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- suggestVersion reads a ref
  }, [download.status, download.path, productType])

  // A just-found previous version bumps whatever the editors currently hold
  // (unless it's already newer) — see suggestVersion.
  useEffect(() => {
    if (!previousVersion) return
    setYoloMetadata((m) => ({ ...m, version: suggestVersion(m.version) }))
    setDpVersion((v) => suggestVersion(v))
    setModelForm((m) => (m ? { ...m, version: suggestVersion(m.version) } : m))
    setGalleryForm((g) => (g ? { ...g, version: suggestVersion(g.version) } : g))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- suggestVersion reads the ref, always current
  }, [previousVersion])

  // Resuming a "preprocessed" session (see initialStepForPhase) lands
  // straight on step 3, skipping handleContinueToPreprocessing entirely —
  // preprocessing already ran, so there's no need to re-run
  // generateProductMetadata against the source again, just read back
  // whatever it already wrote to metadata.json. Without this, `summary`
  // stays null forever and metadataComplete (step 3's own "Next" button
  // gate) stays permanently disabled with no way to tell why.
  useEffect(() => {
    if (resumeSession?.phase !== 'preprocessed' || !download.path) return
    api.datapackageSummary(download.path)
      .then(setSummary)
      .catch((e) => setMetadataError(e instanceof Error ? e.message : 'Could not read this package.'))
  }, [resumeSession, download.path])

  // Triggered by the new step's own "Continue" button (step === 2 below) —
  // no longer automatic, so the user gets to review/edit datapackage.json's
  // fields and the anonymize/randomize options before anything actually
  // runs. Idempotent: re-running this (e.g. after "Back") is safe — an
  // already-rounded coordinate or an already-UUID mediaID is a no-op, and
  // update_datapackage_fields/generate_metadata_json both just overwrite
  // with whatever's currently in the form.
  // Downloads every public image of the package and uploads it to the S3
  // bucket (rewriting media.csv's filePath to the public URLs), polling the
  // backend task until it ends — see the backend's services.s3_service.
  // Throws with the task's own error message when it fails.
  async function uploadImagesToS3(inputDir: string, mediaDir: string | null) {
    setS3Progress({ status: 'running', stage: '', error: null, downloaded_images: 0, uploaded: 0, total: 0, rewritten: null, dry_run: !!s3Config.dryRun, log: [] })
    const { task_id } = await api.s3UploadStart(inputDir, s3Config, mediaDir ?? undefined)
    while (true) {
      await sleep(1000)
      const status = await api.s3UploadStatus(task_id)
      setS3Progress(status)
      if (status.status === 'done') return
      if (status.status === 'error') throw new Error(`Uploading the images to the bucket failed: ${status.error ?? 'unknown error'}`)
    }
  }

  async function handleContinueToPreprocessing() {
    if (!download.path || !productType) return
    setPreprocessing(true)
    setSummary(null)
    setMetadataError(null)
    try {
      if (productType === 'camtrapdp' && organizationOptions.length > 0) {
        const publisherOption = organizationOptions.find((o) => o.title === dpPublisher) ?? organizationOptions[0]
        const rightsHolderOption = organizationOptions.find((o) => o.title === dpRightsHolder)
          ?? organizationOptions[1] ?? organizationOptions[0]
        await api.updateDatapackageFields(download.path, {
          name: dpName, title: dpTitle, description: dpDescription, homepage: dpHomepage, version: dpVersion,
          contributors: [
            organizationContributor(publisherOption, 'publisher'),
            organizationContributor(rightsHolderOption, 'rightsHolder'),
            ...dpContributors,
          ],
        }, sessionTaskId ?? undefined)
      }
      if (productType === 'yolo') {
        await api.updateYoloDataYaml(download.path, yoloMetadataForSave(yoloMetadata), sessionTaskId ?? undefined)
      }
      if (productType === 'image_gallery' && galleryForm) {
        await api.updateGalleryCard(download.path, galleryOfForm(galleryForm))
      }
      if (productType === 'ai_model' && modelForm) {
        await api.updateModelCard(download.path, cardOfForm(modelForm))
      }
      const newSummary = await api.generateProductMetadata(
        download.path, productType, anonymizeCoordinates, coordinateDecimals, randomizeMediaIds, mediaIdDomain,
        sessionTaskId ?? undefined, ...(recordId ? [recordId] as const : []),
      )
      // After the edits above are applied (anonymize/randomize included) and
      // before choosing where to publish: get the images into the bucket.
      if (productType === 'camtrapdp' && s3Wanted === true) {
        const uploadKey = JSON.stringify([download.path, s3Config])
        if (s3UploadedKey !== uploadKey) {
          await uploadImagesToS3(download.path, download.sourcePath)
          // A dry run uploaded nothing: stay here (its file/key log is
          // shown below) so it can be re-run for real.
          if (s3Config.dryRun) return
          setS3UploadedKey(uploadKey)
        }
      }
      setSummary(newSummary)
      setStep(skipsPackageStep ? 4 : 3)
    } catch (e) {
      setSummary(null)
      setMetadataError(e instanceof Error ? e.message : 'Could not read this package.')
    } finally {
      setPreprocessing(false)
    }
  }

  async function handleOpenFolder() {
    if (!download.path) return
    setFolderError(null)
    try {
      await api.openFolder(download.path)
    } catch (e) {
      setFolderError(e instanceof Error ? e.message : 'Could not open the folder.')
    }
  }

  function handleNext() {
    return fetchFrom({ localSelection, gitUrl, archiveSourceUrl, agoutiSelection, trapperSelection })
  }

  // `fresh`: a new version must not get what Trapper or Agouti had already packaged for the last one.
  async function fetchFrom(chosen: {
    localSelection: LocalSourceSelection | null
    gitUrl: string | null
    archiveSourceUrl: string | null
    agoutiSelection: AgoutiDownloadSelection | null
    trapperSelection: TrapperDownloadSelection | null
  }, fresh = false) {
    const { localSelection, gitUrl, archiveSourceUrl, agoutiSelection, trapperSelection } = chosen
    if (sourceType === 'local') {
      if (!localSelection) return
      setDownload({ status: 'done', path: localSelection.path, sourcePath: localSelection.sourcePath, error: null })
      setSessionTaskId(localSelection.sessionTaskId ?? null)
      setStep(2)
      return
    }
    if (sourceType === 'git') {
      if (!gitUrl) return
      setDownload({ status: 'running', path: null, sourcePath: null, error: null })
      try {
        const { task_id } = await api.softwareCloneStart(gitUrl)
        setSessionTaskId(task_id)
        // Poll until the background task finishes
        while (true) {
          await sleep(2000)
          const status = await api.softwareCloneStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The clone failed.' })
            break
          }
        }
      } catch (e) {
        setDownload({ status: 'error', path: null, sourcePath: null, error: e instanceof Error ? e.message : 'Could not start the clone.' })
      }
      return
    }
    if (sourceType === 'archive') {
      if (!archiveSourceUrl) return
      setDownload({ status: 'running', path: null, sourcePath: null, error: null })
      try {
        const { task_id } = await api.camtrapdpFetchArchiveStart(archiveSourceUrl)
        setSessionTaskId(task_id)
        // Poll until the background task finishes
        while (true) {
          await sleep(2000)
          const status = await api.camtrapdpFetchArchiveStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The fetch failed.' })
            break
          }
        }
      } catch (e) {
        setDownload({ status: 'error', path: null, sourcePath: null, error: e instanceof Error ? e.message : 'Could not start the fetch.' })
      }
      return
    }
    if (sourceType === 'agouti') {
      if (!agoutiSelection) return
      setDownload({ status: 'running', path: null, sourcePath: null, error: null })
      try {
        const { task_id } = await api.agoutiStartDownload(
          agoutiSelection.url, agoutiSelection.apiKey, agoutiSelection.projectId, ...(fresh ? [true] as const : []),
        )
        setSessionTaskId(task_id)
        while (true) {
          await sleep(2000)
          const status = await api.agoutiDownloadStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The download failed.' })
            break
          }
        }
      } catch (e) {
        setDownload({ status: 'error', path: null, sourcePath: null, error: e instanceof Error ? e.message : 'Could not start the download.' })
      }
      return
    }
    if (!trapperSelection) return
    setDownload({ status: 'running', path: null, sourcePath: null, error: null })
    try {
      const { task_id } = await api.trapperStartDownload(
        trapperSelection.url, trapperSelection.username, trapperSelection.password,
        trapperSelection.projectId, trapperSelection.deploymentId, trapperSelection.includeEvents, ...(fresh ? [true] as const : []),
      )
      setSessionTaskId(task_id)
      // Poll until the background task finishes
      while (true) {
        await sleep(2000)
        const status = await api.trapperDownloadStatus(task_id)
        if (status.status === 'done') {
          setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
          setStep(2)
          break
        }
        if (status.status === 'error') {
          setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The download failed.' })
          break
        }
      }
    } catch (e) {
      setDownload({ status: 'error', path: null, sourcePath: null, error: e instanceof Error ? e.message : 'Could not start the download.' })
    }
  }

  // Resumes the fetch resumeSession itself was interrupted during (see
  // resumingFetch) — same url/params as the original request, persisted
  // server-side (see services.session_store), so only Trapper's own
  // username/password (never saved) need to be re-typed. Mirrors
  // handleNext's own git/archive/trapper branches; the only difference is
  // which API call restarts the background task.
  async function handleResumeFetch() {
    if (!sessionTaskId) return
    setDownload({ status: 'running', path: null, sourcePath: null, error: null })
    try {
      if (sourceType === 'git') {
        const { task_id } = await api.softwareResumeClone(sessionTaskId)
        while (true) {
          await sleep(2000)
          const status = await api.softwareCloneStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setResumingFetch(false)
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The clone failed.' })
            break
          }
        }
        return
      }
      if (sourceType === 'archive') {
        const { task_id } = await api.camtrapdpResumeFetchArchive(sessionTaskId)
        while (true) {
          await sleep(2000)
          const status = await api.camtrapdpFetchArchiveStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setResumingFetch(false)
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The fetch failed.' })
            break
          }
        }
        return
      }
      const url = String(sessionFetch(resumeSession)?.params.url ?? '')
      if (sourceType === 'agouti') {
        const { task_id } = await api.agoutiResumeDownload(sessionTaskId, url)
        while (true) {
          await sleep(2000)
          const status = await api.agoutiDownloadStatus(task_id)
          if (status.status === 'done') {
            setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
            setResumingFetch(false)
            setStep(2)
            break
          }
          if (status.status === 'error') {
            setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The download failed.' })
            break
          }
        }
        return
      }
      const { task_id } = await api.trapperResumeDownload(sessionTaskId, url, resumeFetchUsername, resumeFetchPassword)
      while (true) {
        await sleep(2000)
        const status = await api.trapperDownloadStatus(task_id)
        if (status.status === 'done') {
          setDownload({ status: 'done', path: status.path, sourcePath: status.path, error: null })
          setResumingFetch(false)
          setStep(2)
          break
        }
        if (status.status === 'error') {
          setDownload({ status: 'error', path: null, sourcePath: null, error: status.error ?? 'The download failed.' })
          break
        }
      }
    } catch (e) {
      setDownload({ status: 'error', path: null, sourcePath: null, error: e instanceof Error ? e.message : 'Could not resume the fetch.' })
    }
  }

  const skipsPackageStep = isPickedAsSource(productType)
  const stepLabels = skipsPackageStep ? STEP_LABELS.filter((label) => label !== 'Package') : STEP_LABELS
  // The position of the current step in the bar, which has one step fewer when "Package" is skipped.
  const barStep = skipsPackageStep && step > 3 ? step - 1 : step
  usePageTrail({ title: stepLabels[barStep] ?? 'Publish', parents: ['Publish'], icon: TRAIL_ICONS.publish, active })
  const productLabel = PRODUCT_OPTIONS.find((o) => o.value === productType)?.title
  const folderName = (localSelection?.sourcePath ?? download.sourcePath ?? '').split(/[\\/]/).filter(Boolean).pop()
  // The S3 question belongs to the first of the two metadata steps: it is answered there, where it is seen.
  const s3Answered = productType !== 'camtrapdp' || s3Wanted === false || (s3Wanted === true && Boolean(s3Config.remoteId))
  const metadataContinueDisabled = preprocessing
    || (productType === 'camtrapdp' && (!dpNameValid || !dpVersionValid || organizationOptions.length === 0))
    || (productType === 'yolo' && (!yoloDataset || !yoloMetadataValid(yoloMetadata) || organizationOptions.length === 0))
    || !publicationReady
    || (productType === 'ai_model' && (!modelForm || !modelFormComplete(modelForm) || !isNewerVersion(modelForm.version, previousVersion)))
    || (productType === 'image_gallery' && (!galleryForm || !galleryFormComplete(galleryForm) || !isNewerVersion(galleryForm.version, previousVersion) || galleryCatalogDirty))
    || (productType === 'yolo' && (!yoloMetadata.title?.trim() || !yoloMetadata.description?.trim()))
    || (productType === 'yolo' && !isNewerVersion(yoloMetadata.version, previousVersion))
    || (productType === 'camtrapdp' && previousVersion !== null && !isNewerVersion(dpVersion, previousVersion))
    || !s3Answered
  // Camtrap DP and YOLO: the metadata step is two steps of its own — what is published, then its metadata.
  const metadataSteps = productType === 'camtrapdp' || isPickedAsSource(productType)
  const publicationSummary = publication?.kind === 'version'
    ? <>A new version{publication.previous?.title ? <> of {publication.previous.title}</> : null}{previousVersion ? <> (last published: {previousVersion})</> : null}</>
    : 'A new dataset'
  const isVersion = publication?.kind === 'version'
  const partRank = { kind: 0, find: 1, review: 2 } as const
  const goToPart = (part: 'kind' | 'find' | 'review') => {
    setMetadataPart(part)
    setMetadataReached((reached) => (partRank[part] > partRank[reached] ? part : reached))
  }
  const partStatus = (part: 'kind' | 'find' | 'review') =>
    partRank[part] > partRank[metadataReached] ? 'locked' : metadataPart === part ? 'open' : 'done'
  // YOLO: the editor has its own sections, and the Back and Continue of the step move between them before they leave the step.
  const yoloSections = productType === 'yolo'
  const yoloLastSection = yoloSection === YOLO_SECTIONS.length - 1
  const yoloRequired = yoloRequirements(yoloMetadata, previousVersion)
  const reviewMetadata = (content: ReactNode) => !metadataSteps ? content : (
    <WizardStep n={isVersion ? 3 : 2} title={productType === 'yolo' ? 'Describe your dataset' : productType === 'ai_model' ? 'Describe your model' : productType === 'image_gallery' ? 'Describe your gallery' : 'Review metadata'} status={!publicationReady ? 'locked' : partStatus('review')} canEdit={!preprocessing} onEdit={() => goToPart('review')}
                description={productType === 'camtrapdp'
                  ? "Review the package's own fields and choose any preprocessing, before continuing."
                  : 'Check what we found and fill in the rest. Everything marked Required is needed to publish.'}>
      {content}
      <div className="flex items-center justify-between gap-3 mt-6">
        <button
          type="button" className={btnOutline} disabled={preprocessing}
          onClick={() => (yoloSections && yoloSection > 0 ? setYoloSection(yoloSection - 1) : goToPart(isVersion ? 'find' : 'kind'))}
        ><span aria-hidden="true">← </span>Back</button>
        {yoloSections && (
          <span
            role="status"
            className={`hidden sm:inline-flex items-center gap-2 px-3 py-1.5 text-sm rounded-full border ${yoloRequired.ready === yoloRequired.total
              ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
              : 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-400'}`}
          >
            {yoloRequired.ready === yoloRequired.total ? '✓ ' : ''}{yoloRequired.ready} of {yoloRequired.total} required fields ready
          </span>
        )}
        {yoloSections && !yoloLastSection ? (
          <button type="button" className={btnPrimary} onClick={() => setYoloSection(yoloSection + 1)}>
            Continue<span aria-hidden="true"> →</span>
          </button>
        ) : (
          <button
            type="button" className={`${btnPrimary} flex items-center gap-2`} onClick={handleContinueToPreprocessing}
            disabled={metadataContinueDisabled || (yoloSections && yoloRequired.ready < yoloRequired.total)}
          >
            {preprocessing && <SmallSpinner />}
            {preprocessing ? (s3Progress?.status === 'running' ? 'Uploading images…' : 'Processing…') : 'Continue'}
          </button>
        )}
      </div>
    </WizardStep>
  )

  return (
    <div className={PAGE_CLASS}>
      <PageTitle title="Publish a data product" description="Fetch it, review its metadata and publish it to one or more repositories." />

      <StepBar labels={stepLabels} current={barStep} />

      {/* ── Step 0: product type ── */}
      {step === 0 && (
        <div>
          <h4 className="text-lg font-semibold mb-1">What do you want to publish?</h4>
          <p className="text-zinc-500 dark:text-zinc-400 mb-6 text-sm">Choose the type of product you want to fetch and publish.</p>

          <ProductCards
            options={PRODUCT_OPTIONS.filter((o) => !o.available || products.includes(o.value))}
            value={productType}
            onChoose={(value) => {
              setProductType(value)
              // Reset repo selection for the newly-chosen product type
              // rather than carrying over whatever was picked for a
              // previous one (e.g. going Back from Software's own
              // mandatory Zenodo to pick Camtrap DP instead) — seeded
              // with that type's own mandatory repos, if any.
              const mandatory = MANDATORY_REPOS_BY_PRODUCT_TYPE[value] ?? []
              setSelectedRepos(new Set(mandatory))
              setPublishOrder(mandatory)
            }}
          />

          <div className="mt-6 flex items-center justify-between gap-3 border-t border-zinc-200/70 dark:border-zinc-800/80 pt-6">
            {onBack ? <button type="button" className={btnOutline} onClick={onBack}><span aria-hidden="true">← </span>Back</button> : <span />}
            <button type="button" className={btnPrimary} disabled={!productType} onClick={() => setStep(1)}>
              {productType ? `Continue with ${PRODUCT_OPTIONS.find((o) => o.value === productType)?.title ?? ''}` : 'Continue'}<span aria-hidden="true">→</span>
            </button>
          </div>
        </div>
      )}

      {/* ── Step 1: source ── */}
      {step === 1 && resumingFetch && (
        <div>
          <h4 className="text-lg font-semibold mb-1">Resume the interrupted fetch?</h4>
          <p className="text-zinc-500 dark:text-zinc-400 mb-6 text-sm">
            {sourceType === 'trapper'
              ? "This session was fetching from Trapper when it was interrupted — already-downloaded files won't be redone. Credentials are never saved, so re-enter them to continue."
              : sourceType === 'agouti'
              ? "This session was waiting for an Agouti export when it was interrupted — the same export is picked up, with the saved API key."
              : sourceType === 'git'
              ? "This session was cloning a git repository when it was interrupted — already-cloned files won't be redone."
              : "This session was fetching a Camtrap DP archive when it was interrupted — already-downloaded files won't be redone."}
          </p>

          {sourceType === 'trapper' && (
            <div className="space-y-4 mb-6" style={{ maxWidth: 400 }}>
              <div>
                <label htmlFor="resume-trapper-username" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Username</label>
                <input
                  id="resume-trapper-username" type="text" value={resumeFetchUsername}
                  onChange={(e) => setResumeFetchUsername(e.target.value)} autoComplete="username"
                  className="w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
              <div>
                <label htmlFor="resume-trapper-password" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Password</label>
                <input
                  id="resume-trapper-password" type="password" value={resumeFetchPassword}
                  onChange={(e) => setResumeFetchPassword(e.target.value)} autoComplete="current-password"
                  className="w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
              </div>
            </div>
          )}

          {download.status === 'error' && (
            <p className="text-sm text-red-600 dark:text-red-400 mb-4">{download.error}</p>
          )}

          <div className="flex items-center gap-3">
            <button
              type="button" className={btnPrimary} onClick={handleResumeFetch}
              disabled={isDownloading || (sourceType === 'trapper' && (!resumeFetchUsername || !resumeFetchPassword))}
            >
              {isDownloading && <SmallSpinner />}
              {isDownloading ? 'Resuming…' : 'Resume'}
            </button>
            <button type="button" className={btnOutline} onClick={() => setResumingFetch(false)} disabled={isDownloading}>
              Start a new source instead
            </button>
          </div>
        </div>
      )}

      {step === 1 && refetching && record?.source && (
        <RecordSourcePanel
          source={record.source} busy={isDownloading}
          error={refetchError ?? (download.status === 'error' ? download.error : null)}
          onFetch={(credentials) => void refetch(credentials)}
          onChooseAnother={() => { setRefetching(false); setSourceType(null); setDownload({ status: 'idle', path: null, sourcePath: null, error: null }) }}
        />
      )}

      {step === 1 && !(refetching && record) && !resumingFetch && productType === 'yolo' && (
        <div>
          <h4 className="text-lg font-semibold mb-1 text-zinc-900 dark:text-zinc-100">AI dataset</h4>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
            Select the folder with the YOLO dataset, check its structure and its labels, and go on to describe it.
          </p>
          <YoloFolderSteps
            onSelectionChange={(selection) => { setSourceType('local'); setLocalSelection(selection) }}
            onContinue={handleNext}
            onBack={() => setStep(0)}
            initialPath={
              localSelection?.sourcePath
              ?? (resumeSession ? String(sessionFetch(resumeSession)?.params.path ?? sessionFetch(resumeSession)?.params.url ?? '') : undefined)
            }
            initialSessionTaskId={
              localSelection?.sessionTaskId
              ?? resumeSession?.task_id
            }
          />
        </div>
      )}

      {step === 1 && !(refetching && record) && !resumingFetch && (productType === 'ai_model' || productType === 'image_gallery' || productType === 'software') && (
        <div>
          <h4 className="text-lg font-semibold mb-1 text-zinc-900 dark:text-zinc-100">{{ ai_model: 'AI model', image_gallery: 'Image gallery', software: 'Software application' }[productType]}</h4>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">Select the {{ ai_model: 'model', image_gallery: 'images', software: 'code' }[productType]}, and go on to describe {productType === 'image_gallery' ? 'them' : 'it'}.</p>
          <CardSourceStep
            kind={productType}
            onSelectionChange={(selection) => { setSourceType('local'); setLocalSelection(selection) }}
            onContinue={handleNext}
            onBack={() => setStep(0)}
            initialPath={
              localSelection?.sourcePath
              ?? (resumeSession ? String(sessionFetch(resumeSession)?.params.path ?? sessionFetch(resumeSession)?.params.url ?? '') : undefined)
            }
            initialSessionTaskId={localSelection?.sessionTaskId ?? resumeSession?.task_id}
          />
        </div>
      )}

      {step === 1 && !(refetching && record) && !resumingFetch && !isPickedAsSource(productType) && productType !== 'software' && (
        <div>
          <h4 className="text-lg font-semibold mb-1">Where is it located?</h4>
          <p className="text-zinc-500 dark:text-zinc-400 mb-6 text-sm">Choose where to fetch the package from.</p>

          <div className={`grid grid-cols-1 gap-4 ${sourceOptions.length >= 4 ? 'sm:grid-cols-2' : sourceOptions.length >= 3 ? 'sm:grid-cols-3' : 'sm:grid-cols-2'}`}>
            {sourceOptions.map((option) => (
              <button
                key={option.value}
                type="button"
                disabled={!option.available}
                onClick={() => setSourceType(option.value)}
                className={[
                  'relative flex flex-col items-center gap-3 p-5 rounded-xl border-2 text-center transition-colors',
                  !option.available
                    ? 'border-zinc-200 dark:border-zinc-800 opacity-50 cursor-not-allowed'
                    : sourceType === option.value
                    ? 'border-blue-500 bg-blue-50 dark:bg-blue-950/30 cursor-pointer'
                    : 'border-zinc-300 dark:border-zinc-700 hover:border-blue-500 dark:hover:border-blue-500 hover:bg-blue-50 dark:hover:bg-blue-950/30 cursor-pointer',
                ].join(' ')}
              >
                <span className="text-4xl">{option.emoji}</span>
                <strong className="text-zinc-900 dark:text-zinc-100">{option.title}</strong>
                <span className="text-zinc-500 dark:text-zinc-400 text-sm">{option.description}</span>
              </button>
            ))}
          </div>

          {sourceType === 'trapper' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <TrapperConnectionForm onSelectionChange={setTrapperSelection} />
            </div>
          )}

          {sourceType === 'agouti' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <AgoutiConnectionForm onSelectionChange={setAgoutiSelection} />
            </div>
          )}

          {sourceType === 'local' && productType === 'camtrapdp' && (
            <div className="mt-8">
              <CardSourceStep
                kind="camtrapdp"
                onSelectionChange={(selection) => { setSourceType('local'); setLocalSelection(selection) }}
                onContinue={handleNext}
                onBack={() => { setSourceType(null); setLocalSelection(null) }}
                // What was given, which for the address of a zip is the address and not the folder it was extracted in: read again, it is the address that GBIF can use.
                initialPath={localSelection?.address ?? localSelection?.sourcePath ?? (resumeSession?.source_type === 'local' ? String(sessionFetch(resumeSession)?.params.path ?? '') : undefined)}
                initialSessionTaskId={localSelection?.sessionTaskId ?? (resumeSession?.source_type === 'local' ? resumeSession.task_id : undefined)}
              />
            </div>
          )}

          {sourceType === 'local' && productType && productType !== 'camtrapdp' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <LocalDirectoryForm
                productType={productType} onSelectionChange={setLocalSelection}
                // Re-mounts every time step 1 does (e.g. clicking "Back"
                // from step 2) — falls back to whatever THIS SAME run's
                // own localSelection already resolved (still alive at this
                // component's level, unlike LocalDirectoryForm's own
                // internal state) before falling back further to a
                // resumed session's original path/task_id, so neither a
                // Back-and-Next round trip nor a browser reload ever mints
                // a second, orphaned session for the very same directory.
                initialPath={
                  localSelection?.sourcePath
                  ?? (resumeSession?.source_type === 'local' ? String(sessionFetch(resumeSession)?.params.path ?? '') : undefined)
                }
                initialSessionTaskId={
                  localSelection?.sessionTaskId
                  ?? (resumeSession?.source_type === 'local' ? resumeSession.task_id : undefined)
                }
              />
            </div>
          )}

          {sourceType === 'git' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <GitCloneForm onSelectionChange={setGitUrl} />
            </div>
          )}

          {sourceType === 'archive' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <CamtrapDPArchiveForm onSelectionChange={setArchiveSourceUrl} />
            </div>
          )}
        </div>
      )}

      {/* ── Step 2: metadata review + anonymize/randomize, before preprocessing ── */}
      {step === 2 && download.status === 'done' && (
        <div>
          <StepChips chips={[
            { key: 'product', label: productLabel },
            ...(productType === 'yolo' && yoloDataset ? [
              { key: 'images', label: `${Object.values(yoloDataset.split_image_counts).reduce((a, b) => a + b, 0).toLocaleString('en-US')} images` },
              { key: 'classes', label: `${yoloDataset.class_names.length} ${yoloDataset.class_names.length === 1 ? 'class' : 'classes'}` },
            ] : []),
            ...(folderName ? [{ key: 'folder', label: folderName, mono: true }] : []),
          ]} />
          <h4 className="text-lg font-semibold mb-1">Metadata</h4>
          <p className="text-zinc-500 dark:text-zinc-400 mb-6 text-sm">
            First choose whether you're publishing a new dataset or a new version of one already published — for a
            new version, find the previous one so every repository gets linked to it. Then{' '}
            {productType === 'camtrapdp'
              ? "review the package's own datapackage.json fields, and choose any preprocessing, before continuing."
              : productType === 'ai_model'
                ? 'describe the model: what you write is kept in its model.yaml.'
              : productType === 'image_gallery'
                ? 'describe the gallery: what you write is kept in its gallery.yaml.'
              : productType === 'yolo'
                ? 'review the descriptive metadata stored in data.yaml (the dataset already passed validation) before continuing.'
                : 'continue: this product\'s metadata comes from its own CITATION.cff.'}
          </p>

          {(() => {
            if (!metadataSteps) {
              return (
                <>
                  <PublicationKindPicker value={publication} onChange={setPublication} />
                  {isVersion && (
                    <div className="mt-6">
                      <PreviousPublicationFinder
                        value={publication} onChange={setPublication}
                        repos={REPOS_BY_PRODUCT_TYPE[productType ?? 'camtrapdp'].filter(
                          (r): r is LookupRepo => r === 'hfh' || r === 'zenodo' || r === 'b2share' || r === 'gbif',
                        )}
                      />
                    </div>
                  )}
                </>
              )
            }
            const lookupRepos = REPOS_BY_PRODUCT_TYPE[productType ?? 'camtrapdp'].filter(
              (r): r is LookupRepo => r === 'hfh' || r === 'zenodo' || r === 'b2share' || r === 'gbif',
            )
            return (
              <>
                <div className="border-t border-zinc-200 dark:border-zinc-700" />
                <WizardStep n={1} title="What are you publishing?" status={partStatus('kind')} canEdit={!preprocessing} onEdit={() => goToPart('kind')}
                            description="A new dataset, or a new version of one already published." summary={publicationSummary}>
                  {productType === 'camtrapdp' && (
                    <S3ImageUploadPicker
                      wanted={s3Wanted} onWantedChange={setS3Wanted}
                      config={s3Config} onConfigChange={setS3Config}
                    />
                  )}
                  <PublicationKindPicker value={publication} onChange={setPublication} />
                  <div className="flex items-center justify-between gap-3 mt-4">
                    <button type="button" className={btnOutline} onClick={() => setStep(1)}><span aria-hidden="true">← </span>Back</button>
                    <button type="button" aria-label={isVersion ? 'Continue to find the previous publication' : 'Continue to review the metadata'}
                            className={btnPrimary} disabled={!publication || !s3Answered} onClick={() => goToPart(isVersion ? 'find' : 'review')}>
                      Continue<span aria-hidden="true"> →</span>
                    </button>
                  </div>
                </WizardStep>
                {isVersion && (
                  <WizardStep n={2} title="Find the previous publication" status={partStatus('find')} canEdit={!preprocessing} onEdit={() => goToPart('find')}
                              description="The repository and the identifier of the dataset this is a new version of."
                              summary={<>{publication?.previous?.title ?? 'Previous publication found'}{previousVersion ? <><br />Last published version {previousVersion}</> : null}</>}>
                    <PreviousPublicationFinder value={publication} onChange={setPublication} repos={lookupRepos} productType={productType} currentTitle={productType === 'yolo' ? yoloMetadata.title : productType === 'ai_model' ? modelForm?.title : productType === 'image_gallery' ? galleryForm?.title : null} />
                    <div className="flex items-center justify-between gap-3 mt-6">
                      <button type="button" className={btnOutline} onClick={() => goToPart('kind')}><span aria-hidden="true">← </span>Back</button>
                      <button type="button" aria-label="Continue to review the metadata" className={btnPrimary} disabled={!publicationReady} onClick={() => goToPart('review')}>
                        Continue<span aria-hidden="true"> →</span>
                      </button>
                    </div>
                  </WizardStep>
                )}
              </>
            )
          })()}

          {lookupError && !publication?.previous && publication?.kind === 'version' && (
            <Notice kind="warning" role="status" className="mt-4">
              The last version could not be looked up ({lookupError}). Find it below.
            </Notice>
          )}
          {changesError && <Notice kind="error" role="alert" className="mt-4">{changesError}</Notice>}

          {(publicationReady || metadataSteps) && reviewMetadata(<>
          {conflicts.length > 0 && <div className="mb-4"><ConflictNotices
            conflicts={conflicts} onUseSource={takeSourceValue}
            canUse={(c) => productType !== 'camtrapdp' || (c.field !== 'publisher' && c.field !== 'rights_holder')
              || organizationOptions.some((o) => o.title === c.theirs)}
          /></div>}
          {productType === 'yolo' && yoloDatasetError && (
            <p className="text-sm text-red-600 dark:text-red-400">{yoloDatasetError}</p>
          )}
          {productType === 'yolo' && !yoloDataset && !yoloDatasetError && (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">Reading data.yaml…</p>
          )}
          {productType === 'yolo' && yoloDataset && (
            <YoloMetadataEditor
              dataset={yoloDataset} value={yoloMetadata} onChange={setYoloMetadata}
              organizations={organizationOptions} authorOptions={authorOptions} organizationWarnings={yoloOrganizationWarnings}
              previousVersion={previousVersion} acknowledgementsSuffix={acknowledgementsSuffix}
              section={yoloSection} onSectionChange={setYoloSection}
            />
          )}

          {productType === 'image_gallery' && galleryError && <Notice kind="error" role="alert">{galleryError}</Notice>}
          {productType === 'image_gallery' && !galleryForm && !galleryError && (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">Reading the images…</p>
          )}
          {productType === 'image_gallery' && galleryForm && (
            <GalleryCardEditor value={galleryForm} onChange={setGalleryForm} images={galleryImages} previousVersion={previousVersion} inputDir={download.path ?? undefined} onCatalogDirty={setGalleryCatalogDirty} />
          )}
          {productType === 'ai_model' && modelError && <Notice kind="error" role="alert">{modelError}</Notice>}
          {productType === 'ai_model' && !modelForm && !modelError && (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">Reading model.yaml…</p>
          )}
          {productType === 'ai_model' && modelForm && (
            <ModelCardEditor value={modelForm} onChange={setModelForm} weights={modelWeights} previousVersion={previousVersion} />
          )}

          {productType === 'camtrapdp' && (
            <div className="space-y-4">
              <div>
                <label htmlFor="dp-name" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Name</label>
                <input
                  id="dp-name" type="text" value={dpName} onChange={(e) => setDpName(e.target.value)}
                  aria-invalid={!dpNameValid}
                  className={`w-full px-3 py-2 text-sm rounded border bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono ${dpNameValid ? 'border-zinc-300 dark:border-zinc-700' : 'border-red-500 dark:border-red-500'}`}
                />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  A short, url-usable (and preferably human-readable) name of the package.
                </p>
                {!dpNameValid && (
                  <p className="text-xs text-red-600 dark:text-red-400 mt-1">
                    Must be lower-case and contain only alphanumeric characters along with "." "_" or "-".
                  </p>
                )}
              </div>
              <div>
                <label htmlFor="dp-title" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Title</label>
                <input
                  id="dp-title" type="text" value={dpTitle} onChange={(e) => setDpTitle(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  A string providing a title or one sentence description for this package.
                </p>
              </div>
              <div>
                <label htmlFor="dp-description" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Description</label>
                <textarea
                  id="dp-description" rows={3} value={dpDescription} onChange={(e) => setDpDescription(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  A description of the package. The description MUST be Markdown formatted. A WildINTEL
                  attribution paragraph is always appended automatically — no need to add it here.
                </p>
              </div>
              <div>
                <label htmlFor="dp-homepage" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Homepage</label>
                <input
                  id="dp-homepage" type="text" value={dpHomepage} onChange={(e) => setDpHomepage(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono"
                />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  A URL for the home on the web that is related to this data package.
                </p>
              </div>
              <div>
                <label htmlFor="dp-version" className="block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Version</label>
                <input
                  id="dp-version" type="text" value={dpVersion} onChange={(e) => setDpVersion(e.target.value)}
                  aria-invalid={!dpVersionValid}
                  className={`w-full sm:w-48 px-3 py-2 text-sm rounded border bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 font-mono ${dpVersionValid ? 'border-zinc-300 dark:border-zinc-700' : 'border-red-500 dark:border-red-500'}`}
                />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  A version string identifying the version of the package.
                </p>
                {!dpVersionValid && (
                  <p className="text-xs text-red-600 dark:text-red-400 mt-1">
                    Use the form N, N.N or N.N.N (e.g. 2, 2.1, 2.1.3) — only the first number is required.
                  </p>
                )}
                {previousVersion && (
                  <p className={`text-xs mt-1 ${isNewerVersion(dpVersion, previousVersion) ? 'text-zinc-500 dark:text-zinc-400' : 'text-red-600 dark:text-red-400'}`}>
                    The last published version is {previousVersion} — this one must be newer.
                  </p>
                )}
              </div>
            </div>
          )}

          {productType === 'camtrapdp' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <h5 className="text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300">Contributors</h5>
              <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-3">
                Publisher and rights holder are always present, chosen from the organizations configured for
                this app. For everyone else, only their role can be changed here — name, email and
                affiliation come from the source and are shown for reference only.
              </p>
              {dpContributorWarnings.length > 0 && (
                <div className="mb-3 space-y-1">
                  {dpContributorWarnings.map((warning, i) => (
                    <p key={i} className="text-sm text-amber-600 dark:text-amber-400">⚠ {warning}</p>
                  ))}
                </div>
              )}
              <div className="space-y-3">
                <div className="flex items-center gap-3 flex-wrap">
                  <div className="flex-1 min-w-[10rem] text-sm text-zinc-500 dark:text-zinc-400">
                    Publisher
                  </div>
                  <select
                    aria-label="Publisher"
                    value={dpPublisher}
                    onChange={(e) => setDpPublisher(e.target.value)}
                    className="px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                  >
                    {organizationOptions.map((option) => (
                      <option key={option.title} value={option.title}>{option.title}</option>
                    ))}
                  </select>
                </div>
                <div className="flex items-center gap-3 flex-wrap">
                  <div className="flex-1 min-w-[10rem] text-sm text-zinc-500 dark:text-zinc-400">
                    Rights holder
                  </div>
                  <select
                    aria-label="Rights holder"
                    value={dpRightsHolder}
                    onChange={(e) => setDpRightsHolder(e.target.value)}
                    className="px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                  >
                    {organizationOptions.map((option) => (
                      <option key={option.title} value={option.title}>{option.title}</option>
                    ))}
                  </select>
                </div>
                {dpContributors.map((contributor, i) => (
                  <div key={i} className="flex items-center gap-3 flex-wrap">
                    <div className="flex-1 min-w-[10rem] text-sm">
                      <div className="text-zinc-900 dark:text-zinc-100">{contributor.title || 'Unnamed contributor'}</div>
                      {(contributor.email || contributor.organization) && (
                        <div className="text-xs text-zinc-500 dark:text-zinc-400">
                          {[contributor.email, contributor.organization].filter(Boolean).join(' · ')}
                        </div>
                      )}
                    </div>
                    <select
                      aria-label={`Role for ${contributor.title || 'this contributor'}`}
                      value={contributor.role ?? 'contributor'}
                      onChange={(e) => {
                        const role = e.target.value
                        setDpContributors((prev) => prev.map((c, j) => (j === i ? { ...c, role } : c)))
                      }}
                      className="px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                    >
                      {EDITABLE_CONTRIBUTOR_ROLES.map((role) => (
                        <option key={role} value={role}>{role}</option>
                      ))}
                    </select>
                    {contributorIsAuthor(contributor) && (
                      <div className="basis-full grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          aria-label={`Given names of ${contributor.title || 'this contributor'}`}
                          placeholder="Given names (optional)"
                          value={String(contributor.givenName ?? '')}
                          onChange={(e) => setDpContributors((prev) => prev.map((c, j) => (j === i ? withContributorNames(c, { givenName: e.target.value }) : c)))}
                          className="px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                        />
                        <input
                          aria-label={`Family names of ${contributor.title || 'this contributor'}`}
                          placeholder="Family names (optional)"
                          value={String(contributor.familyName ?? '')}
                          onChange={(e) => setDpContributors((prev) => prev.map((c, j) => (j === i ? withContributorNames(c, { familyName: e.target.value }) : c)))}
                          className="px-2 py-1.5 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100"
                        />
                        {contributorNamesAreHalf(contributor) && (
                          <p role="alert" className="sm:col-span-2 text-xs text-amber-700 dark:text-amber-400">
                            Both are needed for the citation to tell the given names from the family names; until then the title is used as it is.
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {productType === 'camtrapdp' && (
            <div className="mt-8">
              <div className="border-t border-zinc-200 dark:border-zinc-700 mb-6" />
              <label className="flex items-start gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={anonymizeCoordinates}
                  onChange={(e) => setAnonymizeCoordinates(e.target.checked)}
                  className="mt-1 w-4 h-4 rounded border-zinc-300 dark:border-zinc-600 text-blue-600 focus:ring-blue-500"
                />
                <span className="text-sm">
                  <span className="font-semibold text-zinc-800 dark:text-zinc-200">Anonymize deployment coordinates</span>
                  <span className="block text-zinc-500 dark:text-zinc-400">
                    Rounds every deployment's latitude/longitude before publishing, instead of
                    publishing the exact camera-trap location — useful for sensitive sites (poaching
                    risk, protected species, private land). The same rounding is applied wherever
                    this package is published, so every repository ends up with identical
                    coordinates.
                  </span>
                </span>
              </label>
              {anonymizeCoordinates && (
                <div className="mt-3 ml-7 flex items-center gap-2">
                  <label htmlFor="coordinate-decimals" className="text-sm text-zinc-600 dark:text-zinc-400">
                    Decimal places:
                  </label>
                  <input
                    id="coordinate-decimals"
                    type="number"
                    min={0}
                    max={6}
                    value={coordinateDecimals}
                    onChange={(e) => setCoordinateDecimals(Number(e.target.value))}
                    className="w-16 rounded-md border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 px-2 py-1 text-sm"
                  />
                  <span className="text-sm text-zinc-500 dark:text-zinc-400">(2 ≈ 1.1 km, 1 ≈ 11 km)</span>
                </div>
              )}
              <label className="flex items-start gap-3 cursor-pointer mt-4">
                <input
                  type="checkbox"
                  checked={randomizeMediaIds}
                  onChange={(e) => setRandomizeMediaIds(e.target.checked)}
                  className="mt-1 w-4 h-4 rounded border-zinc-300 dark:border-zinc-600 text-blue-600 focus:ring-blue-500"
                />
                <span className="text-sm">
                  <span className="font-semibold text-zinc-800 dark:text-zinc-200">Randomize media IDs</span>
                  <span className="block text-zinc-500 dark:text-zinc-400">
                    Replaces every mediaID that isn't already a UUID with one derived from the
                    domain below, keeping media.csv and observations.csv in sync — avoids leaking
                    the original export's own numbering convention, and stays consistent if this
                    same source is downloaded again later (re-running this produces the same ids,
                    it doesn't regenerate new ones).
                  </span>
                </span>
              </label>
              {randomizeMediaIds && (
                <div className="mt-3 ml-7">
                  <div className="flex items-center gap-2">
                    <label htmlFor="media-id-domain" className="text-sm text-zinc-600 dark:text-zinc-400">
                      Media ID domain:
                    </label>
                    <input
                      id="media-id-domain"
                      type="text"
                      value={mediaIdDomain}
                      onChange={(e) => { setMediaIdDomain(e.target.value); setMediaIdDomainEdited(true) }}
                      className="w-56 rounded-md border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 px-2 py-1 text-sm font-mono"
                    />
                  </div>
                  <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
                    Distinguishes this source's own mediaID numbering from any other's — auto-filled
                    from the Trapper/archive URL when available. For a local directory, use a
                    different value per dataset if you plan to process more than one, so their ids
                    never collide with each other.
                  </p>
                </div>
              )}
            </div>
          )}

          {s3Wanted === true && s3Progress && (preprocessing || s3Progress.dry_run) && (
            <div className="mt-6" role="status">
              <p className="text-sm text-blue-600 dark:text-blue-400">
                ☁️ {s3Progress.status === 'done'
                  ? `${s3Progress.dry_run ? 'Dry run finished — nothing was uploaded' : 'Upload finished'} (${s3Progress.log.filter((e) => e.action !== 'failed').length} files)`
                  : (STAGE_LABELS[s3Progress.stage] ?? 'Uploading images to the bucket…')}
                {s3Progress.stage === 'uploading' && (s3Progress.total ?? 0) > 0 && ` (${s3Progress.uploaded}/${(s3Progress.total ?? 0)})`}
              </p>
              {s3Progress.log.length > 0 && (
                <ul className="mt-2 max-h-64 overflow-auto rounded border border-zinc-200 dark:border-zinc-700 p-2 text-xs font-mono text-zinc-700 dark:text-zinc-300">
                  {s3Progress.log.map((entry, i) => (
                    <li key={i} className={entry.action === 'failed' ? 'text-red-600 dark:text-red-400' : undefined}>
                      {entry.action === 'failed'
                        ? <>{entry.file} ✘ {entry.key}</>
                        : <>{entry.file} → {entry.key} <span className="text-zinc-500">({entry.action})</span></>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {metadataError && (
            <p className="mt-6 text-sm text-red-600 dark:text-red-400">{metadataError}</p>
          )}
          </>)}
        </div>
      )}

      {/* ── Step 3: download result ── */}
      {step === 3 && download.status === 'done' && (
        <div>
          {comparison && <div className="mb-4"><ComparisonNotice comparison={comparison} /></div>}
          <h4 className="text-lg font-semibold mb-1">
            {sourceType === 'local' ? 'Package ready' : 'Package downloaded'}
          </h4>
          <p className="text-zinc-500 dark:text-zinc-400 mb-6 text-sm">
            {sourceType === 'local' ? 'The package is ready to use.' : 'The package was fetched successfully.'}
          </p>

          <div className="flex items-start gap-2.5 px-3.5 py-2.5 rounded-lg border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 text-sm">
            <svg className="w-4 h-4 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
            </svg>
            <span className="font-mono break-all">{download.path}</span>
          </div>

          <div className="flex flex-col items-start gap-2 mt-3">
            <button type="button" className={btnOutline} onClick={handleOpenFolder}>
              Open folder
            </button>
            {folderError && <p className="text-sm text-red-600 dark:text-red-400">{folderError}</p>}
          </div>

          {metadataError && (
            <p className="mt-6 text-sm text-red-600 dark:text-red-400">{metadataError}</p>
          )}

          {summary && !metadataComplete && (
            <CompleteMetadataForm
              inputDir={download.path ?? ''}
              summary={summary}
              onComplete={setSummary}
              sessionTaskId={sessionTaskId ?? undefined}
            />
          )}

          {summary && metadataComplete && !versionIsNewer && (
            <p className="mt-6 text-sm text-red-600 dark:text-red-400">
              This is version {summary.version ?? '(none)'}, but version {previousVersion} has already been published —
              a new version must be newer.
              {productType === 'software' && ' Bump the version in the repository\'s own CITATION.cff first.'}
            </p>
          )}

          {summary && metadataComplete && productType !== 'yolo' && previousTitle && titlesUnrelated(summary.title, previousTitle) && (
            <Notice kind="warning" role="status" className="mt-6">
              The title «{summary.title}» looks nothing like the previous publication's («{previousTitle}»). Check that
              this really is a new version of it.
            </Notice>
          )}

          {summary && metadataComplete && (
            <div className="mt-6 p-4 rounded-lg border border-zinc-200 dark:border-zinc-700">
              <h5 className="font-semibold text-zinc-900 dark:text-zinc-100 mb-3">
                {summary.title ?? 'metadata.json'}
              </h5>

              {summary.description && (
                <p className="text-sm text-zinc-600 dark:text-zinc-400 mb-3">{summary.description}</p>
              )}

              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                {summary.version && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Version</dt>
                    <dd className="text-zinc-800 dark:text-zinc-200">{summary.version}</dd>
                  </>
                )}
                {summary.license && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">License</dt>
                    <dd className="text-zinc-800 dark:text-zinc-200">
                      {summary.license.name ?? summary.license.id}
                    </dd>
                  </>
                )}
                {(summary.authors?.length ?? 0) > 0 && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Authors</dt>
                    <dd className="text-zinc-800 dark:text-zinc-200">
                      {(summary.authors ?? []).map((a) => a.name).filter(Boolean).join(', ')}
                    </dd>
                  </>
                )}
                {summary.homepage && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Homepage</dt>
                    <dd className="text-zinc-800 dark:text-zinc-200 break-all">
                      <a href={summary.homepage} target="_blank" rel="noreferrer" className="text-blue-600 dark:text-blue-400 hover:underline">
                        {summary.homepage}
                      </a>
                    </dd>
                  </>
                )}
              </dl>

              {productType === 'software' && summary.version && (
                softwareSnapshot ? (
                  <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
                    This code has no git history, so there is no tag to look for: it is taken as the code of version{' '}
                    <span className="font-mono">{summary.version}</span> of its CITATION.cff.
                  </p>
                ) : softwareTag ? (
                  <p className="mt-3 text-sm text-emerald-600 dark:text-emerald-400">
                    ✓ Checked out tag <span className="font-mono">{softwareTag}</span> — matches
                    CITATION.cff's own version.
                  </p>
                ) : (
                  <p role="alert" className="mt-3 text-sm text-red-600 dark:text-red-400">
                    ✗ No git tag matches version <span className="font-mono">{summary.version}</span> (<span className="font-mono">{summary.version}</span> or{' '}
                    <span className="font-mono">v{summary.version}</span> were looked for). A software application is published only at the
                    tag of its version: tag the release in the repository and read it again.
                  </p>
                )
              )}
            </div>
          )}

          {summary && metadataComplete && productType === 'software' && (
            <SoftwareMetadataEditor
              key={download.path ?? ''} inputDir={download.path ?? ''} summary={summary} onSaved={setSummary}
              sessionTaskId={sessionTaskId ?? undefined}
            />
          )}
        </div>
      )}

      {recordError && (
        <Notice kind="warning" role="alert" className="mb-4">
          What was published could not be added to the list of published products: {recordError}
        </Notice>
      )}

      {/* ── Step 4: repository selection ── */}
      {step === 4 && (
        <div>
          {comparison && <div className="mb-4"><ComparisonNotice comparison={comparison} /></div>}
          {download.path && (productType === 'software' || productType === 'ai_model' || productType === 'image_gallery') && (
            <CompletenessPanel path={download.path} productType={productType} />
          )}
          <StepChips chips={[
            { key: 'product', label: productLabel },
            ...((productType === 'yolo' ? yoloMetadata.title : summary?.title) ? [{ key: 'title', label: productType === 'yolo' ? yoloMetadata.title : summary?.title }] : []),
            ...((productType === 'yolo' ? yoloMetadata.version : summary?.version) ? [{ key: 'version', label: `Version ${productType === 'yolo' ? yoloMetadata.version : summary?.version}`, mono: true }] : []),
            ...(publication?.kind === 'version' ? [{ key: 'kind', label: 'New version' }] : []),
          ]} />
          <WizardStep
            n={1} title="Where do you want to publish it?" description="Choose one or more repositories to publish the package to."
            status={publishStage === 'where' ? 'open' : 'done'} canEdit={!executing && !executionDone} onEdit={() => { setPublishStarted(false); setRepoPart('where') }}
            summary={publishOrder.map((repoId) => REPO_OPTIONS.find((o) => o.value === repoId)?.title).join(', ')}
          >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {REPO_OPTIONS.map((option) => {
              const available = option.implemented && supportedRepos.includes(option.value)
              const selected = selectedRepos.has(option.value)
              const mandatory = productType ? (MANDATORY_REPOS_BY_PRODUCT_TYPE[productType] ?? []).includes(option.value) : false
              return (
                <button
                  key={option.value}
                  type="button"
                  disabled={!available || mandatory}
                  onClick={() => toggleRepo(option.value)}
                  className={[
                    'relative flex flex-col items-center gap-3 p-6 rounded-xl border-2 text-center transition-colors',
                    !available
                      ? 'border-zinc-200 dark:border-zinc-800 opacity-50 cursor-not-allowed'
                      : selected
                      ? `border-blue-500 bg-blue-50 dark:bg-blue-950/30 ${mandatory ? 'cursor-default' : 'cursor-pointer'}`
                      : 'border-zinc-300 dark:border-zinc-700 hover:border-blue-500 dark:hover:border-blue-500 hover:bg-blue-50 dark:hover:bg-blue-950/30 cursor-pointer',
                  ].join(' ')}
                >
                  {!option.implemented ? (
                    <span className="absolute top-2 right-2 text-[10px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded bg-zinc-200 dark:bg-zinc-700 text-zinc-500 dark:text-zinc-400">
                      Coming soon
                    </span>
                  ) : mandatory ? (
                    <span className="absolute top-2 right-2 text-[10px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300">
                      Required
                    </span>
                  ) : null}
                  {selected && (
                    <span className="absolute top-2 left-2 w-5 h-5 rounded-full bg-blue-600 text-white flex items-center justify-center">
                      <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                      </svg>
                    </span>
                  )}
                  <span className="text-4xl">{option.emoji}</span>
                  <strong className="text-zinc-900 dark:text-zinc-100">{option.title}</strong>
                  <span className="text-zinc-500 dark:text-zinc-400 text-sm">{option.description}</span>
                </button>
              )
            })}
          </div>

            <div className="flex items-center justify-between gap-3 mt-5">
              <button type="button" className={`${btnOutline} flex items-center gap-2`} onClick={() => setStep((s) => (skipsPackageStep && s === 4 ? 2 : s - 1))}><span aria-hidden="true">←</span>Back</button>
              <button type="button" aria-label="Continue to the publish order" className={btnPrimary} disabled={selectedRepos.size === 0} onClick={() => setRepoPart('order')}>
                Continue<span aria-hidden="true"> →</span>
              </button>
            </div>
          </WizardStep>

          <WizardStep
            n={2} title="In what order?"
            description="The first one publishes your dataset as it is. Each next one continues from what the one before it produced, for example with the DOI that Zenodo just created."
            status={publishStage === 'where' ? 'locked' : publishStage === 'order' ? 'open' : 'done'} canEdit={!executing && !executionDone} onEdit={() => { setPublishStarted(false); setRepoPart('order') }}
            summary={hfhGbifOrderLocked ? 'Hugging Face Hub, then GBIF' : publishOrder.length > 1 ? publishOrder.map((repoId) => REPO_OPTIONS.find((o) => o.value === repoId)?.title).join(' → ') : 'Only one repository, so there is nothing to order.'}
          >
            {hfhGbifOrderLocked ? (
              <p className="text-zinc-500 dark:text-zinc-400 text-sm">
                Hugging Face Hub always publishes first, then GBIF — its archive URL is derived from
                where Hugging Face Hub ends up, so there's nothing to reorder here.
              </p>
            ) : publishOrder.length > 1 ? (
              <ReorderList
                onMove={moveOrderTo}
                items={publishOrder.flatMap((repoId) => {
                  const option = REPO_OPTIONS.find((o) => o.value === repoId)
                  return option ? [{ key: repoId, name: option.title, content: <>{option.emoji} {option.title}</> }] : []
                })}
              />
            ) : (
              <p className="text-zinc-500 dark:text-zinc-400 text-sm">Only one repository is selected, so there is nothing to order.</p>
            )}
            <div className="flex items-center justify-between gap-3 mt-5">
              <button type="button" className={`${btnOutline} flex items-center gap-2`} onClick={() => setRepoPart('where')}><span aria-hidden="true">←</span>Back</button>
              <button type="button" aria-label="Set the settings" className={btnPrimary} disabled={selectedRepos.size === 0} onClick={startConfiguring}>
                Set the settings<span aria-hidden="true"> →</span>
              </button>
            </div>
          </WizardStep>

          {stoppedNotice && (
            <p className="mt-5 rounded-lg border border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-950/30 px-4 py-3 text-sm text-amber-800 dark:text-amber-300">
              You stopped the run. What was already published stays published, and the repositories that hadn't started were not touched.
            </p>
          )}

          <WizardStep
            n={3} title="Set the settings" description="We filled in the usual choices, in the order you picked. Change only what you need."
            status={publishStage === 'where' || publishStage === 'order' ? 'locked' : publishStage === 'settings' && !settingsDone ? 'open' : 'done'}
            canEdit={publishStage === 'settings'} onEdit={() => { setSettingsEditing(true); setOpenRepo(publishOrder[0] ?? null) }}
            summary={publishOrder.map((repoId) => REPO_OPTIONS.find((o) => o.value === repoId)?.title).join(', ')}
          >
          {publishOrder.map((repoId, i) => {
            const option = REPO_OPTIONS.find((o) => o.value === repoId)
            if (!option) return null
            const reviewed = reviewedRepos.includes(repoId)
            // GBIF registers the archive Hugging Face Hub ends up with, so it waits for HFH's own review.
            const locked = repoId === 'gbif' && publishOrder.includes('hfh') && !reviewedRepos.includes('hfh')
            return (
              <RepoPanel
                key={repoId}
                n={i + 1} title={option.title}
                summary={locked ? 'Review Hugging Face Hub first.' : repoSummary(repoId) ?? 'Not reviewed yet.'}
                reviewed={reviewed} locked={locked} open={openRepo === repoId}
                onToggle={() => setOpenRepo(openRepo === repoId ? null : repoId)}
              >
                {repoId === 'hfh' && (
                  <HFHPublishForm
                    productType={productType}
                    publication={publication}
                    productTitle={summary?.title}
                    productVersion={summary?.version}
                    dryRun={dryRun}
                    onOutputDirChange={(dir) => setOutputDirs((o) => ({ ...o, hfh: dir }))}
                    initialConfig={repoConfigs.hfh}
                    onBack={() => panelBack(i)}
                    onConfigured={(config) => handleConfigured('hfh', config)}
                  />
                )}
                {repoId === 'zenodo' && (
                  <ZenodoPublishForm
                    dryRun={dryRun}
                    publication={publication}
                    productType={productType}
                    onOutputDirChange={(dir) => setOutputDirs((o) => ({ ...o, zenodo: dir }))}
                    initialConfig={repoConfigs.zenodo}
                    onBack={() => panelBack(i)}
                    onConfigured={(config) => handleConfigured('zenodo', config)}
                  />
                )}
                {repoId === 'b2share' && (
                  <B2SharePublishForm
                    dryRun={dryRun}
                    publication={publication}
                    productType={productType}
                    onOutputDirChange={(dir) => setOutputDirs((o) => ({ ...o, b2share: dir }))}
                    initialConfig={repoConfigs.b2share}
                    onBack={() => panelBack(i)}
                    onConfigured={(config) => handleConfigured('b2share', config)}
                  />
                )}
                {repoId === 'gbif' && (() => {
                  const hfhWillProduceRemoteZip = publishOrder.includes('hfh')
                        const zenodoOrB2shareWithoutHfh = !hfhWillProduceRemoteZip
                    && (publishOrder.includes('zenodo') || publishOrder.includes('b2share'))
                  return (
              <GBIFPublishForm
                  dryRun={dryRun}
                  publication={publication}
                    onBack={() => panelBack(i)}
                  suggestedArchiveUrl={
                    hfhWillProduceRemoteZip
                      ? `https://huggingface.co/datasets/${repoConfigs.hfh?.repoId}/resolve/main/camtrapdp-remote.zip`
                      // No HFH in this run at all — if the source itself was a
                      // public archive URL (see CamtrapDPArchiveForm), that URL
                      // is already confirmed public and a valid Camtrap DP (the
                      // fetch step validates it the same way GBIF itself would
                      // need it to be), so it's directly reusable here as-is.
                      : fetchedAddress ?? undefined
                  }
                  archiveUrlLocked={hfhWillProduceRemoteZip}
                  archiveNotPublishedYet={hfhWillProduceRemoteZip}
                  // The "this isn't the local copy" note only makes sense for a
                  // local/Trapper source — a Public URL source IS already the
                  // real archive, nothing to clarify.
                  standaloneRegistration={!hfhWillProduceRemoteZip && !zenodoOrB2shareWithoutHfh && sourceType !== 'archive' && !fetchedAddress}
                  pendingFromOtherRepo={zenodoOrB2shareWithoutHfh}
                  packageDir={download.path ?? undefined}
                  initialConfig={repoConfigs.gbif}
                  onConfigured={(config) => handleConfigured('gbif', config)}
                />
                  )
                })()}
              </RepoPanel>
            )
          })}

          </WizardStep>

          <WizardStep
            n={4} title="Review and publish" description="Nothing is published until you press the button below."
            status={publishStage === 'settings' ? (settingsDone ? 'open' : 'locked') : publishStage === 'running' || publishStage === 'done' ? 'done' : 'locked'}
            canEdit={false} onEdit={() => {}}
            summary={`${dryRun ? 'Practice run' : 'Publish'} · ${publishOrder.map((repoId) => REPO_OPTIONS.find((o) => o.value === repoId)?.title).join(', ')}`}
          >
            <div className="space-y-2" role="radiogroup" aria-label="What to do">
              {[
                { dry: false, title: 'Publish', description: 'Uploads the package to the repositories above, in that order, and makes their records and DOIs.' },
                { dry: true, title: 'Practice run', description: 'Tries the whole process without publishing anything: nothing is uploaded or created, the DOIs are made up and no tokens are needed.' },
              ].map((m) => (
                <label key={m.title} className={`flex items-start gap-3 p-3 rounded-lg border cursor-pointer ${dryRun === m.dry ? 'border-blue-500 bg-blue-50 dark:bg-blue-950/30' : 'border-zinc-200 dark:border-zinc-700 hover:border-blue-400'}`}>
                  <input type="radio" name="publish-mode" className="mt-1" checked={dryRun === m.dry} onChange={() => setDryRun(m.dry)} />
                  <span>
                    <span className="block text-sm font-semibold text-zinc-900 dark:text-zinc-100">{m.title}</span>
                    <span className="block text-xs text-zinc-500 dark:text-zinc-400">{m.description}</span>
                  </span>
                </label>
              ))}
            </div>
            {needsPrimaryDoiChoice && (
              <div className="mt-5">
                <h6 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Which DOI should Hugging Face Hub cite as primary?</h6>
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-2">
                  Hugging Face Hub doesn't mint its own DOI. Both DOIs are cross-referenced in every
                  repository's citation, but it needs one of them as the main one.
                </p>
                <ChoiceCards
                  name="primary-doi-source" label="Primary DOI" layout="row"
                  value={primaryDoiSource}
                  onChoose={setPrimaryDoiSource}
                  options={[
                    { value: 'zenodo', title: 'Zenodo', description: "Hugging Face Hub cites Zenodo's DOI." },
                    { value: 'b2share', title: 'B2SHARE (EUDAT)', description: "Hugging Face Hub cites B2SHARE's DOI." },
                  ]}
                />
              </div>
            )}

            <section aria-label="What is going to be published" className={`${REVIEW_CARD} mt-4`}>
              <h6 className={REVIEW_HEAD}>
                <Glyph className="h-5 w-5 text-emerald-400"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></Glyph>
                What is going to be published
              </h6>
              {(() => {
                // Each repository with where it goes, as its settings say.
                const where = publishOrder.map((repoId) => {
                  const title = REPO_OPTIONS.find((o) => o.value === repoId)?.title ?? repoId
                  const at = repoSummary(repoId)?.split(' · ')[0]
                  return { repoId, title, at }
                })
                const names = where.map((w) => (w.at ? `${w.title} (${w.at})` : w.title))
                const list = names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0] ?? ''
                const title = productType === 'yolo' ? yoloMetadata.title : summary?.title
                const version = productType === 'yolo' ? yoloMetadata.version : summary?.version
                const rows: [string, ReactNode][] = [
                  ['Product', [productLabel, title].filter(Boolean).join(' · ')],
                  ['Version', version ? <span className="font-mono">{version}</span> : ''],
                  ['Where', (
                    // The flow: where the package comes from and what each repository hands on to the next one.
                    <div>
                    <ol aria-label="How the package flows" className="flex flex-wrap items-center gap-y-3">
                      <li className="rounded-lg border border-dashed border-zinc-400 dark:border-zinc-500 px-3 py-2">
                        <span className="block font-semibold">Your package</span>
                        <span className="block text-xs text-zinc-500 dark:text-zinc-400">{folderName ?? 'prepared here'}</span>
                      </li>
                      {where.map((w, i) => {
                        // What goes on to the next is the package as the one before left it: prepared by it, or unchanged, as chosen in
                        // its settings (“What you get back when it finishes”). The DOIs do not travel along the line: they are crossed
                        // among all of them before any is released (see the note under the diagram).
                        const before = i === 0 ? null : where[i - 1]
                        const beforeConfig = before ? repoConfigs[before.repoId] : null
                        const left = beforeConfig && 'outputMode' in beforeConfig && beforeConfig.outputMode === 'passthrough'
                          ? 'the package, unchanged'
                          : `the package as ${before?.title} prepared it`
                        const hands = before === null ? 'the package' : left
                        return (
                          <Fragment key={w.repoId}>
                            <li aria-hidden="true" className="flex flex-col items-center px-2 max-w-[9.5rem] text-center text-[11px] leading-tight text-zinc-500 dark:text-zinc-400">
                              <span>{hands}</span>
                              <Glyph className="h-5 w-8"><path d="M3 12h18M16 7l5 5-5 5" /></Glyph>
                            </li>
                            <li className="rounded-lg border border-zinc-300 dark:border-zinc-600 bg-white/60 dark:bg-zinc-900/40 px-3 py-2">
                              <span className="block"><span className="text-blue-500 dark:text-blue-400 font-semibold">{i + 1}.</span> <span className="font-semibold">{w.title}</span></span>
                              {w.at && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{w.at}</span>}
                            </li>
                          </Fragment>
                        )
                      })}
                    </ol>
                    {where.length > 1 && (
                      <p className="mt-3 text-xs text-zinc-500 dark:text-zinc-400">
                        Before any of them is released, they cross their identifiers: each one cites the DOIs of the others, and is uploaded
                        again if its files changed.
                      </p>
                    )}
                    </div>
                  )],
                  ['You’ll get', dryRun
                    ? `The files for ${list}, written into folders on this computer. Nothing is sent.`
                    : `A record in ${list}${where.length > 1 ? ', in that order, each one continuing from the one before it' : ''}.`],
                ]
                return (
                  <dl className="divide-y divide-zinc-200 dark:divide-zinc-700 text-sm">
                    {rows.filter(([, value]) => value !== '').map(([term, value]) => (
                      <div key={term} className="grid grid-cols-[7rem_1fr] gap-4 py-4">
                        <dt className="text-zinc-500 dark:text-zinc-400">{term}</dt>
                        <dd className="text-zinc-900 dark:text-zinc-100">{value}</dd>
                      </div>
                    ))}
                  </dl>
                )
              })()}
            </section>
            {dryRun ? (
              <div role="note" className="mt-4 flex items-start gap-4 rounded-2xl border border-blue-300 dark:border-blue-900/60 bg-blue-50 dark:bg-blue-950/30 px-6 py-5 text-blue-900 dark:text-blue-200">
                <span className="mt-0.5 text-blue-500"><Glyph className="h-6 w-6"><circle cx="12" cy="12" r="9" /><path d="M12 8h.01M11 12h1v5h1" /></Glyph></span>
                <div>
                  <p className="text-lg font-semibold">A practice run publishes nothing</p>
                  <p className="text-base leading-relaxed">It goes through every step and leaves the files it would have sent in a folder you can read. No account is used and no record is made.</p>
                </div>
              </div>
            ) : (
              <div role="note" className="mt-4 flex items-start gap-4 rounded-2xl border border-amber-300 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/30 px-6 py-5 text-amber-900 dark:text-amber-200">
                <span className="mt-0.5 text-amber-500"><Glyph className="h-6 w-6"><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></Glyph></span>
                <div>
                  <p className="text-lg font-semibold">Publishing creates the records</p>
                  <p className="text-base leading-relaxed">Each repository gets a record of this package, with its DOI where it has one. You can still go back and change anything until you press the button; once it is published, a change is a new version.</p>
                </div>
              </div>
            )}
            <div className="flex items-center justify-between gap-3 mt-5">
              <button type="button" className={`${btnOutline} ${BTN_BIG}`} onClick={() => { setSettingsEditing(true); setOpenRepo(publishOrder[0] ?? null) }}>
                <Glyph><path d="M19 12H5M11 6l-6 6 6 6" /></Glyph>Back
              </button>
              <button type="button" className={`${btnPrimary} ${BTN_BIG}`} disabled={!readyToConfirm} onClick={runPublishSequence}>
                <Glyph><path d="M12 16V4M7 9l5-5 5 5M5 20h14" /></Glyph>{dryRun ? 'Start practice run' : 'Start publishing'}
              </button>
            </div>
          </WizardStep>
          <WizardStep
            n={5} title="Publish" description="Publishes to each repository in turn, and tells where it is now."
            status={executionDone ? 'done' : executing ? (executionError ? 'error' : 'running') : 'locked'}
            canEdit={false} onEdit={() => {}} expanded badge={dryRun ? 'Practice run' : undefined}
          >
      {executing && !executionDone && (
        <div>

          {(() => {
            const current = publishOrder.find((repoId) => (progress[repoId] ?? IDLE_PROGRESS).status === 'running')
              ?? publishOrder.find((repoId) => (progress[repoId] ?? IDLE_PROGRESS).status === 'pending')
            if (!current || executionError) return null
            const currentIndex = publishOrder.indexOf(current)
            const next = publishOrder[currentIndex + 1]
            return (
              <div role="status" className="flex items-center gap-4 rounded-xl border border-blue-200 dark:border-blue-900 bg-blue-50 dark:bg-blue-950/40 px-5 py-4 mb-4">
                <BlueSpinner />
                <div>
                  <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                    {dryRun ? 'Practice run' : 'Publishing'} to {REPO_OPTIONS.find((o) => o.value === current)?.title} ({currentIndex + 1} of {publishOrder.length})…
                  </p>
                  <p className="text-sm text-zinc-600 dark:text-zinc-400">
                    {next ? `Next: ${REPO_OPTIONS.find((o) => o.value === next)?.title}. ` : 'This is the last one. '}You can leave this page open and come back.
                  </p>
                </div>
              </div>
            )
          })()}

          <div className="grid grid-cols-3 gap-3 mb-4">
            <Tile value={`${publishOrder.filter((r) => (progress[r] ?? IDLE_PROGRESS).status === 'done').length} of ${publishOrder.length}`} label="Repositories published" />
            <Tile value={String(publishOrder.filter((r) => (progress[r] ?? IDLE_PROGRESS).status === 'running').length)} label="Working now" />
            <Tile value={String(publishOrder.filter((r) => (progress[r] ?? IDLE_PROGRESS).status === 'pending').length)} label="Waiting" />
          </div>

          <ul className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/40 divide-y divide-zinc-200 dark:divide-zinc-700 overflow-hidden mb-4">
            {publishOrder.map((repoId, i) => {
              const option = REPO_OPTIONS.find((o) => o.value === repoId)
              if (!option) return null
              const repoProgress = progress[repoId] ?? IDLE_PROGRESS
              const where = repoSummary(repoId)?.split(' · ')[0]
              const pill = 'text-xs font-medium px-2.5 py-1 rounded-full flex-shrink-0'
              const steps = publishSteps(repoId, option.title, repoProgress)
              return (
                <li key={repoId} className={`px-5 py-4 ${repoProgress.status === 'running' ? 'bg-blue-50/60 dark:bg-blue-950/20' : ''}`}>
                  <div className="flex items-start gap-3">
                    <span className="mt-0.5 flex w-6 h-6 shrink-0 items-center justify-center">
                      {repoProgress.status === 'done'
                        ? <span aria-hidden="true" className="flex w-6 h-6 items-center justify-center rounded-full bg-emerald-600 text-white"><svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}><path strokeLinecap="round" strokeLinejoin="round" d="M5 12.5l4.5 4.5L19 7.5" /></svg></span>
                        : repoProgress.status === 'running' ? <BlueSpinner />
                        : repoProgress.status === 'error'
                          ? <span aria-hidden="true" className="flex w-6 h-6 items-center justify-center rounded-full bg-red-600 text-white text-xs font-bold">✕</span>
                          : <span aria-hidden="true" className="flex w-6 h-6 items-center justify-center rounded-full bg-zinc-200 dark:bg-zinc-700 text-xs text-zinc-600 dark:text-zinc-300">{i + 1}</span>}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className={`text-base font-semibold ${repoProgress.status === 'pending' ? 'text-zinc-500 dark:text-zinc-400' : 'text-zinc-900 dark:text-zinc-100'}`}>
                        {option.title}
                      </p>
                      {where && <p className="text-sm text-zinc-500 dark:text-zinc-400 font-mono break-all">{where}</p>}
                    </div>
                    {repoProgress.status === 'pending' && <span className={`${pill} bg-zinc-200 dark:bg-zinc-700 text-zinc-600 dark:text-zinc-300`}>Waiting</span>}
                    {repoProgress.status === 'running' && <span className={`${pill} bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300`}>Working…</span>}
                    {repoProgress.status === 'done' && <span className={`${pill} bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-400`}>✓ Done</span>}
                    {repoProgress.status === 'error' && <span className={`${pill} bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-400`}>Failed</span>}
                  </div>
                  {repoProgress.status === 'running' && (
                    <ol className="mt-4 space-y-3">
                      {steps.map((step) => (
                        <li key={step.label} className="flex items-start gap-3">
                          <span className={`w-6 h-6 rounded-full flex-shrink-0 flex items-center justify-center ${
                            step.state === 'done' ? 'bg-emerald-700 text-white'
                              : step.state === 'active' ? 'bg-blue-600' : 'bg-zinc-200 dark:bg-zinc-700'}`}>
                            {step.state === 'done' && (
                              <svg aria-hidden="true" className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}><path strokeLinecap="round" strokeLinejoin="round" d="M5 12.5l4.5 4.5L19 7.5" /></svg>
                            )}
                            {step.state === 'active' && <span className="w-3 h-3 border-2 border-white/40 border-t-white rounded-full animate-spin" />}
                          </span>
                          <span className="min-w-0">
                            <span className={`block text-sm font-semibold ${step.state === 'pending' ? 'text-zinc-500 dark:text-zinc-400' : 'text-zinc-900 dark:text-zinc-100'}`}>{step.label}</span>
                            <span className="block text-sm text-zinc-500 dark:text-zinc-400">{step.detail}</span>
                          </span>
                        </li>
                      ))}
                    </ol>
                  )}
                  {repoProgress.status === 'done' && repoProgress.repoUrl && (
                    <a
                      href={repoProgress.repoUrl} target="_blank" rel="noreferrer"
                      className="mt-2 block text-sm text-blue-600 dark:text-blue-400 hover:underline break-all"
                    >
                      {repoProgress.repoUrl}
                    </a>
                  )}
                  {repoProgress.status === 'error' && <p className="mt-2 text-sm text-red-600 dark:text-red-400">✘ {repoProgress.error}</p>}
                </li>
              )
            })}
          </ul>
          {!executionError && (
            <div>
              <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-4">
                If you stop, what is already published stays published. The repositories that haven't started won't be touched.
                {stopping && <> Stopping after this step…</>}
              </p>
              <div className="flex justify-end">
                <button type="button" className={btnOutline} disabled={stopping || !publishTaskId} onClick={stopPublishing}>
                  Stop
                </button>
              </div>
            </div>
          )}
          {executionError && (
            <div className="mt-6">
              <p className="text-sm text-red-600 dark:text-red-400 mb-3">{executionError}</p>
              <div className="flex justify-end gap-3">
                <button type="button" className={btnOutline} onClick={() => setExecuting(false)}>
                  Back
                </button>
                <button type="button" className={btnPrimary} onClick={retryFailedRepos}>
                  Retry failed repositories
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {executionDone && (() => {
        const titleOf = (repoId: RepoId) => REPO_OPTIONS.find((o) => o.value === repoId)?.title ?? repoId
        const titles = publishOrder.map(titleOf)
        const joined = titles.length > 1 ? `${titles.slice(0, -1).join(', ')} and ${titles[titles.length - 1]}` : titles[0] ?? ''
        // A repository that published before Hugging Face Hub already gave it its DOI.
        const hfhIndex = publishOrder.indexOf('hfh')
        const doiSource = publishOrder.slice(0, Math.max(hfhIndex, 0)).find((r) => r === 'zenodo' || r === 'b2share')
        const subtitle = dryRun
          ? "Nothing real was created — the generated files are in the folders below."
          : doiSource && hfhIndex > 0
            ? `${titleOf(doiSource)} went first, so its DOI is already in the Hugging Face citation.`
            : publishOrder.length > 1 ? 'Each repository continued from the one before it.' : null
        const finished = publishTimes?.end ?? null
        const tookSeconds = publishTimes && finished ? Math.max(0, Math.round((finished - publishTimes.start) / 1000)) : null
        const when = finished
          ? `${new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'UTC' }).format(finished)} UTC`
          : null
        const took = tookSeconds === null ? null : tookSeconds >= 60 ? `${Math.floor(tookSeconds / 60)} min ${tookSeconds % 60} s` : `${tookSeconds} s`
        const lastRepo = publishOrder[publishOrder.length - 1]
        const packageDir = outputDirs[lastRepo] ?? null
        const shortDir = packageDir ? `…/${packageDir.split('/').filter(Boolean).slice(-3).join('/')}` : null
        const where = (repoId: RepoId) => repoSummary(repoId)?.split(' · ')[0] ?? null
        const chip = 'text-xs font-medium px-2 py-0.5 rounded-full'
        const smallBtn = 'px-3 py-1.5 text-sm font-semibold rounded-lg border border-zinc-300 dark:border-zinc-600 text-zinc-800 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors'
        const linkBtn = 'px-3 py-1.5 text-sm font-semibold rounded-lg border border-blue-400/50 bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 hover:bg-blue-100 dark:hover:bg-blue-950/70 transition-colors'
        const hasLaterSync = !dryRun && (
          (publishOrder.includes('zenodo') && !publishOrder.includes('hfh'))
          || (publishOrder.includes('b2share') && !publishOrder.includes('hfh'))
          || (publishOrder.includes('gbif') && !!progress.gbif?.doi)
        )
        return (
          <div>
            {(when || took) && <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">{[when && `Last run ${when}`, took && `took ${took}`].filter(Boolean).join(' · ')}</p>}

            <div role="status" className="flex items-center gap-4 rounded-xl border border-emerald-300 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/40 px-5 py-4 mb-4">
              <span className="w-9 h-9 flex-shrink-0 rounded-full bg-emerald-600 text-white flex items-center justify-center">
                <svg aria-hidden="true" className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}><path strokeLinecap="round" strokeLinejoin="round" d="M5 12.5l4.5 4.5L19 7.5" /></svg>
              </span>
              <div>
                <p className="font-semibold text-emerald-900 dark:text-emerald-100">{dryRun ? (<>Practice run complete! <DryRunBadge /></>) : 'All done!'}</p>
                <p className="text-xs text-emerald-800/90 dark:text-emerald-200/80">{dryRun ? 'Simulated for' : 'Published to'} {joined}.{subtitle ? ` ${subtitle}` : ''}</p>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-5">
              <Tile value={String(publishOrder.length)} label={dryRun ? 'Repositories simulated' : 'Repositories published'} tone="green" />
              <Tile value={took ?? '—'} label="Time taken" />
              <Tile value={String(publishOrder.filter((r) => progress[r]?.doi || progress[r]?.pid).length)} label={dryRun ? 'Made-up identifiers' : 'DOIs and PIDs minted'} />
            </div>

            <section aria-label="Where it is now" className={`${REVIEW_CARD} mt-5`}>
              <h5 className={REVIEW_HEAD}>
                <Glyph className="h-5 w-5 text-emerald-400"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" /><circle cx="12" cy="10" r="2.5" /></Glyph>
                Where it is now
              </h5>
              <ul className="divide-y divide-zinc-200 dark:divide-zinc-700 -mb-4">
                {publishOrder.map((repoId) => {
                  const option = REPO_OPTIONS.find((o) => o.value === repoId)
                  if (!option) return null
                  const repoProgress = progress[repoId]
                  const repoUrl = repoProgress?.repoUrl ?? null
                  const identifier = repoProgress?.doi ?? repoProgress?.pid ?? null
                  return (
                    <li key={repoId} className="py-4">
                      <div className="flex items-start gap-3">
                        <span className="w-9 h-9 flex-shrink-0 rounded-full bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-lg">{option.emoji}</span>
                        <div className="min-w-0 flex-1">
                          <p className="flex items-center gap-2 flex-wrap text-base font-semibold text-zinc-900 dark:text-zinc-100">
                            {option.title}
                            <span className={`${chip} bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-400`}>{dryRun ? 'Simulated' : 'Published'}</span>
                            {where(repoId) && <span className="text-xs font-normal text-zinc-500 dark:text-zinc-400">{where(repoId)}</span>}
                          </p>
                          {!dryRun && repoUrl && <p className="mt-1 text-sm font-mono text-blue-600 dark:text-blue-400 break-all">{repoUrl}</p>}
                          {!dryRun && identifier && (
                            <p className="mt-1 text-sm text-zinc-700 dark:text-zinc-300">{repoProgress?.doi ? 'DOI' : 'PID'} <span className="font-mono">{identifier}</span></p>
                          )}
                          {dryRun && outputDirs[repoId] && <p className="mt-1 text-sm font-mono text-zinc-500 dark:text-zinc-400 break-all">{outputDirs[repoId]}</p>}
                          {!dryRun && repoUrl && (
                            <div className="mt-3 flex gap-2 flex-wrap">
                              <button type="button" className={smallBtn} onClick={() => { void navigator.clipboard?.writeText(repoUrl) }}>Copy link</button>
                              <a href={repoUrl} target="_blank" rel="noreferrer" className={linkBtn}>Open in {option.title}</a>
                            </div>
                          )}
                          {repoId === 'gbif' && !dryRun && (
                            <p className="mt-3 text-xs text-zinc-500 dark:text-zinc-400">
                              GBIF crawls new/updated endpoints within a few hours, not instantly — the dataset page
                              above is live now, but the images/occurrences themselves will only show up there once
                              that crawl finishes.
                            </p>
                          )}
                        </div>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </section>

            {packageDir && (
              <section aria-label="The prepared package" className={`${REVIEW_CARD} mt-4`}>
                <h5 className={REVIEW_HEAD}>
                  <Glyph className="h-5 w-5 text-emerald-400"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></Glyph>
                  {dryRun ? 'The files of the practice run' : 'Your copy of the prepared package'}
                </h5>
                <div className="flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-xs font-mono text-zinc-500 dark:text-zinc-400 break-all" title={packageDir}>{shortDir}</p>
                    {openFolderError && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{openFolderError}</p>}
                  </div>
                  <button
                    type="button" className={btnPrimary}
                    onClick={() => {
                      setOpenFolderError(null)
                      api.openDirectory(packageDir).catch(() => setOpenFolderError("This computer can't open the folder from here — it is at the path above."))
                    }}
                  >
                    Open folder
                  </button>
                </div>
              </section>
            )}

            {dryRun && (
              <p className="mt-4 text-sm text-zinc-500 dark:text-zinc-400">
                Adding a DOI to a dataset published earlier isn't available for a practice run (it would perform a real
                Hugging Face Hub upload) — the DOI cross-referencing already ran, simulated, as part of it.
              </p>
            )}

            {hasLaterSync && (
              <section className="mt-4 rounded-xl border border-zinc-200 dark:border-zinc-700">
                <button
                  type="button" aria-expanded={syncOpen} onClick={() => setSyncOpen((o) => !o)}
                  className="w-full flex items-center justify-between gap-4 px-5 py-4 text-left"
                >
                  <span>
                    <span className="block text-sm font-semibold text-zinc-900 dark:text-zinc-100">Add this DOI to a dataset published earlier</span>
                    <span className="block text-xs text-zinc-500 dark:text-zinc-400">For a Hugging Face dataset that went online before this {doiSource ? titleOf(doiSource) : 'record'} record existed.</span>
                  </span>
                  <svg aria-hidden="true" className={`w-4 h-4 flex-shrink-0 text-zinc-500 transition-transform ${syncOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 9l6 6 6-6" />
                  </svg>
                </button>
                <div hidden={!syncOpen} className="px-5 pb-5">
                  {/* Only for a Hugging Face Hub dataset published in some OTHER
                      run: when HFH is part of this one, the backend's own DOI
                      populate step already wrote Zenodo's DOI/B2SHARE's PID into
                      its CITATION.cff/README.md before tagging it — this manual
                      form would instead push to "main" after the tag, leaving
                      the two out of sync. */}
                  {publishOrder.includes('zenodo') && !publishOrder.includes('hfh') && (
                    <SyncDoiSection initialRecordId={recordIdFromUrl(progress.zenodo?.repoUrl)} />
                  )}
                  {publishOrder.includes('b2share') && !publishOrder.includes('hfh') && (
                    <SyncPidSection initialRecordId={recordIdFromUrl(progress.b2share?.repoUrl)} />
                  )}
                  {/* Unlike Zenodo/B2SHARE, GBIF doesn't always have a DOI to
                      sync — most organizations don't get one automatically (see
                      gbif.register_gbif_dataset) — so this only shows up when
                      this run's registration actually came back with one. When
                      Hugging Face Hub published in the same run, the backend
                      already synced it automatically (see publish_orchestrator's
                      own post-lock step) — this then just confirms it happened
                      instead of asking again for directory/repo/token already
                      known from this same run. */}
                  {publishOrder.includes('gbif') && progress.gbif?.doi && (
                    <GBIFSyncDoiSection
                      gbifOutputDir={outputDirs.gbif ?? ''}
                      alreadySyncedRepoUrl={progress.gbif.doiSyncedToHfh ? progress.hfh?.repoUrl : null}
                    />
                  )}
                </div>
              </section>
            )}

            {/* what happens next is asked as in wildintel-uploader: the question, then the options — one of them the main one */}
            <section aria-label="After publishing" className={`${REVIEW_CARD} mt-6`}>
              <h5 className={REVIEW_HEAD}>
                <Glyph className="h-5 w-5 text-blue-400"><path d="M5 12h14M13 6l6 6-6 6" /></Glyph>
                What next
              </h5>
              <p className="text-sm text-zinc-600 dark:text-zinc-300 mb-4">Do you want to publish something else?</p>
              <div role="group" aria-label="What next" className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button type="button" className={`${btnPrimary} ${BTN_BIG}`} onClick={handlePublishAgain}>
                  <Glyph><path d="M12 5v14M5 12h14" /></Glyph>Publish more
                </button>
                <button type="button" className={`${btnOutline} ${BTN_BIG}`} onClick={onFinish ?? handlePublishAgain}>
                  <Glyph><path d="M19 12H5M11 6l-6 6 6 6" /></Glyph>Back to the start
                </button>
              </div>
            </section>
          </div>
        )
      })()}
          </WizardStep>
        </div>
      )}

      {/* Navigation */}
      {step > 0 && !(step === 1 && refetching && record) && step !== 4 && !(step === 1 && (isPickedAsSource(productType) || productType === 'software' || (productType === 'camtrapdp' && sourceType === 'local')) && !resumingFetch) && !(step === 2 && metadataSteps && download.status === 'done') && (
        <div className="flex justify-between items-start mt-10">
          <button type="button" className={btnOutline} onClick={() => setStep((s) => (skipsPackageStep && s === 4 ? 2 : s - 1))}>
            Back
          </button>

          {step === 1 && !resumingFetch && (
            <div className="flex flex-col items-end gap-2">
              <button
                type="button"
                className={btnPrimary}
                disabled={!canProceed || isDownloading}
                onClick={handleNext}
              >
                {isDownloading && <SmallSpinner />}
                {isDownloading ? 'Downloading…' : 'Next'}
              </button>
              {download.status === 'error' && (
                <p className="text-sm text-red-600 dark:text-red-400 text-right">{download.error}</p>
              )}
            </div>
          )}

          {step === 2 && download.status === 'done' && (
            <button
              type="button"
              className={btnPrimary}
              onClick={handleContinueToPreprocessing}
              disabled={metadataContinueDisabled}
            >
              {preprocessing && <SmallSpinner />}
              {preprocessing ? (s3Progress?.status === 'running' ? 'Uploading images…' : 'Processing…') : 'Continue'}
            </button>
          )}

          {step === 3 && download.status === 'done' && (
            <button type="button" className={btnPrimary} disabled={!metadataComplete || !versionIsNewer || softwareWithoutTag} onClick={() => setStep(4)}>
              Next
            </button>
          )}

        </div>
      )}
    </div>
  )
}
