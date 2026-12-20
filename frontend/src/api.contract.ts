/**
 * #60: what the backend answers is what the frontend expects. The OpenAPI of the backend (`openapi.json`) makes `api.generated.ts`; each line
 * here says that what a route answers can be used as what its function of `api.ts` says it returns. When a route changes what it answers, the
 * generated type changes, its line stops compiling (`npm run build`, and CI), and the hand-written type, or the route, is the one to fix.
 *
 * Not checked, as the backend says no more of them than what it found, and narrowing them could turn a list into a 500:
 * - `getSettings`, `saveSettings`: each section of the settings is a free record (`dict`).
 * - `listReports`, `getReport`, `listPublishSessions`: read from files, perhaps written by another version.
 * - `zenodoDepositions`, `b2shareRecords`, `gbifInstallations`, `gbifOrganizationDatasets`, `datapackageFields`: what a repository or a
 *   file of the product holds (`Any`).
 * - The keys named with `Without` in the lines below, and `location_id` of a deployment, for the same reasons.
 */
import type { api } from './api'
import type { components } from './api.generated'

type Schemas = components['schemas']

/**
 * What the backend sends of a schema. The routes answer with `response_model_exclude_unset`, so a key that is optional is left out when it has no
 * value and never sent as `null`: the `| null` the OpenAPI says of it is dropped here. A key that is required keeps its `null`.
 */
type Sent<T> = T extends (infer Item)[] ? Sent<Item>[]
  : T extends object ? { [K in keyof T]: unknown extends T[K] ? T[K] : undefined extends T[K] ? Sent<NonNullable<T[K]>> | undefined : Sent<T[K]> }
  : T

/** A type without some of its keys; unlike `Omit`, it keeps the index signature an answer with `extra="allow"` has. */
type Without<T, Keys extends string> = { [K in keyof T as K extends Keys ? never : K]: T[K] }

/** `Without` of a type, or of each item of a list. */
type Each<T, Keys extends string> = T extends (infer Item)[] ? Without<Item, Keys> : Without<T, Keys>

/** What a function of `api.ts` gives. */
type Of<Name extends keyof typeof api> = Awaited<ReturnType<(typeof api)[Name]>>

/** `true` when what the backend answers (`Backend`) can be used as what the frontend expects (`Frontend`). */
type Answers<Backend, Frontend> = [Sent<Backend>] extends [Frontend] ? true : false

/** Fails to compile unless every entry is `true`. */
type AllTrue<T extends Record<string, true>> = T

export type Contract = AllTrue<{
  checkVersion: Answers<Schemas['wildintel_publisher__entrypoints__api__api_schemas__VersionAnswer'], Of<'checkVersion'>>
  checkForUpdate: Answers<Schemas['VersionCheckAnswer'], Of<'checkForUpdate'>>
  publications: Answers<Without<Schemas['RecordAnswer'], 'product_type' | 'source' | 'changes' | 'versions'>[], Each<Of<'publications'>, 'product_type' | 'source' | 'changes' | 'versions'>[]>,
  addPublished: Answers<Without<Schemas['RecordAnswer'], 'product_type' | 'source' | 'changes' | 'versions'>, Each<Of<'addPublished'>, 'product_type' | 'source' | 'changes' | 'versions'>>,
  forgetPublication: Answers<Schemas['OkAnswer'], Of<'forgetPublication'>>
  applyPublicationChanges: Answers<Schemas['AppliedChangesAnswer'], Of<'applyPublicationChanges'>>
  comparePublication: Answers<Schemas['ComparisonAnswer'], Of<'comparePublication'>>
  readBackup: Answers<Schemas['BackupContentsAnswer'], Of<'readBackup'>>
  restoreBackup: Answers<Schemas['RestorationAnswer'], Of<'restoreBackup'>>
  openFlow: Answers<Without<Schemas['FlowAnswer'], 'targets' | 'comparison'>, Without<Of<'openFlow'>, 'targets' | 'comparison'>>,
  getFlow: Answers<Without<Schemas['FlowAnswer'], 'targets' | 'comparison'>, Without<Of<'getFlow'>, 'targets' | 'comparison'>>,
  confirmFlow: Answers<Schemas['TaskAnswer'], Of<'confirmFlow'>>
  cancelFlow: Answers<Schemas['OkAnswer'], Of<'cancelFlow'>>
  deleteReport: Answers<Schemas['DeletedReportAnswer'], Of<'deleteReport'>>
  setShowWelcome: Answers<Schemas['ShowWelcomeAnswer'], Of<'setShowWelcome'>>
  configs: Answers<Schemas['ConfigFileAnswer'][], Of<'configs'>>
  addConfig: Answers<Schemas['ConfigFileAnswer'][], Of<'addConfig'>>
  activateConfig: Answers<Schemas['ConfigFileAnswer'][], Of<'activateConfig'>>
  openConfigFolder: Answers<Schemas['OpenedConfigFolderAnswer'], Of<'openConfigFolder'>>
  clearLog: Answers<Schemas['DeletedLogAnswer'], Of<'clearLog'>>
  agoutiGetConfig: Answers<Schemas['AgoutiConfigAnswer'], Of<'agoutiGetConfig'>>
  agoutiProjects: Answers<Schemas['AgoutiProjectsAnswer'], Of<'agoutiProjects'>>
  agoutiStartDownload: Answers<Schemas['TaskAnswer'], Of<'agoutiStartDownload'>>
  agoutiDownloadStatus: Answers<Schemas['FetchStatusAnswer'], Of<'agoutiDownloadStatus'>>
  agoutiResumeDownload: Answers<Schemas['TaskAnswer'], Of<'agoutiResumeDownload'>>
  trapperGetConfig: Answers<Schemas['TrapperConfigAnswer'], Of<'trapperGetConfig'>>
  trapperTestConnection: Answers<Schemas['TrapperConnectionAnswer'], Of<'trapperTestConnection'>>
  trapperResearchProjects: Answers<Schemas['ResearchProjectsAnswer'], Of<'trapperResearchProjects'>>
  trapperClassificationProjects: Answers<Schemas['ClassificationProjectsAnswer'], Of<'trapperClassificationProjects'>>
  trapperDeployments: Answers<Without<Schemas['DeploymentAnswer'], 'location_id'>[], Each<Of<'trapperDeployments'>['results'], 'location_id'>[]>,
  trapperStartDownload: Answers<Schemas['TaskAnswer'], Of<'trapperStartDownload'>>
  trapperDownloadStatus: Answers<Schemas['FetchStatusAnswer'], Of<'trapperDownloadStatus'>>
  trapperResumeDownload: Answers<Schemas['TaskAnswer'], Of<'trapperResumeDownload'>>
  softwareCloneStart: Answers<Schemas['TaskAnswer'], Of<'softwareCloneStart'>>
  softwareCloneStatus: Answers<Schemas['FetchStatusAnswer'], Of<'softwareCloneStatus'>>
  softwareResumeClone: Answers<Schemas['TaskAnswer'], Of<'softwareResumeClone'>>
  camtrapdpFetchArchiveStart: Answers<Schemas['TaskAnswer'], Of<'camtrapdpFetchArchiveStart'>>
  camtrapdpFetchArchiveStatus: Answers<Schemas['FetchStatusAnswer'], Of<'camtrapdpFetchArchiveStatus'>>
  camtrapdpResumeFetchArchive: Answers<Schemas['TaskAnswer'], Of<'camtrapdpResumeFetchArchive'>>
  resolveLocalSource: Answers<Schemas['LocalSourceAnswer'], Of<'resolveLocalSource'>>
  generateProductMetadata: Answers<Schemas['MetadataAnswer'], Of<'generateProductMetadata'>>
  completeProductMetadata: Answers<Schemas['MetadataAnswer'], Of<'completeProductMetadata'>>
  updateDatapackageFields: Answers<Schemas['OkAnswer'], Of<'updateDatapackageFields'>>
  yoloStructureCheck: Answers<Schemas['StructureChecksAnswer'], Of<'yoloStructureCheck'>>
  yoloDeepChecks: Answers<Schemas['DeepChecksAnswer'], Of<'yoloDeepChecks'>>
  yoloResolveLocalSource: Answers<Schemas['LocalSourceAnswer'], Of<'yoloResolveLocalSource'>>
  modelResolveSource: Answers<Schemas['LocalSourceAnswer'], Of<'modelResolveSource'>>
  modelCard: Answers<Schemas['ModelCardAnswer'], Of<'modelCard'>>
  updateModelCard: Answers<Schemas['OkAnswer'], Of<'updateModelCard'>>
  galleryResolveSource: Answers<Schemas['LocalSourceAnswer'], Of<'galleryResolveSource'>>
  galleryCard: Answers<Schemas['GalleryCardAnswer'], Of<'galleryCard'>>
  updateGalleryCard: Answers<Schemas['OkAnswer'], Of<'updateGalleryCard'>>
  yoloDataYamlFields: Answers<Without<Schemas['DataYamlFieldsAnswer'], 'authors' | 'copyright_holders' | 'class_names'>, Each<Of<'yoloDataYamlFields'>, 'authors' | 'copyright_holders' | 'class_names'>>,
  updateYoloDataYaml: Answers<Schemas['OkAnswer'], Of<'updateYoloDataYaml'>>
  datapackageSummary: Answers<Schemas['MetadataSummaryAnswer'], Of<'datapackageSummary'>>
  organizations: Answers<Schemas['OrganizationAnswer'][], Of<'organizations'>>
  authors: Answers<Schemas['AuthorAnswer'][], Of<'authors'>>
  openFolder: Answers<Schemas['OkAnswer'], Of<'openFolder'>>
  fsPickDirectory: Answers<Schemas['PickDirectoryAnswer'], Of<'fsPickDirectory'>>
  fsPickZip: Answers<Schemas['PickDirectoryAnswer'], Of<'fsPickZip'>>
  fsBrowse: Answers<Schemas['BrowseAnswer'], Of<'fsBrowse'>>
  hfhGetConfig: Answers<Schemas['HFHConfigAnswer'], Of<'hfhGetConfig'>>
  hfhRepoExists: Answers<Schemas['HFHRepoExistsAnswer'], Of<'hfhRepoExists'>>
  previousVersion: Answers<Schemas['PreviousVersion'], Of<'previousVersion'>>
  hfhTestToken: Answers<Schemas['HFHTokenAnswer'], Of<'hfhTestToken'>>
  hfhStartPublish: Answers<Schemas['TaskAnswer'], Of<'hfhStartPublish'>>
  hfhPublishStatus: Answers<Schemas['TaskStatusAnswer'], Of<'hfhPublishStatus'>>
  zenodoGetConfig: Answers<Schemas['ZenodoConfigAnswer'], Of<'zenodoGetConfig'>>
  zenodoTestToken: Answers<Schemas['OkAnswer'], Of<'zenodoTestToken'>>
  zenodoStartPublish: Answers<Schemas['TaskAnswer'], Of<'zenodoStartPublish'>>
  zenodoPublishStatus: Answers<Schemas['TaskStatusAnswer'], Of<'zenodoPublishStatus'>>
  zenodoSyncDoi: Answers<Schemas['ZenodoSyncDoiAnswer'], Of<'zenodoSyncDoi'>>
  b2shareGetConfig: Answers<Schemas['B2ShareConfigAnswer'], Of<'b2shareGetConfig'>>
  b2shareTestToken: Answers<Schemas['OkAnswer'], Of<'b2shareTestToken'>>
  b2shareStartPublish: Answers<Schemas['TaskAnswer'], Of<'b2shareStartPublish'>>
  b2sharePublishStatus: Answers<Schemas['TaskStatusAnswer'], Of<'b2sharePublishStatus'>>
  b2shareSyncPid: Answers<Schemas['B2ShareSyncPidAnswer'], Of<'b2shareSyncPid'>>
  gbifGetConfig: Answers<Schemas['GBIFConfigAnswer'], Of<'gbifGetConfig'>>
  gbifTestCredentials: Answers<Schemas['OkAnswer'], Of<'gbifTestCredentials'>>
  gbifValidateArchive: Answers<Schemas['OkAnswer'], Of<'gbifValidateArchive'>>
  gbifSyncDoi: Answers<Schemas['GBIFSyncDoiAnswer'], Of<'gbifSyncDoi'>>
  s3GetConfig: Answers<Schemas['S3ConfigAnswer'], Of<'s3GetConfig'>>
  s3TestConnection: Answers<Schemas['S3ConnectionAnswer'], Of<'s3TestConnection'>>
  s3UploadStart: Answers<Schemas['TaskAnswer'], Of<'s3UploadStart'>>
  s3UploadStatus: Answers<Without<Schemas['S3UploadStatusAnswer'], 'log' | 'stage'>, Without<Of<'s3UploadStatus'>, 'log' | 'stage'>>,
  publishAllStart: Answers<Schemas['TaskAnswer'], Of<'publishAllStart'>>
  publishCancel: Answers<Schemas['PublicationStateAnswer'], Of<'publishCancel'>>
  openDirectory: Answers<Schemas['OpenDirectoryAnswer'], Of<'openDirectory'>>
  publishAllStatus: Answers<Schemas['PublishStatusAnswer'], Of<'publishAllStatus'>>
  resumePublishStart: Answers<Schemas['TaskAnswer'], Of<'resumePublishStart'>>
  discardPublishSession: Answers<Schemas['PublicationStateAnswer'], Of<'discardPublishSession'>>
}>
