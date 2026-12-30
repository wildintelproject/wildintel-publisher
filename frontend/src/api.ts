import type {
  AgoutiProject,
  AppSettings, AppSettingsUpdate,
  BrowseResult, Organization, ClassificationProject, DatapackageFields, DatapackageSummary, Deployment,
  YoloDataYamlFields, YoloDataYamlMetadata, PreviousVersion, ProductAuthor, ModelCard, GalleryCard, Completeness, ProductType,
  AppliedChanges, PublicationComparison, PublicationRecord, BackupContents, Restoration,
  Flow, FlowDecisions,
  ConfigInfo, VersionCheck, Report, ReportSummary, StructureCheck, DeepCheckResult, SourceCheckDef, GBIFInstallation, OutputMode, PublishRepoConfig, ResearchProject, S3Remote, SessionSummary,
} from './types'
import { ACCESS_REFUSED, isNotOpenedByTheApp } from './access'

/** An error of the API, as a problem detail (RFC 9457): what the backend answers every error with. */
export interface Problem {
  /** The kind of error: the address of its entry in the documentation (…/errors/#already-running), or about:blank. */
  type: string
  title: string
  status?: number
  /** What happened, for the person: what the app shows. */
  detail?: string
  instance?: string
  /** The fields that are wrong, of a request that does not match its schema. */
  errors?: { type: string; loc: (string | number)[]; msg: string }[]
  /** Members of its own. */
  [member: string]: unknown
}

/** An error of the API: its message is the detail of its problem (what the page shows), and it keeps the problem, so that a page can
 * tell one kind of error from another. */
export class ApiError extends Error {
  readonly status?: number
  readonly problem?: Problem
  constructor(message: string, problem?: Problem, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.problem = problem
    this.status = status ?? problem?.status
  }

  /** The kind of the error ('already-running'), or undefined for one of no kind of its own (about:blank). */
  get kind(): string | undefined {
    const type = this.problem?.type
    return type && type !== 'about:blank' ? type.slice(type.lastIndexOf('#') + 1) : undefined
  }
}

/** The error of a failed answer: its problem, and the detail of it as the message. */
async function failure(r: Response): Promise<ApiError> {
  const text = await r.text().catch(() => r.statusText)
  let problem: Problem | undefined
  try {
    const parsed: unknown = JSON.parse(text)
    if (parsed && typeof parsed === 'object') problem = parsed as Problem
  } catch { /* not JSON: a proxy, the dev server… */ }
  if (problem && isNotOpenedByTheApp(problem)) window.dispatchEvent(new Event(ACCESS_REFUSED))
  const said = problem?.detail ?? problem?.title ?? text
  return new ApiError(typeof said === 'string' ? said : JSON.stringify(said), problem, r.status)
}

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const r = await fetch(url, options)
  if (!r.ok) throw await failure(r)
  return r.json() as Promise<T>
}

function post<T>(url: string, body: unknown): Promise<T> {
  return req<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

function put<T>(url: string, body: unknown): Promise<T> {
  return req<T>(url, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export const api = {
  checkHealth: async (): Promise<boolean> => {
    try {
      const r = await fetch('/api/health')
      return r.ok
    } catch {
      return false
    }
  },

  checkVersion: () => req<{ current: string }>('/api/version'),
  checkForUpdate: () => req<VersionCheck>('/api/version/check'),

  publications: () => req<PublicationRecord[]>('/api/publications'),
  addPublished: (productType: string, repo: string, identifier: string) =>
    post<PublicationRecord>('/api/publications/add', { product_type: productType, repo, identifier }),
  forgetPublication: (id: string) => req<{ ok: boolean }>(`/api/publications/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  /** What the user had changed, over the fields the source gives now. */
  applyPublicationChanges: (id: string, section: 'datapackage' | 'data_yaml', fields: object) =>
    post<AppliedChanges>(`/api/publications/${encodeURIComponent(id)}/changes`, { section, fields }),
  comparePublication: (id: string, inputDir: string) =>
    post<PublicationComparison>(`/api/publications/${encodeURIComponent(id)}/compare`, { input_dir: inputDir }),

  backupUrl: (reports: boolean) => `/api/backup/download?reports=${reports}`,
  /** What a backup holds; nothing is written. */
  readBackup: (file: Blob) =>
    req<BackupContents>('/api/backup/read', { method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file }),
  restoreBackup: (file: Blob, replace: boolean) =>
    req<Restoration>(`/api/backup/restore?replace=${replace}`, { method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file }),

  openFlow: (recordId: string, decisions: FlowDecisions = {}) => post<Flow>('/api/flows', { record_id: recordId, ...decisions }),
  getFlow: (id: string) => req<Flow>(`/api/flows/${encodeURIComponent(id)}`),
  confirmFlow: (id: string, tokens: Record<string, string>, dryRun: boolean) =>
    post<{ task_id: string }>(`/api/flows/${encodeURIComponent(id)}/confirm`, { tokens, dry_run: dryRun }),
  cancelFlow: (id: string) => req<{ ok: boolean }>(`/api/flows/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  listReports: () => req<ReportSummary[]>('/api/reports'),
  getReport: (id: string) => req<Report>(`/api/reports/${encodeURIComponent(id)}`),
  deleteReport: (id: string) => req<{ status: string }>(`/api/reports/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  /** Where a report can be downloaded from — its JSON, or a CSV with a row per entry. */
  reportUrl: (id: string, format: 'json' | 'csv') => `/api/reports/${encodeURIComponent(id)}/download?format=${format}`,

  getSettings: () => req<AppSettings>('/api/settings'),
  saveSettings: (update: AppSettingsUpdate) => put<AppSettings>('/api/settings', update),
  /** Changes only whether the welcome page is shown when the app opens — what its tick does. */
  setShowWelcome: (show: boolean) => put<{ show_welcome: boolean }>('/api/settings/show-welcome', { show }),

  // Deletes the log file and its rotated copies — logging goes on, into a new one.
  // The settings files the user can switch to (the default settings.toml plus
  // the ones created with addConfig); each one's file itself is downloaded
  // straight from /api/settings/configs/<id>/download.
  configs: () => req<ConfigInfo[]>('/api/settings/configs'),
  addConfig: (name: string) => post<ConfigInfo[]>('/api/settings/configs', { name }),
  activateConfig: (id: string) => post<ConfigInfo[]>(`/api/settings/configs/${encodeURIComponent(id)}/activate`, {}),
  openConfigFolder: (id: string) => post<{ ok: boolean }>(`/api/settings/configs/${encodeURIComponent(id)}/open-folder`, {}),
  clearLog: () => req<{ deleted: number }>('/api/settings/log', { method: 'DELETE' }),

  agoutiGetConfig: () => req<{ base_url: string; has_api_key: boolean }>('/api/agouti/config'),
  agoutiProjects: (url: string, apiKey: string) =>
    post<{ results: AgoutiProject[] }>('/api/agouti/projects', { base_url: url || null, api_key: apiKey || null }),
  agoutiStartDownload: (url: string, apiKey: string, projectId: string, clearCache = false) =>
    post<{ task_id: string }>('/api/agouti/download', {
      base_url: url || null, api_key: apiKey || null, project_id: projectId, ...(clearCache ? { clear_cache: true } : {}),
    }),
  agoutiDownloadStatus: (taskId: string) =>
    req<{ status: 'running' | 'done' | 'error'; path: string | null; error: string | null }>(`/api/agouti/download/${taskId}`),
  agoutiResumeDownload: (taskId: string, url: string) =>
    post<{ task_id: string }>(`/api/agouti/download/${taskId}/resume`, { base_url: url || null, api_key: null }),

  trapperGetConfig: () =>
    req<{ base_url: string | null; user_name: string | null; has_password: boolean }>('/api/trapper/config'),

  trapperTestConnection: (url: string, username: string, password: string) =>
    post<{ ok: boolean; research_projects_count: number }>('/api/trapper/test-connection', { url, username, password }),

  trapperResearchProjects: (url: string, username: string, password: string) =>
    post<{ results: ResearchProject[] }>('/api/trapper/research-projects', { url, username, password }),

  trapperClassificationProjects: (url: string, username: string, password: string, researchProjectPk: number) =>
    post<{ results: ClassificationProject[] }>('/api/trapper/classification-projects', {
      url, username, password, research_project_pk: researchProjectPk,
    }),

  trapperDeployments: (url: string, username: string, password: string, classificationProjectPk: number) =>
    post<{ results: Deployment[] }>('/api/trapper/deployments', {
      url, username, password, classification_project_pk: classificationProjectPk,
    }),

  trapperStartDownload: (
    url: string, username: string, password: string, projectId: number, deploymentId: string,
    includeEvents = true, clearCache = false,
  ) =>
    post<{ task_id: string }>('/api/trapper/download', {
      url, username, password, project_id: projectId, deployment_id: deploymentId,
      include_events: includeEvents, ...(clearCache ? { clear_cache: true } : {}),
    }),

  trapperDownloadStatus: (taskId: string) =>
    req<{ status: 'running' | 'done' | 'error'; path: string | null; error: string | null }>(
      `/api/trapper/download/${taskId}`,
    ),

  // Resumes a Trapper fetch an earlier interruption left on disk — same
  // project/deployment as the original request (persisted server-side);
  // only credentials need to be re-entered (never saved to disk).
  trapperResumeDownload: (taskId: string, url: string, username: string, password: string) =>
    post<{ task_id: string }>(`/api/trapper/download/${taskId}/resume`, { url, username, password }),

  softwareCloneStart: (url: string, clearCache = false) =>
    post<{ task_id: string }>('/api/software/clone', { url, clear_cache: clearCache }),

  softwareCloneStatus: (taskId: string) =>
    req<{ status: 'running' | 'done' | 'error'; path: string | null; error: string | null }>(
      `/api/software/clone/${taskId}`,
    ),

  // Resumes a git clone an earlier interruption left on disk — same url as
  // the original request; no credentials involved.
  softwareResumeClone: (taskId: string) =>
    post<{ task_id: string }>(`/api/software/clone/${taskId}/resume`, {}),

  camtrapdpFetchArchiveStart: (url: string, clearCache = false) =>
    post<{ task_id: string }>('/api/camtrapdp/fetch-archive', { url, clear_cache: clearCache }),

  camtrapdpFetchArchiveStatus: (taskId: string) =>
    req<{ status: 'running' | 'done' | 'error'; path: string | null; error: string | null }>(
      `/api/camtrapdp/fetch-archive/${taskId}`,
    ),

  // Resumes a public-URL fetch an earlier interruption left on disk — same
  // url as the original request; no credentials involved.
  camtrapdpResumeFetchArchive: (taskId: string) =>
    post<{ task_id: string }>(`/api/camtrapdp/fetch-archive/${taskId}/resume`, {}),

  // Copies path's core Camtrap DP files (datapackage.json + its 3 tables —
  // never any media) into an app-owned working directory (inside a
  // session — see services.session_store) and validates it. Synchronous,
  // unlike fetch-archive/Trapper's download above: it's just a few small
  // local files, not a network fetch. workingDir is what the rest of the
  // wizard should use as input_dir from here on; sourceDir (== path) is
  // kept only so media.csv's locally-referenced images can still be found
  // later, at the actual publish step (see mediaDir in publishAllStart
  // below) — never copied here. taskId is that session's own task_id,
  // present even on failure — pass it back in as sessionTaskId on every
  // later call for this same form (see LocalDirectoryForm's own debounced
  // live-preview) so a path edit reuses the same session_dir instead of
  // minting a new one per keystroke, and thread it into
  // generateProductMetadata/publishAllStart below exactly like a Trapper/
  // git/archive session's own task_id.
  resolveLocalSource: (path: string, sessionTaskId?: string) =>
    post<{ status: 'valid' | 'invalid'; workingDir: string | null; sourceDir: string; taskId: string; error: string | null }>(
      '/api/camtrapdp/resolve-local-source', { path, session_task_id: sessionTaskId },
    ),

  // anonymizeCoordinates/coordinateDecimals (Camtrap DP only) round
  // deployments.csv's latitude/longitude in inputDir itself, once, here —
  // see WizardPage's anonymizeCoordinates/coordinateDecimals state.
  // randomizeMediaIds (Camtrap DP only) replaces every mediaID that isn't
  // already a UUID with one derived from mediaIdDomain, same "applied once
  // here" shape — see WizardPage's mediaIdDomain state.
  // sessionTaskId (the session a prior Trapper/git/archive fetch, or a
  // Local Directory resolve, already started — see WizardPage's own
  // sessionTaskId state) flips that session's phase to "preprocessing"/
  // "preprocessed" server-side; undefined only for a request that
  // predates this feature.
  generateProductMetadata: (
    inputDir: string, productType: string,
    anonymizeCoordinates = false, coordinateDecimals = 2, randomizeMediaIds = false,
    mediaIdDomain = 'localhost', sessionTaskId?: string, recordId?: string,
  ) =>
    post<DatapackageSummary>('/api/camtrapdp/generate-metadata', {
      input_dir: inputDir, product_type: productType,
      anonymize_coordinates: anonymizeCoordinates, coordinate_decimals: coordinateDecimals,
      randomize_media_ids: randomizeMediaIds, media_id_domain: mediaIdDomain,
      session_task_id: sessionTaskId, record_id: recordId,
    }),

  completeProductMetadata: (
    inputDir: string, updates: Partial<Omit<DatapackageSummary, 'product_type' | 'hfh_repo_id'>>, sessionTaskId?: string,
  ) =>
    post<DatapackageSummary>('/api/camtrapdp/complete-metadata', { input_dir: inputDir, session_task_id: sessionTaskId, ...updates }),

  // Camtrap DP only — reads/patches datapackage.json ITSELF (not
  // metadata.json, see generateProductMetadata/completeProductMetadata
  // above). datapackageFields works even before generateProductMetadata
  // has ever run (no metadata.json needed yet), so the wizard's new
  // metadata-editing step can pre-fill its form right after the source is
  // downloaded/resolved. updateDatapackageFields is meant to be called
  // BEFORE generateProductMetadata: CamtrapDPAdapter.extract_metadata
  // re-reads these same fields from datapackage.json every time it runs,
  // so patching first is enough for metadata.json (and everything
  // generated from it) to pick up the new values, with no separate write.
  datapackageFields: (path: string) =>
    req<DatapackageFields>(`/api/camtrapdp/datapackage-fields?path=${encodeURIComponent(path)}`),

  updateDatapackageFields: (inputDir: string, updates: DatapackageFields, sessionTaskId?: string) =>
    post<{ ok: boolean }>('/api/camtrapdp/update-datapackage', { input_dir: inputDir, session_task_id: sessionTaskId, ...updates }),

  // YOLO only — same contract as resolveLocalSource above, except the
  // working copy holds just data.yaml (plus a pointer back to path for
  // images/labels, never copied). yoloDataYamlFields/updateYoloDataYaml are
  // YOLO's counterpart of datapackageFields/updateDatapackageFields: the
  // metadata keys this tool adds to data.yaml, edited on the working copy
  // BEFORE generateProductMetadata, which re-reads them from there.
  yoloStructureCheck: (inputDir: string) =>
    post<{ checks: StructureCheck[]; ok: boolean }>('/api/yolo/structure-check', { input_dir: inputDir }),
  /** Reads, or with `remove` changes, whether the GPS position is removed from the published images. */
  yoloRemoveGps: (inputDir: string, remove?: boolean) =>
    post<{ remove: boolean }>('/api/yolo/remove-gps', { input_dir: inputDir, remove }),
  yoloDeepChecks: (inputDir: string, checks: string[], sessionTaskId?: string, strictness?: Record<string, string>) =>
    post<{ results: DeepCheckResult[]; report_id: string | null }>('/api/yolo/deep-checks', { input_dir: inputDir, checks, session_task_id: sessionTaskId, strictness }),
  yoloResolveLocalSource: (path: string, sessionTaskId?: string) =>
    post<{ status: 'valid' | 'invalid'; workingDir: string | null; sourceDir: string; datasetDir?: string | null; taskId: string; error: string | null }>(
      '/api/yolo/resolve-local-source', { path, session_task_id: sessionTaskId },
    ),

  // AI model: a session working copy with its model.yaml, which the editor writes before generateProductMetadata.
  modelResolveSource: (path: string, sessionTaskId?: string) =>
    post<{ status: 'valid' | 'invalid'; workingDir: string | null; sourceDir: string; taskId: string; error: string | null }>(
      '/api/ai-model/resolve-source', { path, session_task_id: sessionTaskId },
    ),

  modelCard: (path: string) =>
    req<{ card: ModelCard; weights: { name: string; size: number }[] }>(`/api/ai-model/card?path=${encodeURIComponent(path)}`),

  updateModelCard: (inputDir: string, card: ModelCard) =>
    post<{ ok: boolean }>('/api/ai-model/update-card', { input_dir: inputDir, card }),

  // A software application given as a folder, a zip or the address of a zip (a git address goes through softwareCloneStart).
  softwareResolveSource: (path: string, sessionTaskId?: string) =>
    post<{ status: 'valid' | 'invalid'; workingDir: string | null; sourceDir: string; datasetDir?: string | null; taskId: string; error: string | null }>(
      '/api/software/resolve-source', { path, session_task_id: sessionTaskId },
    ),

  // Image gallery: the same, with gallery.yaml.
  galleryResolveSource: (path: string, sessionTaskId?: string) =>
    post<{ status: 'valid' | 'invalid'; workingDir: string | null; sourceDir: string; datasetDir?: string | null; taskId: string; error: string | null }>(
      '/api/image-gallery/resolve-source', { path, session_task_id: sessionTaskId },
    ),
  // The checks the source step offers for a type of product, and running some of them over its working copy.
  sourceChecks: (productType: string) =>
    req<SourceCheckDef[]>(`/api/product/source-checks?product_type=${encodeURIComponent(productType)}`),
  runSourceChecks: (productType: string, inputDir: string, checks: string[], sessionTaskId?: string, strictness?: Record<string, string>) =>
    post<{ results: DeepCheckResult[]; report_id: string | null }>('/api/product/run-source-checks', {
      product_type: productType, input_dir: inputDir, checks, session_task_id: sessionTaskId, strictness,
    }),
  completeness: (path: string, productType: string) =>
    req<Completeness>(`/api/product/completeness?path=${encodeURIComponent(path)}&product_type=${encodeURIComponent(productType)}`),
  galleryCard: (path: string) =>
    req<{ card: GalleryCard; images: { count: number; size: number; with_gps: number } }>(`/api/image-gallery/card?path=${encodeURIComponent(path)}`),
  galleryCatalog: (path: string) =>
    req<{ known: Record<string, string>; rows: Record<string, string>[]; images: string[] }>(`/api/image-gallery/catalog?path=${encodeURIComponent(path)}`),
  updateGalleryCatalog: (inputDir: string, rows: Record<string, string>[]) =>
    post<{ ok: boolean }>('/api/image-gallery/update-catalog', { input_dir: inputDir, rows }),
  updateGalleryCard: (inputDir: string, card: GalleryCard) =>
    post<{ ok: boolean }>('/api/image-gallery/update-card', { input_dir: inputDir, card }),

  yoloDataYamlFields: (path: string) =>
    req<YoloDataYamlFields>(`/api/yolo/data-yaml-fields?path=${encodeURIComponent(path)}`),

  updateYoloDataYaml: (inputDir: string, fields: YoloDataYamlMetadata, sessionTaskId?: string) =>
    post<{ ok: boolean }>('/api/yolo/update-data-yaml', { input_dir: inputDir, session_task_id: sessionTaskId, ...fields }),

  datapackageSummary: (path: string) =>
    req<DatapackageSummary>(`/api/camtrapdp/summary?path=${encodeURIComponent(path)}`),

  datapackageDownloadUrl: (path: string) =>
    `/api/camtrapdp/download?path=${encodeURIComponent(path)}`,

  // settings.toml's own PRODUCT.organizations, shared by every product type (see
  // wildintel_publisher.config.ProductSettings), offered as the
  // selectable options for BOTH the "publisher" and "rightsHolder"
  // contributor roles in WizardPage's metadata-editing step. Hand-edit
  // settings.toml's own [[PRODUCT.organizations]] to add/remove one —
  // no frontend code change needed.
  organizations: () => req<Organization[]>('/api/product/organizations'),

  // settings.toml's own PRODUCT.authors — quick-add options for a product's
  // authors in the metadata step (see YoloMetadataEditor).
  authors: () => req<ProductAuthor[]>('/api/product/authors'),

  openFolder: (path: string) =>
    post<{ ok: boolean }>('/api/camtrapdp/open-folder', { path }),

  // The operating system's own folder dialog (opened by the backend, which
  // runs on this same machine) — path is null when the user cancels; throws
  // (501) when this machine has no such dialog, so callers fall back to the
  // in-page DirectoryPicker.
  fsPickDirectory: (initialPath?: string, title?: string) =>
    post<{ path: string | null }>('/api/fs/pick-directory', { initial_path: initialPath || null, title: title || null }),

  fsPickZip: (initialPath?: string, title?: string, ndjson?: boolean) =>
    post<{ path: string | null }>('/api/fs/pick-zip', { initial_path: initialPath || null, title: title || null, ndjson: ndjson || false }),

  fsBrowse: (path?: string, zips?: boolean, ndjson?: boolean) => {
    const query = new URLSearchParams({ ...(path ? { path } : {}), ...(zips ? { zips: 'true' } : {}), ...(zips && ndjson ? { ndjson: 'true' } : {}) }).toString()
    return req<BrowseResult>(`/api/fs/browse${query ? `?${query}` : ''}`)
  },

  hfhGetConfig: () =>
    req<{ username: string | null; output_dir: string; version: string; timeout: number; has_token: boolean }>(
      '/api/hfh/config',
    ),

  // Whether this Hugging Face Hub dataset already exists — the HFH form
  // warns when a "new dataset" would publish on top of it.
  // The saved token's own datasets (its user's and organizations') — the
  // "new version" picker's list (see PublicationKindPicker).
  hfhDatasets: (productType?: ProductType | null) =>
    req<{ id: string; title: string; version?: string | null; published?: string | null }[]>(
      productType === 'ai_model' ? '/api/hfh/datasets?product_type=ai_model' : '/api/hfh/datasets',
    ),

  hfhRepoExists: (repoId: string, productType?: ProductType | null) =>
    req<{ exists: boolean }>(
      `/api/hfh/repo-exists?repo_id=${encodeURIComponent(repoId)}${productType === 'ai_model' ? '&product_type=ai_model' : ''}`,
    ),

  // The previous version of an already-published dataset, found on every
  // repository reachable from one identifier (a HFH repo_id, a Zenodo/
  // B2SHARE record id, or any of their URLs/DOIs) — see
  // services.previous_version_service.
  previousVersion: (repo: 'hfh' | 'zenodo' | 'b2share' | 'gbif', identifier: string) =>
    post<PreviousVersion>('/api/publish/previous-version', { repo, identifier }),

  hfhTestToken: (repoId: string, token: string, version?: string) =>
    post<{ ok: boolean; username: string | null; version_conflict: boolean }>(
      '/api/hfh/test-token', { repo_id: repoId, token, version },
    ),

  hfhStartPublish: (params: {
    inputDir: string
    outputDir: string
    timeout: number
    repoId: string
    private: boolean
    token: string
    mirrorImages: boolean
    outputMode: OutputMode
  }) =>
    // No "version" here: metadata.json already has one (the wizard requires
    // it to be filled in before Step 3 — see missingRequiredFields), and the
    // backend always prefers it over anything else.
    post<{ task_id: string }>('/api/hfh/publish', {
      input_dir: params.inputDir,
      output_dir: params.outputDir,
      timeout: params.timeout,
      repo_id: params.repoId,
      private: params.private,
      token: params.token,
      mirror_images: params.mirrorImages,
      output_mode: params.outputMode,
    }),

  hfhPublishStatus: (taskId: string) =>
    req<{
      status: 'running' | 'done' | 'error'
      stage?: string | null
      repo_url?: string | null
      output_dir?: string | null
      error?: string | null
    }>(`/api/hfh/publish/${taskId}`),

  zenodoGetConfig: () =>
    req<{
      environment: 'sandbox' | 'production'
      communities: string | null
      communities_by_environment: Record<'sandbox' | 'production', string | null>
      output_dir: string
      version: string
      timeout: number
      has_token: boolean
      has_token_by_environment: Record<'sandbox' | 'production', boolean>
    }>('/api/zenodo/config'),

  zenodoTestToken: (token: string, environment: string) =>
    post<{ ok: boolean }>('/api/zenodo/test-token', { token, environment }),

  zenodoStartPublish: (params: {
    inputDir: string
    outputDir: string
    timeout: number
    mirrorImages: boolean
    hfhRepoId: string
    environment: string
    communities: string
    token: string
    outputMode: OutputMode
  }) =>
    // No "version" here: metadata.json already has one (the wizard requires
    // it to be filled in before Step 3 — see missingRequiredFields), and the
    // backend always prefers it over anything else.
    post<{ task_id: string }>('/api/zenodo/publish', {
      input_dir: params.inputDir,
      output_dir: params.outputDir,
      timeout: params.timeout,
      mirror_images: params.mirrorImages,
      hfh_repo_id: params.hfhRepoId || null,
      environment: params.environment,
      communities: params.communities || null,
      token: params.token,
      output_mode: params.outputMode,
    }),

  zenodoPublishStatus: (taskId: string) =>
    req<{
      status: 'running' | 'done' | 'error'
      stage?: string | null
      doi?: string | null
      record_url?: string | null
      output_dir?: string | null
      error?: string | null
    }>(`/api/zenodo/publish/${taskId}`),

  // Published depositions belonging to the caller's own token, on
  // `environment` — ZenodoPublishForm's own "Search existing depositions"
  // button, so the user can pick an existingDepositionId instead of typing/
  // tracking a numeric id by hand. Unlike GBIF's public Registry search (by
  // organization), Zenodo's deposit API is always scoped to the token.
  zenodoDepositions: (environment: string, token: string, query?: string) =>
    post<{ id: string; title: string; version?: string | null; published?: string | null }[]>('/api/zenodo/depositions', { environment, token: token || null, query: query || null }),

  zenodoSyncDoi: (params: { environment: string; depositionId: string; hfhRepoId: string; hfhToken: string }) =>
    post<{ doi: string | null; repo_url: string }>('/api/zenodo/sync-doi', {
      environment: params.environment,
      deposition_id: Number(params.depositionId),
      hfh_repo_id: params.hfhRepoId,
      hfh_token: params.hfhToken,
    }),

  b2shareGetConfig: () =>
    req<{
      environment: 'sandbox' | 'production'
      community_id: string | null
      community_id_by_environment: Record<'sandbox' | 'production', string | null>
      output_dir: string
      version: string
      timeout: number
      has_token: boolean
      has_token_by_environment: Record<'sandbox' | 'production', boolean>
    }>('/api/b2share/config'),

  b2shareTestToken: (token: string, environment: string) =>
    post<{ ok: boolean }>('/api/b2share/test-token', { token, environment }),

  b2shareStartPublish: (params: {
    inputDir: string
    outputDir: string
    timeout: number
    mirrorImages: boolean
    hfhRepoId: string
    environment: string
    communityId: string
    token: string
    outputMode: OutputMode
  }) =>
    // No "version" here: metadata.json already has one (the wizard requires
    // it to be filled in before Step 3 — see missingRequiredFields), and the
    // backend always prefers it over anything else.
    post<{ task_id: string }>('/api/b2share/publish', {
      input_dir: params.inputDir,
      output_dir: params.outputDir,
      timeout: params.timeout,
      mirror_images: params.mirrorImages,
      hfh_repo_id: params.hfhRepoId || null,
      environment: params.environment,
      community_id: params.communityId || null,
      token: params.token,
      output_mode: params.outputMode,
    }),

  b2sharePublishStatus: (taskId: string) =>
    req<{
      status: 'running' | 'done' | 'error'
      stage?: string | null
      pid?: string | null
      record_url?: string | null
      output_dir?: string | null
      error?: string | null
    }>(`/api/b2share/publish/${taskId}`),

  // Published records belonging to the caller's own token, on
  // `environment` — B2SharePublishForm's own "Search existing records"
  // button, so the user can pick an existingRecordId instead of typing/
  // tracking one by hand. Unlike GBIF's public Registry search (by
  // organization), B2SHARE's (InvenioRDM) user-records API is always
  // scoped to the token.
  b2shareRecords: (environment: string, token: string, query?: string) =>
    post<{ id: string; title: string; version?: string | null; published?: string | null }[]>('/api/b2share/records', { environment, token: token || null, query: query || null }),

  b2shareSyncPid: (params: { environment: string; recordId: string; hfhRepoId: string; hfhToken: string }) =>
    post<{ pid: string | null; repo_url: string }>('/api/b2share/sync-pid', {
      environment: params.environment,
      record_id: params.recordId,
      hfh_repo_id: params.hfhRepoId,
      hfh_token: params.hfhToken,
    }),

  gbifGetConfig: () =>
    req<{
      environment: 'sandbox' | 'production'
      publishing_organization_key: string | null
      installation_key: string | null
      keys_by_environment: Record<
        'sandbox' | 'production',
        { publishing_organization_key: string | null; installation_key: string | null }
      >
      registry_language: string | null
      output_dir: string
      has_credentials: boolean
      has_credentials_by_environment: Record<'sandbox' | 'production', boolean>
    }>('/api/gbif/config'),

  gbifTestCredentials: (username: string, password: string, environment: string) =>
    post<{ ok: boolean }>('/api/gbif/test-credentials', { username, password, environment }),

  // settings.toml's own GBIF.installations — GBIFPublishForm's own
  // "Installation UUID" quick-fill dropdown, same idea as
  // organizations but for a GBIF installation (a distinct GBIF
  // concept, no Camtrap DP equivalent) instead of an organization.
  gbifInstallations: () => req<GBIFInstallation[]>('/api/gbif/installations'),

  gbifValidateArchive: (archiveUrl: string) =>
    post<{ ok: boolean }>('/api/gbif/validate-archive', { archive_url: archiveUrl }),

  // Datasets already published by organizationKey on `environment`
  // (sandbox/production) — GBIFPublishForm's own "search existing
  // datasets" button, so the user can pick a dataset_key instead of
  // typing/tracking a UUID by hand. A public GBIF Registry read; no
  // credentials involved.
  gbifOrganizationDatasets: (organizationKey: string, environment: string) =>
    post<{ key: string; title: string; published?: string | null }[]>('/api/gbif/organization-datasets', {
      organization_key: organizationKey, environment,
    }),

  gbifSyncDoi: (params: { gbifOutputDir: string; hfhOutputDir: string; hfhRepoId: string; hfhToken: string }) =>
    post<{ doi: string | null; repo_url: string }>('/api/gbif/sync-doi', {
      gbif_output_dir: params.gbifOutputDir,
      hfh_output_dir: params.hfhOutputDir,
      hfh_repo_id: params.hfhRepoId,
      hfh_token: params.hfhToken,
    }),

  s3GetConfig: () => req<{ remotes: S3Remote[] }>('/api/s3/config'),

  // Tests a remote's connection — the form being edited on the settings page
  // (credentials left blank fall back to the ones saved for remoteId).
  s3TestConnection: (params: {
    remoteId?: string; endpointUrl?: string; region?: string; bucket?: string
    accessKey?: string; secretKey?: string; verifySsl?: boolean
  }) =>
    post<{ ok: boolean }>('/api/s3/test-connection', {
      remote_id: params.remoteId || null,
      // '' (cleared) stays distinct from undefined (use the remote's saved value).
      endpoint_url: params.endpointUrl ?? null,
      region: params.region ?? null,
      bucket: params.bucket || null,
      access_key: params.accessKey || null,
      secret_key: params.secretKey || null,
      verify_ssl: params.verifySsl ?? null,
    }),

  // Downloads every public image of the package in inputDir and uploads it
  // to the bucket, rewriting media.csv's filePath to the public URLs — the
  // wizard starts it right after the metadata step has been applied, before
  // the user picks where to publish (see WizardPage's
  // handleContinueToPreprocessing). mediaDir: where media.csv's locally-
  // referenced images live when that isn't inputDir (a local source).
  s3UploadStart: (inputDir: string, s3: S3UploadParams, mediaDir?: string) =>
    post<{ task_id: string }>('/api/s3/upload', {
      input_dir: inputDir,
      media_dir: mediaDir || null,
      remote_id: s3.remoteId,
      dry_run: !!s3.dryRun,
    }),

  // Hosts the camtrapdp-remote.zip that GBIF reads in a saved remote of kind "archives" (never the bucket of the images), at
  // <prefix>/<name>/<version>/camtrapdp-remote.zip. A dry run builds and checks everything and uploads nothing.
  s3PublishArchive: (inputDir: string, remoteId: string, dryRun: boolean) =>
    post<S3ArchiveResult>('/api/s3/publish-archive', { input_dir: inputDir, remote_id: remoteId, dry_run: dryRun }),

  s3UploadStatus: (taskId: string) =>
    req<S3UploadStatus>(`/api/s3/upload/${taskId}`),

  // Publishes every selected repo in one go: upload phase for all of them,
  // then a cross-repo DOI populate pass, then release/lock for all of them
  // (see the backend's services.publish_orchestrator/doi_populate) — the
  // wizard no longer sequences each repo's own start/poll cycle itself.
  publishAllStart: (params: {
    inputDir: string
    // Where locally-referenced media (media.csv's filePath, non-URL
    // entries) actually lives — only different from inputDir for a local
    // Camtrap DP source, where inputDir is a working copy of just the core
    // files (see resolveLocalSource above) and the real media stayed at
    // this original path. Undefined/omitted for every other source type.
    mediaDir?: string
    version?: string
    timeout?: number
    primaryDoiSource?: 'zenodo' | 'b2share'
    // If true, nothing is actually uploaded/created/released anywhere —
    // Zenodo/B2SHARE's DOI reservation is simulated instead, so the DOI
    // cross-referencing step still has something real to work with. No
    // token/repo_id/community_id is required in this mode.
    dryRun?: boolean
    repos: PublishRepoConfig[]
    // The session a prior Trapper/git/archive fetch, or a Local Directory
    // resolve, (and, usually, preprocessing) already started — see
    // WizardPage's own sessionTaskId state. When given, the backend reuses
    // that exact session instead of minting a new one, so the fetched
    // source/preprocessing choices and this publish's own build dirs all
    // end up under the same folder. Undefined only for a request that
    // predates this feature.
    sessionTaskId?: string
  }) =>
    post<{ task_id: string }>('/api/publish/start', {
      input_dir: params.inputDir,
      media_dir: params.mediaDir || null,
      version: params.version,
      timeout: params.timeout,
      primary_doi_source: params.primaryDoiSource,
      dry_run: params.dryRun ?? false,
      repos: params.repos.map(_repoConfigToApi),
      session_task_id: params.sessionTaskId,
    }),

  // Stop: the run ends before the next repository starts; what is already published stays published.
  publishCancel: (taskId: string) =>
    req<{ status: string }>(`/api/publish/${encodeURIComponent(taskId)}/cancel`, { method: 'POST' }),

  // Shows a folder in this machine's file manager.
  openDirectory: (path: string) =>
    post<{ opened: boolean }>('/api/fs/open-directory', { path }),

  publishAllStatus: (taskId: string) =>
    req<{
      status: 'running' | 'done' | 'error' | 'cancelled'
      error?: string | null
      dry_run?: boolean | null
      /** Why what was published is not in the list of published products. */
      record_error?: string | null
      record_id?: string | null
      repos?: Record<string, {
        status: 'pending' | 'running' | 'done' | 'error'
        stage?: string
        error?: string | null
        repo_url?: string | null
        doi?: string | null
        pid?: string | null
        output_dir?: string | null
        doi_synced_to_hfh?: boolean | null
      }>
    }>(`/api/publish/${taskId}`),

  // Sessions an earlier interruption left on disk, at ANY phase (fetching a
  // source, preprocessing it, or publishing — see services.session_store) —
  // offered on web app startup so the user can resume or discard instead of
  // starting over. Never carries credentials (see SessionSummary's own
  // docstring).
  listPublishSessions: () => req<SessionSummary[]>('/api/publish/sessions'),

  // Resumes an interrupted session — same repos/order as the original run,
  // with freshly-supplied credentials (never persisted, so always required
  // again here). Already-finished repos, already-downloaded images, and
  // (for Zenodo/B2SHARE) already-uploaded files are skipped server-side.
  resumePublishStart: (taskId: string, repos: PublishRepoConfig[], version?: string, timeout?: number) =>
    post<{ task_id: string }>(`/api/publish/sessions/${taskId}/resume`, {
      repos: repos.map(_repoConfigToApi),
      version,
      timeout,
    }),

  // Permanently discards an interrupted session instead of resuming it.
  discardPublishSession: (taskId: string) =>
    req<{ status: string }>(`/api/publish/sessions/${taskId}`, { method: 'DELETE' }),
}

/** GET /api/s3/upload/{task_id} — see the backend's services.s3_service.
 * `total` is the number of unique objects to PUT once stage is "uploading". */
/** Where the zip that GBIF reads is, or would be. */
export interface S3ArchiveResult {
  url: string
  bucket: string
  key: string
  name: string
  version: string
  uploaded: boolean
  already_there: boolean
  warnings: string[]
}

export interface S3UploadStatus {
  status: 'running' | 'done' | 'error'
  stage: string
  error?: string | null
  downloaded_images?: number | null
  uploaded?: number | null
  total?: number | null
  rewritten?: number | null
  dry_run?: boolean | null
  /** One entry per file processed so far: the object key it got (or would get, in a dry run) — for a 'failed' one, `key` holds the reason. */
  log: { file: string; key: string; action: 'uploaded' | 'would-upload' | 'duplicate' | 'failed' }[]
}

// Same fields as S3ImageUploadPicker's own S3Config — kept separate here to
// avoid a component -> api.ts import for what's otherwise a thin wrapper
// over S3UploadRequest.
export interface S3UploadParams {
  /** Id of the saved remote (settings page) to upload to. */
  remoteId: string
  dryRun?: boolean
}

function _repoConfigToApi(r: PublishRepoConfig) {
  return {
    repo: r.repo,
    output_dir: r.outputDir,
    token: r.token,
    mirror_images: r.mirrorImages,
    output_mode: r.outputMode,
    repo_id: r.repoId,
    private: r.private,
    environment: r.environment,
    communities: r.communities,
    community_id: r.communityId,
    existing_deposition_id: r.existingDepositionId,
    existing_record_id: r.existingRecordId,
    fit_archive_size: r.fitArchiveSize,
    max_zip_file: r.maxZipFile,
    min_image_edge: r.minImageEdge,
    archive_url: r.archiveUrl,
    publishing_organization_key: r.publishingOrganizationKey,
    installation_key: r.installationKey,
    registry_language: r.registryLanguage,
    username: r.username,
    password: r.password,
    dataset_key: r.datasetKey,
  }
}
