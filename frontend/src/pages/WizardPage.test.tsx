import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import type { PreprocessingSession, PublicationRecord, PublishSessionSummary } from '../types'
import WizardPage from './WizardPage'

vi.mock('../api', () => ({
  api: {
    trapperGetConfig: vi.fn(),
    trapperTestConnection: vi.fn(),
    trapperResearchProjects: vi.fn(),
    trapperClassificationProjects: vi.fn(),
    trapperDeployments: vi.fn(),
    trapperStartDownload: vi.fn(),
    trapperDownloadStatus: vi.fn(),
    softwareCloneStart: vi.fn(),
    softwareCloneStatus: vi.fn(),
    camtrapdpFetchArchiveStart: vi.fn(),
    camtrapdpFetchArchiveStatus: vi.fn(),
    resolveLocalSource: vi.fn(),
    yoloResolveLocalSource: vi.fn(),
    yoloStructureCheck: vi.fn(),
    modelResolveSource: vi.fn(),
    softwareResolveSource: vi.fn(),
    modelCard: vi.fn(),
    updateModelCard: vi.fn(),
    galleryResolveSource: vi.fn(),
    fsPickDirectory: vi.fn(),
    sourceChecks: vi.fn(),
    runSourceChecks: vi.fn(),
    completeness: vi.fn(),
    galleryCard: vi.fn(),
    galleryCatalog: vi.fn(),
    updateGalleryCatalog: vi.fn(),
    updateGalleryCard: vi.fn(),
    yoloDeepChecks: vi.fn(),
    yoloRemoveGps: vi.fn(),
    reportUrl: (id: string, format: string) => `/api/reports/${id}/download?format=${format}`,
    yoloDataYamlFields: vi.fn(),
    updateYoloDataYaml: vi.fn(),
    previousVersion: vi.fn(),
    hfhRepoExists: vi.fn(),
    hfhDatasets: vi.fn(),
    zenodoDepositions: vi.fn(),
    generateProductMetadata: vi.fn(),
    completeProductMetadata: vi.fn(),
    datapackageFields: vi.fn(),
    updateDatapackageFields: vi.fn(),
    datapackageSummary: vi.fn(),
    organizations: vi.fn(),
    getSettings: vi.fn(),
    authors: vi.fn(),
    datapackageDownloadUrl: vi.fn((path: string) => `/api/camtrapdp/download?path=${path}`),
    openFolder: vi.fn(),
    fsBrowse: vi.fn(),
    hfhGetConfig: vi.fn(),
    hfhTestToken: vi.fn(),
    zenodoGetConfig: vi.fn(),
    zenodoTestToken: vi.fn(),
    zenodoSyncDoi: vi.fn(),
    b2shareGetConfig: vi.fn(),
    b2shareTestToken: vi.fn(),
    b2shareSyncPid: vi.fn(),
    gbifGetConfig: vi.fn(),
    gbifTestCredentials: vi.fn(),
    gbifValidateArchive: vi.fn(),
    gbifSyncDoi: vi.fn(),
    gbifInstallations: vi.fn(),
    gbifOrganizationDatasets: vi.fn(),
    s3GetConfig: vi.fn(),
    s3TestConnection: vi.fn(),
    s3UploadStart: vi.fn(),
    s3UploadStatus: vi.fn(),
    publishAllStart: vi.fn(),
    publishAllStatus: vi.fn(),
    publishCancel: vi.fn(),
    applyPublicationChanges: vi.fn(),
    comparePublication: vi.fn(),
    openDirectory: vi.fn(),
    listPublishSessions: vi.fn(),
    resumePublishStart: vi.fn(),
    discardPublishSession: vi.fn(),
  },
}))

const mockedApi = vi.mocked(api)

// Every run now starts the metadata step by asking whether this is a new
// dataset or a new version (see PublicationKindPicker) — the editor below
// it only shows up once answered. Camtrap DP's metadata step also asks
// (right above PublicationKindPicker) whether to upload images to a
// S3-compatible bucket first (see S3ImageUploadPicker) — absent for
// YOLO/software, so answering it here is a no-op there. Most tests don't
// care about it, so default to "No" wherever it's offered.
/** The metadata editor of an AI Dataset has four sections: shows one of them. */
async function openYoloSection(name: RegExp | string) {
  await userEvent.click(screen.getByRole('tab', { name: typeof name === 'string' ? new RegExp(name) : name }))
}

/** Goes to the last section of the editor, where Continue leaves the step. */
async function atTheEndOfTheYoloEditor() {
  await openYoloSection('Documentation')
  return screen.getByRole('button', { name: /^continue$/i })
}

async function answerNewDataset() {
  const noS3Radio = screen.queryByRole('radio', { name: /^no —/i })
  if (noS3Radio) await userEvent.click(noS3Radio)
  await userEvent.click(await screen.findByRole('radio', { name: /^new dataset/i }))
  await continueToReviewMetadata()
}

/** Camtrap DP and YOLO: once what is being published is answered, "Continue" opens the second step, the metadata. */
async function continueToReviewMetadata() {
  const next = screen.queryByRole('button', { name: 'Continue to review the metadata' })
  if (next) await userEvent.click(next)
}

beforeEach(() => {
  vi.clearAllMocks() // call history must not leak between tests (e.g. .not.toHaveBeenCalled() checks)
  mockedApi.trapperGetConfig.mockResolvedValue({ base_url: null, user_name: null, has_password: false })
  // Identity by default (workingDir === the typed path) so existing local-
  // source tests, written before the working-copy split, keep passing
  // unchanged — only a test that cares about the split overrides this.
  mockedApi.resolveLocalSource.mockImplementation(async (path: string) => (
    { status: 'valid' as const, workingDir: path, sourceDir: path, taskId: 'local-session', error: null }
  ))
  mockedApi.yoloStructureCheck.mockResolvedValue({
    ok: true,
    checks: [
      { check: 'data_yaml', label: 'data.yaml found and readable', ok: true, message: 'data.yaml found and valid YAML.' },
      { check: 'images', label: 'Images in the splits', ok: true, message: 'train: 2 · val: 1 images.' },
    ],
  })
  mockedApi.yoloDeepChecks.mockResolvedValue({
    report_id: '20261021-101500_validation_yolo',
    results: [{ check: 'image_labels', label: 'Every image has a label file', ok: true, message: 'All 3 images have a label file.', total: 0, failures: [], truncated: false, failure_message: 'No label file.' }],
  })
  mockedApi.yoloResolveLocalSource.mockImplementation(async (path: string) => (
    { status: 'valid' as const, workingDir: `${path}-working`, sourceDir: path, taskId: 'yolo-session', error: null }
  ))
  mockedApi.yoloDataYamlFields.mockResolvedValue({
    title: 'My YOLO', description: 'A local dataset.', version: '1.0', homepage: null,
    license: { id: 'MIT', name: 'MIT', url: '' }, authors: [{ name: 'Jane Doe', affiliation: '' }],
    publisher: null, copyright_holders: [],
    class_names: ['cat', 'dog'], split_image_counts: { train: 2, val: 1 }, warnings: [],
  })
  mockedApi.updateYoloDataYaml.mockResolvedValue({ ok: true })
  mockedApi.yoloRemoveGps.mockResolvedValue({ remove: false })
  mockedApi.hfhRepoExists.mockResolvedValue({ exists: false })
  mockedApi.generateProductMetadata.mockResolvedValue({ authors: [] })
  mockedApi.datapackageSummary.mockResolvedValue({ authors: [] })
  // The new metadata-editing step (step === 2) fetches these to pre-fill
  // its form as soon as the source resolves, and patches them back when
  // "Continue" is clicked — default to a no-op shape so tests that don't
  // care about this step's own fields aren't forced to mock it themselves.
  mockedApi.datapackageFields.mockResolvedValue({ name: null, title: null, description: null, version: null, homepage: null })
  mockedApi.updateDatapackageFields.mockResolvedValue({ ok: true })
  // Mirrors settings.toml's own PRODUCT.organizations default (see
  // wildintel_publisher.config.ProductSettings) — WizardPage defaults
  // dpPublisher/dpRightsHolder to organizationOptions[0]/[1] respectively,
  // so this order matters for tests that rely on those defaults.
  mockedApi.authors.mockResolvedValue([
    { name: 'Jane Doe', affiliation: 'Somewhere' },
    { name: 'Ana Lopez', affiliation: 'University of Huelva' },
  ])
  mockedApi.getSettings.mockResolvedValue({ PRODUCT: { yolo: { default_license: 'CC-BY-NC-4.0', acknowledgements_suffix: null } } } as never)
  mockedApi.organizations.mockResolvedValue([
    { title: 'Institute of Nature Conservation PAS', path: 'https://www.iop.krakow.pl/', email: null },
    { title: 'University of Huelva', path: 'https://www.uhu.es/', email: null },
    { title: 'University of South-Eastern Norway', path: 'https://www.usn.no/', email: null },
    { title: 'German Centre for Integrative Biodiversity Research', path: 'https://www.idiv.de/', email: null },
    { title: 'Spanish National Research Council', path: 'https://www.csic.es/', email: null },
    { title: 'Massachusetts Institute of Technology', path: 'https://www.mit.edu/', email: null },
    { title: 'Spanish Node of the Global Biodiversity Information Facility', path: 'https://www.gbif.es/', email: null },
  ])
  mockedApi.hfhGetConfig.mockResolvedValue({ username: null, output_dir: '/hfh/output', version: '1.0', timeout: 60, has_token: true })
  mockedApi.zenodoGetConfig.mockResolvedValue({
    environment: 'sandbox', communities: null, communities_by_environment: { sandbox: null, production: null }, output_dir: '/zenodo/output', version: '1.0', timeout: 60, has_token: true, has_token_by_environment: { sandbox: true, production: false },
  })
  mockedApi.b2shareGetConfig.mockResolvedValue({
    environment: 'sandbox', community_id: null, community_id_by_environment: { sandbox: 'uuid-1', production: null }, output_dir: '/b2share/output', version: '1.0', timeout: 60, has_token: true, has_token_by_environment: { sandbox: true, production: false },
  })
  mockedApi.gbifGetConfig.mockResolvedValue({
    environment: 'sandbox', publishing_organization_key: null, installation_key: null,
    keys_by_environment: {
      sandbox: { publishing_organization_key: 'org-1', installation_key: 'inst-1' },
      production: { publishing_organization_key: null, installation_key: null },
    },
    registry_language: 'eng', output_dir: '/gbif/output', has_credentials: true,
    has_credentials_by_environment: { sandbox: true, production: false },
  })
  mockedApi.gbifInstallations.mockResolvedValue([])
  mockedApi.sourceChecks.mockResolvedValue([])
})

afterEach(() => {
  vi.useRealTimers()
})

/** Chooses a folder with the button of the source step, as the system's window would give its path. */
async function pickFolder(path: string) {
  mockedApi.fsPickDirectory.mockResolvedValue({ path })
  await userEvent.click(await screen.findByRole('button', { name: 'Select folder' }))
}

/** Gives the address of a git repository as the source of a software application and goes on from it: the clone is polled every 1.5 s. */
async function readSoftware(address = 'https://github.com/user/repo.git') {
  await userEvent.type(await screen.findByLabelText('Import from a URL'), address)
  vi.useFakeTimers()
  fireEvent.click(screen.getByRole('button', { name: 'Import' }))
  await vi.advanceTimersByTimeAsync(2000)
  vi.useRealTimers()
  await screen.findByText(/Application read/)
  await userEvent.click(screen.getByRole('button', { name: 'Next' }))
}

/** Gives the address of a zip as the source of a Camtrap DP: it is fetched, and the fetch is polled every 1.5 s. */
async function importCamtrapDPAddress(address: string) {
  await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
  await userEvent.type(await screen.findByLabelText('Import from a URL'), address)
  vi.useFakeTimers()
  fireEvent.click(screen.getByRole('button', { name: 'Import' }))
  await vi.advanceTimersByTimeAsync(2000)
  vi.useRealTimers()
}

/** The three steps a YOLO dataset goes through before its metadata: the folder, the checks, and their results. */
async function passYoloFolderSteps(folder = '/data/yolo') {
  await pickFolder(folder)
  await userEvent.click(await screen.findByRole('button', { name: 'Continue to the checks' }))
  await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
  await userEvent.click(await screen.findByRole('button', { name: 'Continue to the metadata' }))
}

/** Picks a product on the first step and goes on: the cards only select, "Continue with …" moves to the next step. */
async function chooseProduct(name: RegExp) {
  await userEvent.click(screen.getByRole('radio', { name }))
  await userEvent.click(screen.getByRole('button', { name: /^continue with/i }))
}

describe('WizardPage', () => {
  it('shows the step indicator with the first step active', () => {
    render(<WizardPage />)

    expect(screen.getByText('Product Type')).toBeInTheDocument()
    expect(screen.getByText('Source')).toBeInTheDocument()
    expect(screen.getByText('Package')).toBeInTheDocument()
  })

  it('shows the six product type options, with Camtrap DP, AI Dataset, Software Application and AI Model enabled', () => {
    // EBV has no adapter of its own yet (see
    // WizardPage's PRODUCT_OPTIONS comment).
    render(<WizardPage />)

    expect(screen.getByRole('radio', { name: /camtrap dp/i })).toBeEnabled()
    expect(screen.getByRole('radio', { name: /ai dataset/i })).toBeEnabled()
    expect(screen.getByRole('radio', { name: /software application/i })).toBeEnabled()
    expect(screen.getByRole('radio', { name: /ai model/i })).toBeEnabled()
    // the ones still to come are not choices at all
    expect(screen.queryByRole('radio', { name: /ebv/i })).not.toBeInTheDocument()
    const soon = within(screen.getByRole('list', { name: /coming soon/i })).getAllByRole('listitem')
    expect(soon.map((li) => li.querySelector('strong')?.textContent)).toEqual(['EBV'])
  })

  it('goes to the source step when Camtrap DP is chosen and Continue is clicked', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)

    expect(screen.getByText('Where is it located?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /folder, zip or url/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /trapper instance/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /agouti project/i })).toBeEnabled()
    // A folder, a zip and the address of a zip are one source: there is no card of its own for the address.
    expect(screen.queryByRole('button', { name: /public url/i })).not.toBeInTheDocument()
  })

  it('offers only the products Settings left on', () => {
    render(<WizardPage products={['yolo', 'ai_model']} />)

    expect(screen.getByRole('radio', { name: /ai dataset/i })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /ai model/i })).toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: /camtrap dp/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: /software application/i })).not.toBeInTheDocument()
  })

  it('does not offer the sources Settings turned off', async () => {
    render(<WizardPage sources={{ trapper: false, agouti: true }} />)

    await chooseProduct(/camtrap dp/i)

    expect(screen.queryByRole('button', { name: /trapper instance/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /agouti project/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /folder, zip or url/i })).toBeEnabled()
  })

  it('only selects a product when its card is clicked: Continue stays disabled until one is chosen and then names it', async () => {
    render(<WizardPage />)

    expect(screen.getByRole('button', { name: /^continue$/i })).toBeDisabled()
    await userEvent.click(screen.getByRole('radio', { name: /ai dataset/i }))

    expect(screen.getByText('What do you want to publish?')).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /ai dataset/i })).toBeChecked()
    expect(screen.getByRole('button', { name: 'Continue with AI Dataset' })).toBeEnabled()
  })

  it('says where each available product comes from', () => {
    render(<WizardPage />)

    expect(screen.getByText('Source: TRAPPER')).toBeInTheDocument()
    expect(screen.getByText('Source: YOLO folder, zip or URL')).toBeInTheDocument()
    expect(screen.getByText('Source: Git repository, folder or zip')).toBeInTheDocument()
  })

  it('has a Back button on the first step only when there is somewhere to go back to', async () => {
    const onBack = vi.fn()
    const { unmount } = render(<WizardPage />)
    expect(screen.queryByRole('button', { name: /back/i })).not.toBeInTheDocument()
    unmount()

    render(<WizardPage onBack={onBack} />)
    await userEvent.click(screen.getByRole('button', { name: /back/i }))

    expect(onBack).toHaveBeenCalledOnce()
  })

  it('keeps the product chosen when coming back from the source step', async () => {
    render(<WizardPage />)

    await chooseProduct(/software application/i)
    await userEvent.click(screen.getByRole('button', { name: /back/i }))

    expect(screen.getByRole('radio', { name: /software application/i })).toBeChecked()
  })

  it('lets the user go back from the source step to the product type step', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /back/i }))

    expect(screen.getByText('What do you want to publish?')).toBeInTheDocument()
  })

  it('lets the user select a source option and highlights it', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)

    const trapperButton = screen.getByRole('button', { name: /trapper instance/i })
    await userEvent.click(trapperButton)

    expect(trapperButton.className).toContain('border-blue-500')
  })
})

async function selectTrapperDeployment(user: ReturnType<typeof userEvent.setup>) {
  mockedApi.trapperTestConnection.mockResolvedValue({ ok: true, research_projects_count: 1 })
  mockedApi.trapperResearchProjects.mockResolvedValue({ results: [{ pk: 1, name: 'Project A', acronym: 'PA' }] })
  mockedApi.trapperClassificationProjects.mockResolvedValue({ results: [{ pk: 10, name: 'Classif A', is_active: true }] })
  mockedApi.trapperDeployments.mockResolvedValue({
    results: [{ pk: 100, deployment_id: 'r0007-dona_0018', location_id: 'L1' }],
  })

  await chooseProduct(/camtrap dp/i)
  await user.click(screen.getByRole('button', { name: /trapper instance/i }))
  await user.type(screen.getByPlaceholderText('https://trapper.example.com'), 'https://trapper.example')
  await user.type(screen.getByLabelText('Username'), 'alice')
  await user.type(screen.getByLabelText('Password'), 'secret')
  await user.click(screen.getByRole('button', { name: /test connection/i }))
  await waitFor(() => expect(screen.getByLabelText('Research project')).toBeInTheDocument())
  await user.selectOptions(screen.getByLabelText('Research project'), '1')
  await waitFor(() => expect(screen.getByLabelText('Classification project')).toBeEnabled())
  await user.selectOptions(screen.getByLabelText('Classification project'), '10')
  await waitFor(() => expect(screen.getByLabelText('Deployment')).toBeEnabled())
  await user.selectOptions(screen.getByLabelText('Deployment'), '100')
}

describe('WizardPage download flow', () => {
  it('keeps Next disabled until a deployment is selected', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /trapper instance/i }))

    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()
  })

  it('starts the download and shows the resulting path once a deployment is selected', async () => {
    // Real timers for the connection-form flow (its own internal waitFor
    // polling needs them); fake timers only for WizardPage's own 2s poll
    // delay, so the test doesn't have to actually wait 2 real seconds.
    const user = userEvent.setup()
    render(<WizardPage />)

    await selectTrapperDeployment(user)
    expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled()

    mockedApi.trapperStartDownload.mockResolvedValue({ task_id: 'task-1' })
    mockedApi.trapperDownloadStatus.mockResolvedValue({
      status: 'done', path: '/home/user/Documents/wildintel-publisher/trapper', error: null,
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(screen.getByText('Package downloaded')).toBeInTheDocument())
    expect(screen.getByText('/home/user/Documents/wildintel-publisher/trapper')).toBeInTheDocument()
    expect(mockedApi.trapperStartDownload).toHaveBeenCalledWith(
      'https://trapper.example', 'alice', 'secret', 10, 'r0007-dona_0018', true,
    )
  })

  it('shows an error and stays on the source step if the download fails', async () => {
    const user = userEvent.setup()
    render(<WizardPage />)

    await selectTrapperDeployment(user)

    mockedApi.trapperStartDownload.mockResolvedValue({ task_id: 'task-2' })
    mockedApi.trapperDownloadStatus.mockResolvedValue({
      status: 'error', path: null, error: 'Trapper did not return a download URL.',
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await waitFor(() => expect(screen.getByText('Trapper did not return a download URL.')).toBeInTheDocument())
    expect(screen.getByText('Where is it located?')).toBeInTheDocument()
  })
})

describe('WizardPage local directory flow', () => {
  it('keeps Next disabled until the directory is read successfully', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))

    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()

    mockedApi.generateProductMetadata.mockResolvedValue({ title: 'My Camtrap DP', authors: [] })
    await pickFolder('/data/camtrapdp')

    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
  })

  it('shows the same result page as the Trapper flow once Next is clicked', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))

    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0', authors: [],
    })
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())

    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    expect(screen.getByText('Package ready')).toBeInTheDocument()
    expect(screen.getByText('/data/camtrapdp')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /open folder/i })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('A local package.')).toBeInTheDocument())
  })

  it('reuses the same session (never mints a second one) after Back then Next again', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    mockedApi.generateProductMetadata.mockResolvedValue({ title: 'My Camtrap DP', authors: [] })
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument())

    // The first Back is the one of "What are you publishing?", which leaves the metadata step.
    await userEvent.click(screen.getAllByRole('button', { name: /^back$/i })[0])
    // Re-mounts the source step with the path it already had, to be read again — this
    // must reuse the very first call's own session (taskId
    // 'local-session', from the default mock), never mint a fresh one.
    await userEvent.click(await screen.findByRole('button', { name: 'Read' }))
    await waitFor(() => expect(mockedApi.resolveLocalSource).toHaveBeenLastCalledWith('/data/camtrapdp', 'local-session'))

    const sessionTaskIdsUsed = mockedApi.resolveLocalSource.mock.calls.map((call) => call[1])
    expect(sessionTaskIdsUsed.filter((id) => id === undefined)).toHaveLength(1) // only the very first call ever mints one
  })

  it('asks the user to complete missing metadata before letting them proceed', async () => {
    render(<WizardPage />)

    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))

    mockedApi.generateProductMetadata.mockResolvedValue({ title: 'My Dataset', authors: [] })
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(screen.getByText('Some details are missing')).toBeInTheDocument())
    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()

    mockedApi.completeProductMetadata.mockResolvedValue({
      title: 'My Dataset', description: 'D', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    await userEvent.type(screen.getByLabelText('Description'), 'D')
    await userEvent.type(screen.getByLabelText('Version'), '1.0')
    await userEvent.type(screen.getByLabelText('License ID'), 'CC-BY-4.0')
    await userEvent.type(screen.getByLabelText('License name'), 'CC BY 4.0')
    await userEvent.type(screen.getByLabelText('Author 1 name'), 'Alice')
    await userEvent.click(screen.getByRole('button', { name: /continue/i }))

    await waitFor(() => expect(screen.queryByText('Some details are missing')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled()
  })
})

async function reachPublishStep() {
  mockedApi.generateProductMetadata.mockResolvedValue({
    title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
    license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
    authors: [{ name: 'Alice', affiliation: '' }],
  })

  await chooseProduct(/camtrap dp/i)
  await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
  await pickFolder('/data/camtrapdp')
  await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
  await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
  await answerNewDataset()

  await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument())
  await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

  await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeInTheDocument())
  await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
}

// Camtrap DP also supports Zenodo/B2SHARE now (see REPOS_BY_PRODUCT_TYPE),
// but several tests below still reach the publish step via a YOLO dataset
// instead, to keep GBIF (Camtrap DP-only, mandatory) out of the way when
// only the generic repo mechanics (config forms, ordering, DOI-primary
// choice) are under test, not anything Camtrap DP-specific.
async function reachPublishStepYolo() {
  mockedApi.generateProductMetadata.mockResolvedValue({
    title: 'My YOLO Dataset', description: 'A local dataset.', version: '1.0',
    license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
    authors: [{ name: 'Alice', affiliation: '' }],
  })

  await chooseProduct(/ai dataset/i)
  await passYoloFolderSteps()
  await answerNewDataset()

  await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument())
  await userEvent.click(await atTheEndOfTheYoloEditor())

  // An AI Dataset has no "Package" step: Continue goes straight to choosing the repositories.
  expect(await screen.findByText('Where do you want to publish it?')).toBeInTheDocument()
}

describe('WizardPage coordinate anonymization', () => {
  // These options moved from the source step to the new metadata step (see
  // WizardPage's step === 2) — reachable only once a source has actually
  // resolved, unlike before (when they showed as soon as a source type was
  // picked, on the same step as source selection).
  it('shows the anonymize-coordinates option in the metadata step', async () => {
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    expect(await screen.findByText('Anonymize deployment coordinates')).toBeInTheDocument()
  })

  it('does not show the anonymize-coordinates option in the metadata step for an AI Dataset', async () => {
    render(<WizardPage />)
    await chooseProduct(/ai dataset/i)
    await passYoloFolderSteps()
    await answerNewDataset()

    expect(await screen.findByLabelText('Title')).toHaveValue('My YOLO')
    expect(screen.queryByText('Anonymize deployment coordinates')).not.toBeInTheDocument()
  })

  it('does not show the decimal places field until the checkbox is checked', async () => {
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await screen.findByText('Anonymize deployment coordinates')

    expect(screen.queryByLabelText(/decimal places/i)).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('checkbox', { name: /anonymize deployment coordinates/i }))

    expect(screen.getByLabelText(/decimal places/i)).toBeInTheDocument()
  })

  it('sends the chosen anonymize-coordinates setting to generateProductMetadata when Continue is clicked', async () => {
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await screen.findByText('Anonymize deployment coordinates')

    await userEvent.click(screen.getByRole('checkbox', { name: /anonymize deployment coordinates/i }))
    const decimalsInput = screen.getByLabelText(/decimal places/i)
    await userEvent.clear(decimalsInput)
    await userEvent.type(decimalsInput, '1')

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(mockedApi.generateProductMetadata).toHaveBeenCalledWith(
      '/data/camtrapdp', 'camtrapdp', true, 1, false, 'localhost', 'local-session',
    ))
  })
})

describe('WizardPage YOLO metadata editor', () => {
  async function reachYoloMetadataStep() {
    render(<WizardPage />)
    await chooseProduct(/ai dataset/i)
    await passYoloFolderSteps()
    await answerNewDataset()
    await screen.findByLabelText('Title')
  }

  it('shows the editor in four sections: Back and Continue move between them, and the count of what is required follows', async () => {
    await reachYoloMetadataStep()
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual([
      expect.stringContaining('Overview & Core'), expect.stringContaining('Credits & Rights'),
      expect.stringContaining('Funding & Notes'), expect.stringContaining('Documentation'),
    ])
    expect(screen.getByRole('tab', { name: /Overview/ })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('status')).toHaveTextContent('5 of 5 required fields ready')
    // The section says which one it is, above its fields
    expect(screen.getByRole('tabpanel', { name: /Overview & Core/ })).toBeInTheDocument()

    // Moving between sections is never blocked, even with something missing
    await userEvent.clear(screen.getByLabelText('Title'))
    expect(screen.getByRole('status')).toHaveTextContent('4 of 5 required fields ready')
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
    expect(screen.getByRole('tab', { name: /Credits/ })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByLabelText('Author 1 given names')).toBeInTheDocument()
    // The cursor is in the first field of the section chosen
    expect(screen.getByLabelText('Author 1 given names')).toHaveFocus()
    await userEvent.click(within(screen.getByRole('status').parentElement!).getByRole('button', { name: /^back$/i }))
    expect(screen.getByRole('tab', { name: /Overview/ })).toHaveAttribute('aria-selected', 'true')

    // Only leaving the step is: in the last section Continue waits for what is required
    expect(await atTheEndOfTheYoloEditor()).toBeDisabled()
  })

  it('works on a session working copy, never on the typed directory', async () => {
    await reachYoloMetadataStep()
    expect(mockedApi.yoloResolveLocalSource).toHaveBeenCalledWith('/data/yolo', undefined)
    expect(mockedApi.yoloDataYamlFields).toHaveBeenCalledWith('/data/yolo-working')
  })

  it('shows the dataset facts and validation warnings', async () => {
    mockedApi.yoloDataYamlFields.mockResolvedValue({
      title: null, description: null, version: null, homepage: null, license: null, authors: [],
      publisher: null, copyright_holders: [],
      class_names: ['cat', 'dog'], split_image_counts: { train: 2, val: 1 },
      warnings: ['3 image(s) under /data/yolo/images have no label file'],
    })
    await reachYoloMetadataStep()
    expect(screen.getByText('Classes (2):')).toBeInTheDocument()
    expect(screen.getByText('cat')).toBeInTheDocument()
    expect(screen.getByText('dog')).toBeInTheDocument()
    expect(document.body).toHaveTextContent('2 Train · 1 Val')
    expect(screen.getByText(/have no label file/)).toBeInTheDocument()
  })

  it('proposes the default license of the settings when the dataset has none, and shows the text added to the acknowledgements', async () => {
    mockedApi.getSettings.mockResolvedValue({
      PRODUCT: { yolo: { default_license: 'CC-BY-4.0', acknowledgements_suffix: 'Funded by the Example project.' } },
    } as never)
    mockedApi.yoloDataYamlFields.mockResolvedValue({
      title: null, description: null, version: null, homepage: null, license: null, authors: [],
      publisher: null, copyright_holders: [], class_names: ['cat'], split_image_counts: { train: 1 }, warnings: [],
    })
    await reachYoloMetadataStep()

    expect(screen.getByLabelText('License')).toHaveValue('CC-BY-4.0')
    await openYoloSection('Funding')
    expect(screen.getByTestId('acknowledgements-suffix')).toHaveTextContent('Funded by the Example project.')
  })

  it('keeps the license of the dataset over the default of the settings', async () => {
    mockedApi.getSettings.mockResolvedValue({ PRODUCT: { yolo: { default_license: 'CC-BY-4.0' } } } as never)
    await reachYoloMetadataStep()

    expect(screen.getByLabelText('License')).toHaveValue('MIT')
  })

  it('suggests the saved authors in the given names field and fills in the affiliation of the one picked', async () => {
    await reachYoloMetadataStep()
    await openYoloSection('Credits')
    const name = screen.getByLabelText('Author 1 given names')
    await userEvent.clear(name)
    await userEvent.type(name, 'ana')

    // Jane Doe (already an author) is not offered; Ana Lopez matches what was typed
    expect(within(screen.getByRole('listbox')).getAllByRole('option').map((o) => o.textContent)).toEqual(['Ana LopezUniversity of Huelva'])
    await userEvent.click(screen.getByRole('option', { name: /Ana Lopez/ }))

    // A saved author has one name: it is kept as it is, and the editor asks to split it
    expect(name).toHaveValue('')
    expect(screen.getByText(/Saved as “Ana Lopez”/)).toBeInTheDocument()
    expect(screen.getByLabelText('Author 1 affiliation')).toHaveValue('University of Huelva')
  })

  it('lets the given names be anything, not only a saved author', async () => {
    await reachYoloMetadataStep()
    await openYoloSection('Credits')
    const name = screen.getByLabelText('Author 1 given names')
    await userEvent.clear(name)
    await userEvent.type(name, 'Someone New')

    expect(name).toHaveValue('Someone New')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('saves the edited metadata into the working copy before generating metadata.json', async () => {
    await reachYoloMetadataStep()
    const title = screen.getByLabelText('Title')
    await userEvent.clear(title)
    await userEvent.type(title, 'Edited title')
    await openYoloSection('Funding')
    await userEvent.type(screen.getByLabelText('Funding'), 'Also funded by Foo.')
    await openYoloSection('Credits')
    await userEvent.click(screen.getByRole('button', { name: /add author/i }))
    await userEvent.click(await atTheEndOfTheYoloEditor())

    await waitFor(() => expect(mockedApi.generateProductMetadata).toHaveBeenCalled())
    expect(mockedApi.updateYoloDataYaml).toHaveBeenCalledWith('/data/yolo-working', {
      title: 'Edited title', description: 'A local dataset.', version: '1.0', homepage: '', keywords: [],
      funding: 'Also funded by Foo.', acknowledgements: '',
      // data.yaml's bare "MIT" completed with its canonical name/URL
      license: { id: 'MIT', name: 'MIT License', url: 'https://opensource.org/licenses/MIT' },
      authors: [{ name: 'Jane Doe', affiliation: '' }],  // the blank added row is dropped
      // data.yaml had neither — defaults to organizations[0]/[1], same as Camtrap DP
      publisher: { name: 'Institute of Nature Conservation PAS', website: 'https://www.iop.krakow.pl/' },
      copyright_holders: ['University of Huelva'],
      // the optional documentation sections travel back too, empty: saving without them would remove them from data.yaml
      acquisition: null, annotation: null, inclusion_criteria: '', preprocessing: '', limitations: '', intended_use: '', personal_data: '', known_biases: '', split_method: '',
      usage: null, related_publications: [], contact: null, language: '', grants: [],
    }, 'yolo-session')
    expect(mockedApi.updateYoloDataYaml.mock.invocationCallOrder[0])
      .toBeLessThan(mockedApi.generateProductMetadata.mock.invocationCallOrder.at(-1)!)
  })

  it('suggests the configured organizations for the publisher and rights holder', async () => {
    await reachYoloMetadataStep()
    await openYoloSection('Credits')
    for (const [label, text] of [['Publisher', 'Spanish National'], ['Rights holder', 'Massachusetts']]) {
      const field = screen.getByRole('combobox', { name: label })
      await userEvent.clear(field)
      await userEvent.type(field, text)
      await userEvent.click(screen.getByRole('option', { name: new RegExp(text) }))
    }
    await userEvent.click(await atTheEndOfTheYoloEditor())

    await waitFor(() => expect(mockedApi.updateYoloDataYaml).toHaveBeenCalled())
    const saved = mockedApi.updateYoloDataYaml.mock.calls[0][1]
    expect(saved.publisher).toEqual({ name: 'Spanish National Research Council', website: 'https://www.csic.es/' })
    expect(saved.copyright_holders).toEqual(['Massachusetts Institute of Technology'])
  })

  it('keeps any publisher and rights holder from data.yaml, even one that is not a configured organization', async () => {
    mockedApi.yoloDataYamlFields.mockResolvedValue({
      title: 'My YOLO', description: null, version: '1.0', homepage: null, license: null, authors: [],
      publisher: { name: 'University of South-Eastern Norway' }, copyright_holders: ['Some Unknown Lab'],
      class_names: ['cat'], split_image_counts: { train: 1, val: 1 }, warnings: [],
    })
    await reachYoloMetadataStep()
    await openYoloSection('Credits')

    expect(screen.getByRole('combobox', { name: 'Publisher' })).toHaveValue('University of South-Eastern Norway')
    expect(screen.getByRole('combobox', { name: 'Rights holder' })).toHaveValue('Some Unknown Lab')
  })

  it('defaults the license to CC-BY-NC-4.0 when data.yaml has none', async () => {
    mockedApi.yoloDataYamlFields.mockResolvedValue({
      title: 'My YOLO', description: null, version: '1.0', homepage: null, license: null, authors: [],
      publisher: null, copyright_holders: [],
      class_names: ['cat'], split_image_counts: { train: 1, val: 1 }, warnings: [],
    })
    await reachYoloMetadataStep()

    expect(screen.getByLabelText('License')).toHaveValue('CC-BY-NC-4.0')
    expect(screen.getByRole('link', { name: /Read terms/ })).toHaveAttribute('href', 'https://creativecommons.org/licenses/by-nc/4.0/')
    expect(screen.queryByLabelText('License ID')).not.toBeInTheDocument()
  })

  it('fills in the whole license from the dropdown, and shows free-text fields for Other', async () => {
    await reachYoloMetadataStep()
    await userEvent.selectOptions(screen.getByLabelText('License'), 'CC0-1.0')
    await userEvent.click(await atTheEndOfTheYoloEditor())
    await waitFor(() => expect(mockedApi.updateYoloDataYaml).toHaveBeenCalled())
    expect(mockedApi.updateYoloDataYaml.mock.calls[0][1].license).toEqual({
      id: 'CC0-1.0', name: 'Creative Commons Zero v1.0 Universal', url: 'https://creativecommons.org/publicdomain/zero/1.0/',
    })
  })

  it('requires an id or name for a license typed in by hand', async () => {
    await reachYoloMetadataStep()
    await userEvent.selectOptions(screen.getByLabelText('License'), 'Other…')

    expect(screen.getByLabelText('License ID')).toHaveValue('')
    expect(await atTheEndOfTheYoloEditor()).toBeDisabled()
    await openYoloSection('Overview')
    await userEvent.type(screen.getByLabelText('License name'), 'My Own Terms')
    expect(await atTheEndOfTheYoloEditor()).toBeEnabled()
  })

  it('keeps an unrecognized license from data.yaml under Other', async () => {
    mockedApi.yoloDataYamlFields.mockResolvedValue({
      title: 'My YOLO', description: null, version: '1.0', homepage: null,
      license: { id: 'LicenseRef-Custom', name: 'Custom', url: '' }, authors: [],
      publisher: null, copyright_holders: [],
      class_names: ['cat'], split_image_counts: { train: 1, val: 1 }, warnings: [],
    })
    await reachYoloMetadataStep()

    expect(screen.getByLabelText('License')).toHaveValue('__other__')
    expect(screen.getByLabelText('License ID')).toHaveValue('LicenseRef-Custom')
  })

  it('writes the name of an author from its given and family names, and asks for both', async () => {
    await reachYoloMetadataStep()
    await openYoloSection('Credits')
    await userEvent.click(screen.getByRole('button', { name: /add author/i }))
    await userEvent.type(screen.getByLabelText('Author 2 given names'), 'Ana María')
    expect(screen.getByText('Every author needs both its given names and its family names.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Author 2 family names'), 'López Pérez')
    await userEvent.click(await atTheEndOfTheYoloEditor())

    await waitFor(() => expect(mockedApi.updateYoloDataYaml).toHaveBeenCalled())
    expect(mockedApi.updateYoloDataYaml.mock.calls[0][1].authors[1])
      .toEqual({ name: 'Ana María López Pérez', given_names: 'Ana María', family_names: 'López Pérez', affiliation: '' })
  })

  it('disables Continue while an author has an affiliation but no name', async () => {
    await reachYoloMetadataStep()
    await openYoloSection('Credits')
    await userEvent.click(screen.getByRole('button', { name: /add author/i }))
    await userEvent.type(screen.getByLabelText('Author 2 affiliation'), 'Somewhere')
    expect(screen.getByText('Every author needs both its given names and its family names.')).toBeInTheDocument()
    expect(await atTheEndOfTheYoloEditor()).toBeDisabled()
  })
})

const PREVIOUS_V3 = {
  title: 'My YOLO', version: '3.0', warnings: [],
  hfh: { repo_id: 'alice/my-yolo', url: 'https://huggingface.co/datasets/alice/my-yolo', version: '3.0' },
  zenodo: { record_id: '609082', environment: 'sandbox' as const, url: 'https://sandbox.zenodo.org/records/609082', doi: '10.5072/zenodo.609082', version: '3.0' },
  b2share: null, gbif: null,
}

describe('WizardPage new dataset vs. new version', () => {
  async function reachMetadataStepYolo() {
    render(<WizardPage />)
    await chooseProduct(/ai dataset/i)
    await passYoloFolderSteps()
  }

  async function chooseNewVersion() {
    await userEvent.click(await screen.findByRole('radio', { name: /^new version of an existing dataset/i }))
    await userEvent.click(screen.getByRole('button', { name: 'Continue to find the previous publication' }))
  }

  async function findPreviousVersion({ proceed = true } = {}) {
    await chooseNewVersion()
    await userEvent.type(screen.getByLabelText('Previous version identifier'), 'alice/my-yolo')
    await userEvent.click(screen.getByRole('button', { name: 'Find previous publication' }))
    if (!proceed) return
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeEnabled())
    await continueToReviewMetadata()
  }

  it('shows what was chosen so far above the heading of the metadata step', async () => {
    await reachMetadataStepYolo()

    const chips = within(await screen.findByRole('group', { name: 'Chosen so far' }))
    expect(chips.getByText('AI Dataset')).toBeInTheDocument()
    expect(chips.getByText('3 images')).toBeInTheDocument()
    expect(chips.getByText('2 classes')).toBeInTheDocument()
  })

  it('has no Package step for an AI Dataset: Continue goes on to choosing the repositories, which start with a summary', async () => {
    await reachMetadataStepYolo()
    await answerNewDataset()
    expect(screen.queryByText('Package')).not.toBeInTheDocument()  // not in the step bar either

    await screen.findByLabelText('Title')
    await userEvent.click(await atTheEndOfTheYoloEditor())

    expect(await screen.findByText('Where do you want to publish it?')).toBeInTheDocument()
    const chips = within(screen.getByRole('group', { name: 'Chosen so far' }))
    expect(chips.getByText('My YOLO')).toBeInTheDocument()
    expect(chips.getByText('Version 1.0')).toBeInTheDocument()
    // Back returns to the metadata, not to a step that is not there
    await userEvent.click(screen.getByRole('button', { name: /^back$/i }))
    expect(await screen.findByRole('tab', { name: /Overview/ })).toBeInTheDocument()
  })

  it('needs a title and a description to continue', async () => {
    await reachMetadataStepYolo()
    await answerNewDataset()
    await screen.findByLabelText('Title')
    expect(await atTheEndOfTheYoloEditor()).toBeEnabled()

    await openYoloSection('Overview')
    await userEvent.clear(screen.getByLabelText('Description'))
    expect(await atTheEndOfTheYoloEditor()).toBeDisabled()
  })

  it('asks the question before showing the editor', async () => {
    await reachMetadataStepYolo()

    expect(await screen.findByText('What are you publishing?')).toBeInTheDocument()
    expect(screen.queryByLabelText('Title')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeDisabled()

    await answerNewDataset()
    expect(await screen.findByLabelText('Title')).toBeInTheDocument()
  })

  it('shows the metadata step as two steps: locked until the first is answered, then done with a summary', async () => {
    await reachMetadataStepYolo()

    expect(screen.getByRole('img', { name: 'Locked' })).toBeInTheDocument()  // "Review metadata" waits for the first step
    await answerNewDataset()

    expect(screen.queryByRole('img', { name: 'Locked' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit What are you publishing?' })).toBeInTheDocument()
    expect(screen.getByText('A new dataset')).toBeInTheDocument()  // the summary of the done step
  })

  it('adds a step to find the previous publication for a new version, and shows what was found', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)
    await reachMetadataStepYolo()

    await chooseNewVersion()
    expect(screen.getByText('Find the previous publication')).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'Hugging Face Hub' })).toBeChecked()
    expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeDisabled()  // nothing found yet

    await userEvent.type(screen.getByLabelText('Previous version identifier'), 'alice/my-yolo')
    await userEvent.click(screen.getByRole('button', { name: 'Find previous publication' }))

    expect(await screen.findByText('Previous publication found')).toBeInTheDocument()
    expect(screen.getAllByText('Found').length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeEnabled()
    // "Review metadata" is the third step now, still locked until this one is done
    expect(screen.getByRole('img', { name: 'Locked' })).toBeInTheDocument()
  })

  it('finds the previous version from one identifier, and suggests the next version number', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)
    await reachMetadataStepYolo()
    await findPreviousVersion()

    expect(mockedApi.previousVersion).toHaveBeenCalledWith('hfh', 'alice/my-yolo')
    expect(await screen.findByText(/609082/)).toBeInTheDocument()
    expect(screen.getByText(/last published version:/i)).toBeInTheDocument()
    // data.yaml said 1.0 — older than the last published 3.0, so bumped
    expect(await screen.findByLabelText('Version')).toHaveValue('4.0')
    expect(screen.getByRole('button', { name: /^continue$/i })).toBeEnabled()
  })

  it('warns, under the previous publication found, when the title looks nothing like its title', async () => {
    mockedApi.previousVersion.mockResolvedValue({ ...PREVIOUS_V3, title: 'Iberian lynx census' })
    await reachMetadataStepYolo()
    await findPreviousVersion({ proceed: false })

    const notice = await screen.findByText(/looks nothing like the previous publication/i)
    expect(notice).toHaveTextContent('Iberian lynx census')
  })

  it('does not warn when the title is the previous one\'s', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)  // "My YOLO", like data.yaml's
    await reachMetadataStepYolo()
    await findPreviousVersion({ proceed: false })

    await screen.findByText('Previous publication found')
    expect(screen.queryByText(/looks nothing like the previous publication/i)).not.toBeInTheDocument()
  })

  it('lists what was already published to the chosen repository, and looks up the one picked', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)
    mockedApi.zenodoDepositions.mockResolvedValue([
      { id: '609036', title: 'My YOLO' }, { id: '700001', title: 'Something else' },
    ])
    await reachMetadataStepYolo()
    await chooseNewVersion()
    await userEvent.click(screen.getByRole('radio', { name: 'Zenodo' }))
    await waitFor(() => expect(screen.getByLabelText('Previous version environment')).toHaveValue('sandbox'))

    await userEvent.click(screen.getByRole('button', { name: /list what i published here/i }))
    // every listed item also links to its own page, in a new tab
    expect(await screen.findByRole('link', { name: /open something else in a new tab/i }))
      .toHaveAttribute('href', 'https://sandbox.zenodo.org/records/700001')
    await userEvent.click(await screen.findByText('My YOLO'))

    expect(mockedApi.zenodoDepositions).toHaveBeenCalledWith('sandbox', '')
    expect(mockedApi.previousVersion).toHaveBeenCalledWith('zenodo', 'https://sandbox.zenodo.org/records/609036')
    expect(await screen.findByText(/609082/)).toBeInTheDocument()
  })

  it('filters the published list as the user types', async () => {
    mockedApi.hfhDatasets.mockResolvedValue([
      { id: 'alice/my-yolo', title: 'My YOLO', version: '3.0' },
      { id: 'alice/camtrap', title: 'Camera traps', version: '1.0' },
      { id: 'wildintel/other', title: 'Other thing', version: null },
    ])
    await reachMetadataStepYolo()
    await chooseNewVersion()
    await userEvent.click(screen.getByRole('button', { name: /list what i published here/i }))
    expect(await screen.findByText('3 found')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Filter published datasets'), 'cam')
    expect(screen.getByText('Camera traps')).toBeInTheDocument()
    expect(screen.queryByText('My YOLO')).not.toBeInTheDocument()
    expect(screen.getByText('1 of 3')).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Filter published datasets'))
    await userEvent.type(screen.getByLabelText('Filter published datasets'), 'zzz')
    expect(screen.getByText(/nothing matches/i)).toBeInTheDocument()
  })

  it('sorts the published list newest first by default, or by title', async () => {
    mockedApi.hfhDatasets.mockResolvedValue([
      { id: 'alice/b', title: 'Bravo', version: '1.0', published: '2026-01-10' },
      { id: 'alice/a', title: 'alpha', version: '1.0', published: '2026-09-25' },
      { id: 'alice/c', title: 'Charlie', version: '1.0', published: null },
    ])
    await reachMetadataStepYolo()
    await chooseNewVersion()
    await userEvent.click(screen.getByRole('button', { name: /list what i published here/i }))
    await screen.findByText('3 found')

    const titles = () => screen.getAllByRole('link', { name: /^open .* in a new tab$/i })
      .map((a) => a.getAttribute('aria-label')!.replace(/^Open | in a new tab$/g, ''))
    expect(titles()).toEqual(['alpha', 'Bravo', 'Charlie'])  // newest first, undated last
    expect(screen.getByText(/published 2026-09-25/)).toBeInTheDocument()

    await userEvent.selectOptions(screen.getByLabelText('Sort published datasets'), 'title')
    expect(titles()).toEqual(['alpha', 'Bravo', 'Charlie'])

    mockedApi.hfhDatasets.mockResolvedValue([
      { id: 'alice/z', title: 'Zulu', version: '1.0', published: '2026-09-25' },
      { id: 'alice/a', title: 'Alpha', version: '1.0', published: '2026-01-01' },
    ])
    await userEvent.selectOptions(screen.getByLabelText('Sort published datasets'), 'published')
    await userEvent.click(screen.getByRole('button', { name: /list what i published here/i }))
    await screen.findByText('2 found')
    expect(titles()).toEqual(['Zulu', 'Alpha'])
    await userEvent.selectOptions(screen.getByLabelText('Sort published datasets'), 'title')
    expect(titles()).toEqual(['Alpha', 'Zulu'])
  })

  it('lists the Hugging Face Hub datasets of the saved token', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)
    mockedApi.hfhDatasets.mockResolvedValue([{ id: 'alice/my-yolo', title: 'My YOLO', version: '3.0' }])
    await reachMetadataStepYolo()
    await chooseNewVersion()

    expect(screen.queryByLabelText('Previous version environment')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /list what i published here/i }))
    // Same two-line shape as every other repository: title, then id · version
    const item = await screen.findByRole('button', { name: /my yolo.*alice\/my-yolo.*version.*3\.0/i })
    expect(screen.getByRole('link', { name: /open my yolo in a new tab/i }))
      .toHaveAttribute('href', 'https://huggingface.co/datasets/alice/my-yolo')
    await userEvent.click(item)

    expect(mockedApi.previousVersion).toHaveBeenCalledWith('hfh', 'alice/my-yolo')
  })

  it('blocks a version that is not newer than the last published one', async () => {
    mockedApi.previousVersion.mockResolvedValue(PREVIOUS_V3)
    await reachMetadataStepYolo()
    await findPreviousVersion()
    const version = await screen.findByLabelText('Version')
    await userEvent.clear(version)
    await userEvent.type(version, '3.0')

    expect(screen.getByText(/the last published version is 3\.0/i)).toBeInTheDocument()
    expect(await atTheEndOfTheYoloEditor()).toBeDisabled()
  })

  it('shows the lookup error and keeps the editor hidden', async () => {
    mockedApi.previousVersion.mockRejectedValue(new Error("Could not read 'alice/my-yolo': not found"))
    await reachMetadataStepYolo()
    await findPreviousVersion({ proceed: false })

    expect(await screen.findByText(/could not read 'alice\/my-yolo'/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeDisabled()
    expect(screen.queryByLabelText('Title')).not.toBeInTheDocument()
  })
})

describe('WizardPage contributors editor', () => {
  it('always shows the fixed publisher and rights holder rows, even with no other contributors', async () => {
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await screen.findByText('Contributors')
    // Both default to organizationOptions[0]/[1] respectively (see the
    // mocked organizations list in beforeEach) — nothing else to
    // identify a specific contributor by, so no generic per-contributor
    // row is shown.
    expect(screen.getByLabelText('Publisher')).toHaveValue('Institute of Nature Conservation PAS')
    expect(screen.getByLabelText('Rights holder')).toHaveValue('University of Huelva')
    expect(screen.queryByText('Unnamed contributor')).not.toBeInTheDocument()
  })

  it('never sends a null "email" for an organization that has none configured (Camtrap DP schema rejects it)', async () => {
    // Regression test: organizationContributor used to always include an
    // "email" key, defaulting to `null` for any organization without one
    // configured — which is every default entry now that WildINTEL isn't
    // one of them. frictionless then rejected the whole package with
    // "None is not of type 'string' at property 'contributors/0/email'".
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await screen.findByText('Contributors')

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    const call = mockedApi.updateDatapackageFields.mock.calls[0]
    const publisherContributor = call[1].contributors?.[0]
    expect(publisherContributor).not.toHaveProperty('email')
  })

  it('lets the user pick a different publisher, from the same configured organization list as rights holder', async () => {
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await screen.findByText('Contributors')

    // Both dropdowns draw from the exact same configured list.
    const publisherOptionTitles = Array.from(screen.getByLabelText('Publisher').querySelectorAll('option')).map((o) => o.textContent)
    const rightsHolderOptionTitles = Array.from(screen.getByLabelText('Rights holder').querySelectorAll('option')).map((o) => o.textContent)
    expect(publisherOptionTitles).toEqual(rightsHolderOptionTitles)
    expect(publisherOptionTitles).toContain('University of Huelva')

    await userEvent.selectOptions(screen.getByLabelText('Publisher'), 'University of Huelva')
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(mockedApi.updateDatapackageFields).toHaveBeenCalledWith('/data/camtrapdp', expect.objectContaining({
      // No "email" key at all — Camtrap DP's own schema rejects `null`
      // there, and this organization has none configured (see
      // organizationContributor's own docstring).
      contributors: expect.arrayContaining([
        { title: 'University of Huelva', path: 'https://www.uhu.es/', role: 'publisher' },
      ]),
    }), 'local-session'))
  })

  it('lets the user change only a contributor\'s role, and sends the full array back untouched otherwise', async () => {
    mockedApi.datapackageFields.mockResolvedValue({
      name: null, title: null, description: null, version: null, homepage: null,
      contributors: [
        { title: 'Alice', email: 'alice@example.org', organization: 'Test Org', role: 'principalInvestigator' },
        { title: 'Bob', role: 'contributor' },
      ],
    })
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await screen.findByText('Alice')
    expect(screen.getByText('Bob')).toBeInTheDocument()
    expect(screen.getByText('alice@example.org · Test Org')).toBeInTheDocument()

    await userEvent.selectOptions(screen.getByLabelText('Role for Alice'), 'contact')

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(mockedApi.updateDatapackageFields).toHaveBeenCalledWith('/data/camtrapdp', expect.objectContaining({
      contributors: [
        { title: 'Institute of Nature Conservation PAS', path: 'https://www.iop.krakow.pl/', role: 'publisher' },
        { title: 'University of Huelva', path: 'https://www.uhu.es/', role: 'rightsHolder' },
        { title: 'Alice', email: 'alice@example.org', organization: 'Test Org', role: 'contact' },
        { title: 'Bob', role: 'contributor' },
      ],
    }), 'local-session'))
  })

  it('asks for the given and the family names of an author, and sends them with the contributor', async () => {
    mockedApi.datapackageFields.mockResolvedValue({
      name: null, title: null, description: null, version: null, homepage: null,
      contributors: [
        { title: 'Alice', role: 'contact' },
        { title: 'Bob Roe', role: 'contributor' },
      ],
    })
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Bob Roe', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await screen.findByText('Bob Roe')
    expect(screen.queryByLabelText('Given names of Alice')).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Given names of Bob Roe'), 'Bob')
    expect(screen.getByRole('alert')).toHaveTextContent(/Both are needed/)
    await userEvent.type(screen.getByLabelText('Family names of Bob Roe'), 'Roe')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(mockedApi.updateDatapackageFields).toHaveBeenCalledWith('/data/camtrapdp', expect.objectContaining({
      contributors: expect.arrayContaining([
        { title: 'Alice', role: 'contact' },
        { title: 'Bob Roe', role: 'contributor', givenName: 'Bob', familyName: 'Roe' },
      ]),
    }), 'local-session'))
  })

  it('demotes any other publisher/rightsHolder from the source, and pre-selects a matching known rights holder', async () => {
    mockedApi.datapackageFields.mockResolvedValue({
      name: null, title: null, description: null, version: null, homepage: null,
      contributors: [
        { title: 'Someone Else', role: 'publisher' },
        { title: 'University of Huelva', role: 'rightsHolder' },
        { title: 'Alice', role: 'principalInvestigator' },
      ],
    })
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await screen.findByText('Alice')
    // "Someone Else" (the source's own "publisher") is gone from the
    // generic list — publisher is always one of organizationOptions.
    expect(screen.queryByText('Someone Else')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Rights holder')).toHaveValue('University of Huelva')
    // Warned about the publisher swap (a real change) but not about rights
    // holder (it already matched a known institution — nothing to warn).
    expect(screen.getByText(/"Someone Else" was listed as publisher/)).toBeInTheDocument()
    expect(screen.queryByText(/was listed as rights holder/)).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(mockedApi.updateDatapackageFields).toHaveBeenCalledWith('/data/camtrapdp', expect.objectContaining({
      contributors: [
        { title: 'Institute of Nature Conservation PAS', path: 'https://www.iop.krakow.pl/', role: 'publisher' },
        { title: 'University of Huelva', path: 'https://www.uhu.es/', role: 'rightsHolder' },
        { title: 'Alice', role: 'principalInvestigator' },
      ],
    }), 'local-session'))
  })

  it('warns when the source\'s rights holder is not one of the selectable institutions', async () => {
    mockedApi.datapackageFields.mockResolvedValue({
      name: null, title: null, description: null, version: null, homepage: null,
      contributors: [{ title: 'Some Other University', role: 'rightsHolder' }],
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await screen.findByText(/was listed as rights holder/)
    expect(screen.getByText(/"Some Other University" was listed as rights holder/)).toBeInTheDocument()
    // Falls back to organizationOptions[1] (the rightsHolder default —
    // see WizardPage's own docstring for the [0]=publisher/[1]=rightsHolder
    // convention), since nothing matched.
    expect(screen.getByLabelText('Rights holder')).toHaveValue('University of Huelva')
  })
})

describe('WizardPage Camtrap DP archive flow', () => {
  it('fetches the archive and shows the resulting path', async () => {
    mockedApi.camtrapdpFetchArchiveStart.mockResolvedValue({ task_id: 'fetch-task-1' })
    mockedApi.camtrapdpFetchArchiveStatus.mockResolvedValue({
      status: 'done', path: '/home/user/Documents/wildintel-publisher/camtrapdp-archive/camtrapdp-remote', error: null,
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await importCamtrapDPAddress('https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip')

    await screen.findByText(/Package read/)
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(screen.getByText('Package ready')).toBeInTheDocument())
    expect(screen.getByText('/home/user/Documents/wildintel-publisher/camtrapdp-archive/camtrapdp-remote')).toBeInTheDocument()
    expect(mockedApi.camtrapdpFetchArchiveStart).toHaveBeenCalledWith(
      'https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip',
    )
    expect(mockedApi.resolveLocalSource).not.toHaveBeenCalled() // an address is fetched, not copied
  })

  it('says so when a fetch ends without a folder, instead of asking for ever', async () => {
    mockedApi.camtrapdpFetchArchiveStart.mockResolvedValue({ task_id: 'fetch-task-5' })
    mockedApi.camtrapdpFetchArchiveStatus.mockResolvedValue({ status: 'done', path: null, error: null })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await importCamtrapDPAddress('https://example.org/camtrapdp.zip')

    expect(await screen.findByText('The fetch failed.')).toBeInTheDocument()
    expect(mockedApi.camtrapdpFetchArchiveStatus).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()
  })

  it('shows the address again after going back, and keeps it for GBIF when it is read again', async () => {
    const address = 'https://example.org/camtrapdp-remote.zip'
    mockedApi.camtrapdpFetchArchiveStart.mockResolvedValue({ task_id: 'fetch-task-4' })
    mockedApi.camtrapdpFetchArchiveStatus.mockResolvedValue({ status: 'done', path: '/home/user/wildintel-publisher/camtrapdp-archive/camtrapdp-remote', error: null })
    mockedApi.generateProductMetadata.mockResolvedValue({ title: 'My Camtrap DP', description: 'A remote package.', version: '1.0', authors: [{ name: 'Alice', affiliation: '' }] })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await importCamtrapDPAddress(address)
    await screen.findByText(/Package read/)
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await answerNewDataset()

    await userEvent.click(screen.getAllByRole('button', { name: /^back$/i })[0])
    // What the box shows is what was given, not the folder the zip was extracted in.
    expect(await screen.findByLabelText('Import from a URL')).toHaveValue(address)
    mockedApi.camtrapdpFetchArchiveStart.mockClear()
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: 'Read' }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()
    await screen.findByText(/Package read/)
    // It was fetched again as an address, and not read as a folder of this computer.
    expect(mockedApi.camtrapdpFetchArchiveStart).toHaveBeenCalledWith(address)
    expect(mockedApi.resolveLocalSource).not.toHaveBeenCalled()
  })

  it('shows an error and stays on the source step if the fetch fails', async () => {
    mockedApi.camtrapdpFetchArchiveStart.mockResolvedValue({ task_id: 'fetch-task-2' })
    mockedApi.camtrapdpFetchArchiveStatus.mockResolvedValue({
      status: 'error', path: null, error: 'https://example.org/datapackage.json is not a valid zip archive.',
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await importCamtrapDPAddress('https://example.org/datapackage.json')

    expect(await screen.findByText(/is not a valid zip archive/i)).toBeInTheDocument()
    expect(screen.getByText('Where is it located?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()
  })

  it('reuses the fetched archive URL as GBIF\'s own, without the standalone-copy note, when GBIF publishes alone', async () => {
    const fetchedUrl = 'https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip'
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A remote package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })
    mockedApi.camtrapdpFetchArchiveStart.mockResolvedValue({ task_id: 'fetch-task-3' })
    mockedApi.camtrapdpFetchArchiveStatus.mockResolvedValue({
      status: 'done', path: '/home/user/Documents/wildintel-publisher/camtrapdp-archive/camtrapdp-remote', error: null,
    })

    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await importCamtrapDPAddress(fetchedUrl)
    await screen.findByText(/Package read/)
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))

    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))

    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await screen.findByRole('button', { name: /^\d\. gbif/i, expanded: true })
    await act(async () => {})
    expect(screen.getByLabelText('Archive URL')).toHaveValue(fetchedUrl)
    expect(screen.getByLabelText('Archive URL')).not.toHaveAttribute('readonly')
    expect(screen.queryByText(/the local copy you just fetched/i)).not.toBeInTheDocument()
  })
})

async function reachPublishStepSoftware() {
  mockedApi.generateProductMetadata.mockResolvedValue({
    title: 'My Software', description: 'A software application.', version: '1.0',
    license: { id: 'MIT', name: 'MIT', url: '' },
    authors: [{ name: 'Alice', affiliation: '' }],
    checked_out_tag: 'v1.0',
  })
  mockedApi.softwareCloneStart.mockResolvedValue({ task_id: 'clone-task-1' })
  mockedApi.softwareCloneStatus.mockResolvedValue({
    status: 'done', path: '/home/user/Documents/wildintel-publisher/software/repo', error: null,
  })

  await chooseProduct(/software application/i)
  await readSoftware('https://github.com/user/repo.git')

  await answerNewDataset()
  await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

  await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeInTheDocument())
  await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
}

describe('WizardPage metadata errors', () => {
  it('shows the error and stays on the metadata step when generateProductMetadata fails (e.g. a git clone with no CITATION.cff)', async () => {
    mockedApi.generateProductMetadata.mockRejectedValue(
      new Error('/repo has no CITATION.cff — a software application product must provide one at its repository root.'),
    )
    mockedApi.softwareCloneStart.mockResolvedValue({ task_id: 'clone-task-1' })
    mockedApi.softwareCloneStatus.mockResolvedValue({
      status: 'done', path: '/home/user/Documents/wildintel-publisher/software/repo', error: null,
    })
    render(<WizardPage />)

    await chooseProduct(/software application/i)
    await readSoftware('https://github.com/user/repo.git')

    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    expect(await screen.findByText(/has no CITATION\.cff/i)).toBeInTheDocument()
    // Still on the metadata step — never advanced to the download-result step.
    expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument()
  })

  async function reachConfirmPackageSoftware() {
    mockedApi.softwareCloneStart.mockResolvedValue({ task_id: 'clone-task-1' })
    mockedApi.softwareCloneStatus.mockResolvedValue({
      status: 'done', path: '/home/user/Documents/wildintel-publisher/software/repo', error: null,
    })
    render(<WizardPage />)

    await chooseProduct(/software application/i)
    await readSoftware('https://github.com/user/repo.git')

    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
  }

  it('confirms the checked-out tag when it matches CITATION.cff\'s version', async () => {
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Software', description: 'A software application.', version: '1.2.0',
      license: { id: 'MIT', name: 'MIT', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
      checked_out_tag: 'v1.2.0',
    })
    await reachConfirmPackageSoftware()

    expect(await screen.findByText(/checked out tag/i)).toBeInTheDocument()
    expect(screen.getByText('v1.2.0')).toBeInTheDocument()
    expect(screen.queryByText(/no git tag matches/i)).not.toBeInTheDocument()
  })

  it('shows the editor of the software in three sections and saves what is written to the metadata', async () => {
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Software', description: 'A software application.', version: '1.2.0',
      license: { id: 'MIT', name: 'MIT', url: '' }, authors: [{ name: 'Alice', affiliation: '' }],
      keywords: ['research-software'], programming_languages: ['Python'], language: 'eng',
      contributors: [{ name: 'Org', type: 'RightsHolder' }],
      related_works: [{ identifier: '10.5072/zenodo.1', relation: 'isSupplementedBy', resource_type: 'model' }],
      checked_out_tag: 'v1.2.0',
    })
    mockedApi.completeProductMetadata.mockImplementation(async (_dir, updates) => ({ ...updates, version: '1.2.0' }) as never)
    await reachConfirmPackageSoftware()

    await screen.findByRole('tablist', { name: 'Sections of the software' })
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual([
      expect.stringContaining('Overview & Core'), expect.stringContaining('Credits & Rights'), expect.stringContaining('Funding & Related works'),
    ])
    expect(screen.getByLabelText('Programming languages')).toHaveValue('Python')
    expect(screen.getByLabelText('Keywords')).toHaveValue('research-software')
    await userEvent.type(screen.getByLabelText('Documentation'), 'docs.example.org')
    expect(screen.getByRole('button', { name: 'Save the metadata' })).toBeDisabled() // not a web address
    await userEvent.clear(screen.getByLabelText('Documentation'))
    await userEvent.type(screen.getByLabelText('Operating systems'), 'Linux, Windows')

    await userEvent.click(screen.getByRole('tab', { name: /Credits & Rights/ }))
    expect(screen.getByLabelText('Name of contributor 1')).toHaveValue('Org')
    expect(screen.getByLabelText('Role of contributor 1')).toHaveValue('RightsHolder')
    await userEvent.type(screen.getByLabelText('Contact names'), 'Alice')
    await userEvent.click(screen.getByRole('tab', { name: /Funding & Related works/ }))
    expect(screen.getByLabelText('Relation of related work 1')).toHaveValue('isSupplementedBy')
    await userEvent.click(screen.getByRole('button', { name: 'Save the metadata' }))

    await waitFor(() => expect(mockedApi.completeProductMetadata).toHaveBeenCalledWith(
      '/home/user/Documents/wildintel-publisher/software/repo',
      expect.objectContaining({
        programming_languages: ['Python'], operating_systems: ['Linux', 'Windows'], language: 'eng', contact: [{ name: 'Alice' }],
        contributors: [{ name: 'Org', type: 'RightsHolder' }],
        related_works: [{ identifier: '10.5072/zenodo.1', relation: 'isSupplementedBy', resource_type: 'model' }],
        license: { id: 'MIT', name: 'MIT', url: '' },
      }),
      'clone-task-1',
    ))
    expect(await screen.findByText('Saved.')).toBeInTheDocument()
  })

  it('does not let a software without a tag for its version go on', async () => {
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Software', description: 'A software application.', version: '9.9.9',
      license: { id: 'MIT', name: 'MIT', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
      checked_out_tag: null,
    })
    await reachConfirmPackageSoftware()

    expect(await screen.findByRole('alert', { name: '' })).toHaveTextContent(/no git tag matches version 9\.9\.9/i)
    expect(screen.getByText(/published only at the tag of its version/i)).toBeInTheDocument()
    expect(screen.queryByText(/^checked out tag/i)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()
  })
})

describe('WizardPage publish step', () => {
  it('advances from the download result to the publish step', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    expect(screen.getByText('Where do you want to publish it?')).toBeInTheDocument()
  })

  it('shows all four repositories enabled for Camtrap DP, with GBIF pre-selected as required', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    // GBIF is always registered for Camtrap DP — pre-selected and not
    // deselectable, same mandatory-repo mechanism Software Application's
    // own Zenodo uses (see MANDATORY_REPOS_BY_PRODUCT_TYPE). Hugging Face
    // Hub, Zenodo, and B2SHARE are all optional alongside it (see
    // REPOS_BY_PRODUCT_TYPE).
    expect(screen.getByRole('button', { name: /hugging face hub/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /gbif/i })).toBeDisabled()
    expect(screen.getByText('Required')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /zenodo/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /b2share/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })

  it('does not let the user deselect GBIF for a Camtrap DP', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))

    // Still there — toggling a mandatory repo is a no-op.
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })

  it('shows Zenodo and B2SHARE available for a Software Application, with Zenodo pre-selected as required', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    // Zenodo's DOI is always what ends up citing the software — it's
    // mandatory, pre-selected, and (unlike every other repo button) its
    // own button stays disabled on purpose: there's nothing to toggle.
    expect(screen.getByRole('button', { name: /zenodo/i })).toBeDisabled()
    expect(screen.getByText('Required')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /b2share/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /hugging face hub/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /gbif/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })

  it('does not let the user deselect Zenodo for a Software Application', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await userEvent.click(screen.getByRole('button', { name: /zenodo/i }))

    // Still there — toggling a mandatory repo is a no-op.
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })

  it('does not show any publish form while still choosing repositories', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))

    expect(screen.queryByLabelText('Version')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })

  it('shows the Hugging Face Hub configuration form first when publishing a Camtrap DP (GBIF tags along, being mandatory)', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await startPublishing()

    // metadata.json already has a version (the wizard required it to be
    // filled in before Step 3) — this just flushes the sub-form's own
    // settings.toml config-load effect before interacting with it further.
    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. hugging face hub/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument()
    // GBIF is mandatory for Camtrap DP, so it's always the second step too.
    expect(screen.getByRole('button', { name: /^1\. /, expanded: true })).toBeInTheDocument()
  })

  it('shows the Zenodo configuration form after starting publishing a Software Application (Zenodo alone, the mandatory default)', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await startPublishing()

    // metadata.json already has a version (the wizard required it to be
    // filled in before Step 3) — this just flushes the sub-form's own
    // settings.toml config-load effect before interacting with it further.
    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. zenodo/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^1\. /, expanded: true })).toBeInTheDocument()
  })

  it('shows the B2SHARE configuration form after Zenodo, when publishing a Software Application with both selected', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await userEvent.click(screen.getByRole('button', { name: /b2share/i }))
    await startPublishing()

    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. zenodo/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^1\. /, expanded: true })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. b2share/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^2\. /, expanded: true })).toBeInTheDocument()
  })

  it('shows the GBIF configuration form after starting publishing with only GBIF selected', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. gbif/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^continue$/i })).toBeInTheDocument()
  })

  it('lets the user deselect an optional repository, keeping Start publishing while the mandatory one remains', async () => {
    // Every implemented product type has a mandatory repo now (GBIF for
    // Camtrap DP, Zenodo for YOLO/Software), so selection can never really
    // reach zero — deselecting an optional repo alongside it is the
    // meaningful case left to test.
    render(<WizardPage />)
    await reachPublishStepYolo()

    const b2shareButton = screen.getByRole('button', { name: /b2share/i })
    await userEvent.click(b2shareButton)
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()

    await userEvent.click(b2shareButton)
    expect(screen.getByRole('button', { name: 'Continue to the publish order' })).toBeInTheDocument()
  })
})

async function configureHfhAndContinue() {
  await act(async () => {})
  await userEvent.type(screen.getByLabelText('User or organization'), 'alice')
  await userEvent.clear(screen.getByLabelText('Repository name'))
  await userEvent.type(screen.getByLabelText('Repository name'), 'dataset')
  await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
}

// Fills in everything GBIF needs beyond the archive URL (already prefilled
// from an earlier Hugging Face Hub step in the same order — see WizardPage's
// suggestedArchiveUrl) — used as the "second repo" in multi-repo mechanics
// tests (ordering, back-navigation, retry...).
async function configureGbifAndContinue() {
  await act(async () => {})
  await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
}

// Step 4 is two parts — which repositories, then in what order — and publishing starts from the second.
async function startPublishing() {
  const toOrder = screen.queryByRole('button', { name: 'Continue to the publish order' })
  if (toOrder) await userEvent.click(toOrder)
  await userEvent.click(screen.getByRole('button', { name: /set the settings/i }))
}

// Zenodo is mandatory for both YOLO and Software Application — used as the
// "only selected repository" case in single-repo mechanics tests, since
// neither product type can reach a genuinely empty selection anymore.
async function configureZenodoAndContinue() {
  await act(async () => {})
  await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
}

async function runZenodoPublishToDone() {
  mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
  mockedApi.publishAllStatus.mockResolvedValue({
    status: 'done', error: null, dry_run: false,
    repos: {
      zenodo: {
        status: 'done', stage: 'done', error: null,
        repo_url: 'https://sandbox.zenodo.org/records/1', doi: '10.5281/zenodo.1', pid: null, output_dir: '/zenodo/output',
      },
    },
  })
  vi.useFakeTimers()
  fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
  await vi.advanceTimersByTimeAsync(2000)
  vi.useRealTimers()
}

describe('WizardPage publish order', () => {
  it('does not show a publish-order list with only one repository selected', async () => {
    // Every implemented product type now has a mandatory repo (GBIF for
    // Camtrap DP, Zenodo for YOLO/Software) — Software Application is the
    // one that reaches a genuine single-repo state with no extra clicks,
    // since it has no Hugging Face Hub to add alongside Zenodo.
    render(<WizardPage />)
    await reachPublishStepSoftware()

    expect(screen.queryByText('Publish order')).not.toBeInTheDocument()
  })

  it('always puts Hugging Face Hub first when both HFH and GBIF are selected, with no reordering', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    // Selected in the opposite order — HFH still ends up first, since
    // there's no other valid order once GBIF's archive URL depends on it
    // (see WizardPage's toggleRepo).
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))

    await userEvent.click(screen.getByRole('button', { name: 'Continue to the publish order' }))
    expect(await screen.findByText('In what order?')).toBeInTheDocument()
    expect(screen.getByText(/Hugging Face Hub always publishes first/i)).toBeInTheDocument()
    // no list to reorder (the steps bar at the top is a list of its own)
    expect(screen.queryAllByRole('listitem').filter((li) => !li.closest('ol[aria-label="Steps"]'))).toHaveLength(0)
    expect(screen.queryByRole('button', { name: /move .* up/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /move .* down/i })).not.toBeInTheDocument()
  })

  it('reviews the settings of each repository in turn, then offers to publish', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    // Step 1 of 2: configure Hugging Face Hub — nothing published yet.
    await act(async () => {})
    expect(screen.getByRole('button', { name: /^1\. /, expanded: true })).toBeInTheDocument()
    await configureHfhAndContinue()
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()

    // Step 2 of 2: configure GBIF — still nothing published.
    expect(await screen.findByRole('button', { name: /^2\. /, expanded: true })).toBeInTheDocument()
    await configureGbifAndContinue()
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()

    // Both reviewed — "Review and publish" lists them and Start publishing is enabled, still nothing published.
    expect(await screen.findByText('Review and publish')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeEnabled()
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()
  })

  it('lets the user reopen a reviewed repository to change it, with what was typed kept', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()
    await configureHfhAndContinue()
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    await userEvent.click(screen.getByRole('button', { name: /^2\. gbif/i }))

    expect(await screen.findByRole('button', { name: /^2\. gbif/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByText('org-1')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeEnabled()
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: /^1\. hugging face hub/i }))
    expect(screen.getByLabelText('User or organization')).toHaveValue('alice')
    expect(screen.getByLabelText('Repository name')).toHaveValue('dataset')

  })

  it('keeps GBIF locked until Hugging Face Hub is reviewed, and goes back to the repository choice with Back', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    expect(screen.getByRole('button', { name: /^2\. gbif/i })).toBeDisabled()
    // "Review and publish" waits until every repository is reviewed: its button is not there yet.
    expect(screen.queryByRole('button', { name: /^start publishing$/i })).not.toBeInTheDocument()

    // Back to the repository choice is the pencil of the first step.
    await userEvent.click(screen.getByRole('button', { name: 'Edit Where do you want to publish it?' }))

    expect(await screen.findByRole('button', { name: /continue to the publish order/i })).toBeInTheDocument()
  })

  it('prefills the GBIF archive URL from an earlier Hugging Face Hub step in the same order', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()

    await screen.findByRole('button', { name: /^\d\. gbif/i, expanded: true })
    await act(async () => {})
    expect(screen.getByLabelText('Archive URL')).toHaveValue(
      'https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip',
    )
  })

  it('still prefills/locks the GBIF archive URL when Hugging Face Hub is publishing in Link mode', async () => {
    // camtrapdp-remote.zip is now generated by HFH's own upload regardless
    // of Mirror/Link mode (see hfh.upload_to_huggingface) — the zip's own
    // HFH URL is just as deterministic and permanent either way, so the
    // field behaves the same as the Mirror-mode case.
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await act(async () => {})
    await userEvent.click(screen.getByRole('radio', { name: /^link/i }))
    await userEvent.type(screen.getByLabelText('User or organization'), 'alice')
    await userEvent.clear(screen.getByLabelText('Repository name'))
    await userEvent.type(screen.getByLabelText('Repository name'), 'dataset')
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await screen.findByRole('button', { name: /^\d\. gbif/i, expanded: true })
    await act(async () => {})
    expect(screen.getByLabelText('Archive URL')).toHaveValue(
      'https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip',
    )
    expect(screen.getByLabelText('Archive URL')).toHaveAttribute('readonly')
  })

  it('leaves the GBIF archive URL blank and unlocked when Zenodo publishes without Hugging Face Hub', async () => {
    // Unlike Hugging Face Hub's user-chosen repo_id, Zenodo's own deposition
    // id (and so its file's own public URL) is only assigned once it
    // actually uploads — nothing to prefill/lock from it here. GBIF is
    // mandatory and pre-selected the moment Camtrap DP is picked, so it's
    // already Step 1 here — Zenodo (added afterward by clicking it) ends up
    // Step 2, but that ordering doesn't matter for this assertion, since
    // nothing is derived live from Zenodo either way.
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /zenodo/i }))
    await startPublishing()

    await screen.findByRole('button', { name: /^\d\. gbif/i, expanded: true })
    await act(async () => {})
    expect(screen.getByLabelText('Archive URL')).toHaveValue('')
    expect(screen.getByLabelText('Archive URL')).not.toHaveAttribute('readonly')
    expect(screen.getByText(/their own record isn't assigned until they actually upload/i)).toBeInTheDocument()
  })

  it('never asks which DOI is primary for an AI Dataset — the backend picks Zenodo', async () => {
    render(<WizardPage />)
    await reachPublishStepYolo()

    // Zenodo is mandatory for YOLO — already selected once
    // reachPublishStepYolo runs, nothing to click for it here.
    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /b2share/i }))
    await startPublishing()

    await act(async () => {})
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureHfhAndContinue()

    await screen.findByRole('button', { name: /^3\. /, expanded: true })
    await act(async () => {})
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    expect(await screen.findByText('Review and publish')).toBeInTheDocument()
    expect(screen.queryByText(/Which DOI should Hugging Face Hub cite as primary\?/)).not.toBeInTheDocument()

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({ status: 'running', error: null, dry_run: false, repos: {} })
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))

    await waitFor(() => expect(mockedApi.publishAllStart).toHaveBeenCalled())
    expect(mockedApi.publishAllStart.mock.calls[0][0].primaryDoiSource).toBeUndefined()
  })

  it('asks which DOI is primary for HFH when a Camtrap DP goes to hfh + zenodo + b2share, then passes the choice along', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    // GBIF is mandatory for Camtrap DP — already selected.
    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /zenodo/i }))
    await userEvent.click(screen.getByRole('button', { name: /b2share/i }))
    await startPublishing()

    for (let step = 1; step <= 4; step++) {
      const open = await screen.findByRole('button', { name: new RegExp(`^${step}\\. `), expanded: true })
      await act(async () => {})
      if (/hugging face hub/i.test(open.textContent ?? '')) await configureHfhAndContinue()
      else if (/gbif/i.test(open.textContent ?? '')) await configureGbifAndContinue()
      else await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))
    }

    // Every repository is reviewed, but publishing waits for the primary DOI to be picked.
    expect(await screen.findByText(/Which DOI should Hugging Face Hub cite as primary\?/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeDisabled()

    await userEvent.click(screen.getByRole('radio', { name: /b2share \(eudat\)/i }))
    await waitFor(() => expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeEnabled())

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({ status: 'running', error: null, dry_run: false, repos: {} })
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))

    await waitFor(() => expect(mockedApi.publishAllStart).toHaveBeenCalledWith(
      expect.objectContaining({ primaryDoiSource: 'b2share' }),
    ))
  })

  it('publishes every repository in one backend call, in the chosen order', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()

    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
        gbif: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://registry.gbif-test.org/dataset/123', doi: null, pid: null, output_dir: '/gbif/output',
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    expect(mockedApi.publishAllStart).toHaveBeenCalledWith(expect.objectContaining({
      repos: [
        expect.objectContaining({ repo: 'hfh', repoId: 'alice/dataset' }),
        expect.objectContaining({ repo: 'gbif', publishingOrganizationKey: 'org-1' }),
      ],
    }))
    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
  })

  it('uploads the images from Continue to the chosen S3 remote, showing its progress', async () => {
    mockedApi.s3GetConfig.mockResolvedValue({
      remotes: [{
        id: 'r1', name: 'WildINTEL', kind: 'images', endpoint_url: null, region: null, bucket: 'my-bucket', prefix: null,
        public_base_url: null, verify_ssl: true, has_access_key: true, has_secret_key: true,
      }],
    })
    mockedApi.s3TestConnection.mockResolvedValue({ ok: true })
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })

    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/camtrapdp')
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))

    // The step that asks about S3 does not go on until it is answered, even once the publication kind is chosen.
    await userEvent.click(await screen.findByRole('radio', { name: /^new dataset/i }))
    expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeDisabled()

    await userEvent.click(screen.getByRole('radio', { name: /^yes —/i }))
    await waitFor(() => expect(mockedApi.s3GetConfig).toHaveBeenCalled())
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue to review the metadata' })).toBeEnabled())
    await continueToReviewMetadata()
    // The only saved remote is pre-selected.
    await waitFor(() => expect(screen.getByLabelText('Remote')).toHaveValue('r1'))
    await userEvent.click(screen.getByRole('button', { name: /test connection/i }))
    await waitFor(() => expect(screen.getByText(/connection successful/i)).toBeInTheDocument())

    mockedApi.s3UploadStart.mockResolvedValue({ task_id: 's3-task' })
    mockedApi.s3UploadStatus
      .mockResolvedValueOnce({
        status: 'running', stage: 'uploading', error: null, downloaded_images: 3, uploaded: 1, total: 3, rewritten: null, dry_run: false, log: [],
      })
      .mockResolvedValue({
        status: 'done', stage: 'done', error: null, downloaded_images: 3, uploaded: 3, total: 3, rewritten: 3, dry_run: false, log: [],
      })

    await waitFor(() => expect(screen.getByRole('button', { name: /^continue$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    expect(await screen.findByText(/\(1\/3\)/, {}, { timeout: 3000 })).toBeInTheDocument()
    expect(mockedApi.s3UploadStart).toHaveBeenCalledWith(
      '/data/camtrapdp', expect.objectContaining({ remoteId: 'r1' }), expect.anything(),
    )

    // Once the upload is done, the wizard moves on to choosing where to publish.
    expect(await screen.findByRole('button', { name: /^next$/i }, { timeout: 4000 })).toBeInTheDocument()
  })

  it('shows the GBIF Sync DOI section only when this run\'s registration actually returned a DOI', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
        gbif: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://registry.gbif-test.org/dataset/123', doi: '10.21373/eet8jz', pid: null, output_dir: '/gbif/output',
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.getByText('Sync DOI to Hugging Face Hub')).toBeInTheDocument()
  })

  it('shows an automatic-sync confirmation instead of the manual form when the backend already synced the DOI', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
        gbif: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://registry.gbif-test.org/dataset/123', doi: '10.21373/eet8jz', pid: null,
          output_dir: '/gbif/output', doi_synced_to_hfh: true,
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.queryByText('Sync DOI to Hugging Face Hub')).not.toBeInTheDocument()
    expect(screen.getByText(/automatically synced/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /open in hugging face hub/i })).toHaveAttribute('href', 'https://huggingface.co/datasets/alice/dataset')
    await userEvent.click(screen.getByRole('button', { name: /add this doi to a dataset published earlier/i }))
    expect(screen.getByRole('link', { name: 'https://huggingface.co/datasets/alice/dataset' })).toBeInTheDocument()
  })

  it('does not show the GBIF Sync DOI section when this run\'s registration got no DOI', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
        gbif: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://registry.gbif-test.org/dataset/123', doi: null, pid: null, output_dir: '/gbif/output',
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.queryByText('Sync DOI to Hugging Face Hub')).not.toBeInTheDocument()
  })

  it('stops the sequence and shows the error if a repository fails to publish', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'error', error: 'Invalid or unauthorized HuggingFace Hub token.', dry_run: false,
      repos: {
        hfh: {
          status: 'error', stage: 'uploading', error: 'Invalid or unauthorized HuggingFace Hub token.',
          repo_url: null, doi: null, pid: null, output_dir: null,
        },
        gbif: { status: 'pending', stage: '', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    expect((await screen.findAllByText(/Invalid or unauthorized HuggingFace Hub token\./)).length).toBeGreaterThan(0)
    expect(screen.queryByText('All done!')).not.toBeInTheDocument()
  })

  it('retries by resuming the session, keeping what the done repository reported', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await userEvent.click(screen.getByRole('button', { name: /gbif/i }))
    await startPublishing()

    await configureHfhAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureGbifAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValueOnce({ task_id: 'publish-task-1' })
    mockedApi.publishAllStatus.mockResolvedValueOnce({
      status: 'error', error: 'Missing GBIF publishing organization/installation.', dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
        gbif: {
          status: 'error', stage: 'releasing', error: 'Missing GBIF publishing organization/installation.',
          repo_url: null, doi: null, pid: null, output_dir: null,
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    // Hugging Face Hub already succeeded — its "Done" status and repo URL
    // must stay visible even though the overall task ended in error.
    expect(await screen.findByText('https://huggingface.co/datasets/alice/dataset')).toBeInTheDocument()
    expect(screen.getByText('Missing GBIF publishing organization/installation.')).toBeInTheDocument()

    mockedApi.resumePublishStart.mockResolvedValueOnce({ task_id: 'publish-task-1' })
    mockedApi.publishAllStatus.mockResolvedValueOnce({
      status: 'done', error: null, dry_run: false,
      repos: {
        gbif: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://registry.gbif-test.org/dataset/123', doi: null, pid: null, output_dir: '/gbif/output',
        },
      },
    })

    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /retry failed repositories/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    // The same session goes on, with every repository: the backend skips the one that is done.
    expect(mockedApi.publishAllStart).toHaveBeenCalledTimes(1)
    expect(mockedApi.resumePublishStart).toHaveBeenLastCalledWith(
      'publish-task-1',
      [expect.objectContaining({ repo: 'hfh' }), expect.objectContaining({ repo: 'gbif' })],
      expect.anything(), expect.anything(),
    )

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.getByText('https://huggingface.co/datasets/alice/dataset')).toBeInTheDocument()
    expect(screen.getByText('https://registry.gbif-test.org/dataset/123')).toBeInTheDocument()
  })

  it('shows an "All done!" screen once the only selected repository finishes publishing', async () => {
    // Every implemented product type now has a mandatory repo (GBIF for
    // Camtrap DP, Zenodo for YOLO/Software) — Software Application is the
    // one that reaches a genuine single-repo publish with no extra clicks,
    // since it has no Hugging Face Hub to add alongside Zenodo.
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    await runZenodoPublishToDone()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.getByText(/Published to Zenodo/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /open in zenodo/i })).toHaveAttribute('href', 'https://sandbox.zenodo.org/records/1')
  })

  it('offers the manual Zenodo "Sync DOI to Hugging Face Hub" form when HFH is not part of the run', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')
    await runZenodoPublishToDone()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.getByText('Sync DOI to Hugging Face Hub')).toBeInTheDocument()
  })

  it('hides the manual Zenodo sync form when HFH was published in the same run', async () => {
    render(<WizardPage />)
    await reachPublishStepYolo()

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByRole('button', { name: /^2\. /, expanded: true })
    await configureHfhAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        zenodo: { status: 'done', stage: 'done', error: null, repo_url: 'https://sandbox.zenodo.org/records/1', doi: '10.5281/zenodo.1', pid: null, output_dir: '/zenodo/output' },
        hfh: { status: 'done', stage: 'done', error: null, repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output' },
      },
    })
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())
    expect(screen.queryByText('Sync DOI to Hugging Face Hub')).not.toBeInTheDocument()
  })

  it('asks what to do in "Review and publish", with a practice run as an option and the summary of what will be done', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    // Publish for real is the default; the practice run is the other choice, and the button says which one it starts.
    expect(screen.getByRole('radio', { name: /^Publish/ })).toBeChecked()
    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeEnabled()
    expect(screen.getByText(/A record in Zenodo/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('radio', { name: /^Practice run/ }))
    expect(screen.getByRole('button', { name: /^start practice run$/i })).toBeEnabled()
    expect(screen.getByText(/Nothing is sent/)).toBeInTheDocument()
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()
  })

  it('reopens the settings with their pencil, and "Review and publish" waits for them again', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')
    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeEnabled()

    // The settings are done, summarised and with a pencil; changing them locks what comes after until they are confirmed again.
    await userEvent.click(screen.getByRole('button', { name: 'Edit Set the settings' }))
    expect(screen.queryByRole('button', { name: /^start publishing$/i })).not.toBeInTheDocument()
    await configureZenodoAndContinue()
    expect(await screen.findByRole('button', { name: /^start publishing$/i })).toBeEnabled()
  })

  it('resets back to the first step when "Publish again" is clicked', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()

    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    await runZenodoPublishToDone()
    await waitFor(() => expect(screen.getByText('All done!')).toBeInTheDocument())

    await userEvent.click(screen.getByRole('button', { name: /^publish more$/i }))

    expect(screen.getByText('What do you want to publish?')).toBeInTheDocument()
    expect(screen.queryByText('All done!')).not.toBeInTheDocument()
  })

  it('shows which repository is publishing, and the step it is on, while the run is going', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'running', error: null, dry_run: false,
      repos: { zenodo: { status: 'running', stage: 'uploading', error: null, repo_url: null, doi: null, pid: null, output_dir: null } },
    })
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    expect(await screen.findByText('Working…')).toBeInTheDocument()
    expect(screen.getByText(/Publishing to Zenodo \(1 of 1\)/)).toBeInTheDocument()
    expect(screen.getByText(/This is the last one\./)).toBeInTheDocument()
    expect(screen.getByText('Prepare the files').nextSibling).toHaveTextContent('Done')
    expect(screen.getByText('Upload to Zenodo').nextSibling).toHaveTextContent('Uploading…')
    expect(screen.getByText('Get the DOI').nextSibling).toHaveTextContent('Starts when the step before ends.')
  })

  it('stops the run on Stop, then goes back to the settings check with a note', async () => {
    render(<WizardPage />)
    await reachPublishStepSoftware()
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    mockedApi.publishAllStart.mockResolvedValue({ task_id: 'publish-task' })
    mockedApi.publishCancel.mockResolvedValue({ status: 'cancelling' })
    let calls = 0
    mockedApi.publishAllStatus.mockImplementation(async () => {
      calls += 1
      return calls < 2
        ? { status: 'running', error: null, dry_run: false, repos: { zenodo: { status: 'running', stage: 'uploading', error: null, repo_url: null, doi: null, pid: null, output_dir: null } } }
        : { status: 'cancelled', error: null, dry_run: false, repos: { zenodo: { status: 'pending', stage: 'uploading', error: null, repo_url: null, doi: null, pid: null, output_dir: null } } }
    })
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    fireEvent.click(screen.getByRole('button', { name: /^stop$/i }))
    expect(mockedApi.publishCancel).toHaveBeenCalledWith('publish-task')
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    expect(await screen.findByText(/you stopped the run/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^start publishing$/i })).toBeInTheDocument()
  })

  it('shows where it is now on the final screen, and opens the package folder', async () => {
    mockedApi.openDirectory.mockResolvedValue({ opened: true })
    render(<WizardPage />)
    await reachPublishStepSoftware()
    await startPublishing()
    await configureZenodoAndContinue()
    await screen.findByText('Review and publish')

    await runZenodoPublishToDone()
    await screen.findByText('All done!')

    expect(screen.getByText('Where it is now')).toBeInTheDocument()
    expect(screen.getByText('Published')).toBeInTheDocument()
    expect(screen.getByText('10.5281/zenodo.1')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /copy link/i })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /open folder/i }))
    expect(mockedApi.openDirectory).toHaveBeenCalledWith('/zenodo/output')
  })

  it('shows every step of the Publish step at once: the first two done and editable, the settings open and the last two waiting', async () => {
    render(<WizardPage />)
    await reachPublishStep()

    // Nothing but the first is open; the rest wait.
    expect(screen.getByRole('button', { name: /continue to the publish order/i })).toBeInTheDocument()
    expect(screen.getAllByRole('img', { name: 'Locked' })).toHaveLength(4)

    await userEvent.click(screen.getByRole('button', { name: /hugging face hub/i }))
    await startPublishing()

    expect(screen.getByRole('button', { name: 'Edit Where do you want to publish it?' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit In what order?' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Set the settings' })).toBeInTheDocument()
    // "Review and publish" and "Publish" wait for the settings.
    expect(screen.getAllByRole('img', { name: 'Locked' })).toHaveLength(2)
    expect(screen.queryByRole('button', { name: /^start publishing$/i })).not.toBeInTheDocument()
  })
})

const HFH_ONLY_RESUME_SESSION: PublishSessionSummary = {
  task_id: 'resume-task-1',
  created_at: '2026-09-01T10:00:00Z',
  status: 'error',
  phase: 'publishing',
  product_type: 'camtrapdp',
  source_type: 'trapper',
  dry_run: false,
  input_dir: '/tmp/camtrapdp',
  media_dir: null,
  primary_doi_source: null,
  repos: [
    { repo: 'hfh', output_dir: '/hfh/output', repo_id: 'alice/dataset', private: true, mirror_images: true, output_mode: 'prepared' },
  ],
  repo_status: {
    hfh: {
      status: 'error', stage: 'uploading', error: 'network blip',
      repo_url: null, doi: null, pid: null, output_dir: null,
    },
  },
}

const PREPROCESSED_RESUME_SESSION: PreprocessingSession = {
  task_id: 'resume-task-2',
  created_at: '2026-09-01T10:00:00Z',
  status: 'done',
  phase: 'preprocessed',
  product_type: 'camtrapdp',
  source_type: 'local',
  fetch: {
    source_type: 'local', params: { path: '/data/camtrapdp' },
    output_dir: '/sessions/resume-task-2/source', input_dir: '/sessions/resume-task-2/source/abc123',
  },
  preprocessing: {
    status: 'done', anonymize_coordinates: true, coordinate_decimals: 1, randomize_media_ids: false, media_id_domain: 'localhost',
  },
}

describe('WizardPage resume', () => {
  it('lands on step 3 with a usable Next button, reading metadata.json back instead of re-preprocessing', async () => {
    mockedApi.datapackageSummary.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })

    render(<WizardPage resumeSession={PREPROCESSED_RESUME_SESSION} />)

    await waitFor(() => expect(screen.getByText('My Camtrap DP')).toBeInTheDocument())
    expect(mockedApi.datapackageSummary).toHaveBeenCalledWith('/sessions/resume-task-2/source/abc123')
    expect(mockedApi.generateProductMetadata).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled()
  })

  it('lets a "preprocessed"-phase resume pick repos normally, instead of jumping straight to "ready to confirm"', async () => {
    // Regression test: publishStarted/resumeTaskId used to seed from
    // "any resumeSession at all" (`!!resumeSession`) instead of "one
    // already past repo selection" (phase === 'publishing') — so a
    // "fetched"/"preprocessed" resume (nothing chosen yet) skipped
    // straight to the "all configured, ready to publish" screen with an
    // EMPTY repo list, and clicking through it called resumePublishStart
    // against a session with no "repos" key yet, which the backend
    // rejects with "No interrupted publish session found".
    mockedApi.datapackageSummary.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })

    render(<WizardPage resumeSession={PREPROCESSED_RESUME_SESSION} />)
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))

    expect(screen.getByRole('heading', { name: /where do you want to publish it\?/i })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /start publishing|start practice run/i })).not.toBeInTheDocument()
    expect(mockedApi.resumePublishStart).not.toHaveBeenCalled()
  })

  it('pre-selects the mandatory repo on a resumed repo-picker screen, so it can actually be published', async () => {
    // Regression test: a mandatory repo (GBIF, for Camtrap DP) is normally
    // seeded into selectedRepos/publishOrder by step 0's own product-type
    // button — a resumed session skips step 0 entirely, so it showed up
    // marked "Required" and permanently disabled, yet was never actually
    // selected (toggleRepo refuses to change a mandatory repo's own
    // selection either), leaving no way to turn it on and no "Start
    // publishing" button at all (gated on selectedRepos.size > 0).
    mockedApi.datapackageSummary.mockResolvedValue({
      title: 'My Camtrap DP', description: 'A local package.', version: '1.0',
      license: { id: 'CC-BY-4.0', name: 'CC BY 4.0', url: '' },
      authors: [{ name: 'Alice', affiliation: '' }],
    })

    render(<WizardPage resumeSession={PREPROCESSED_RESUME_SESSION} />)
    await waitFor(() => expect(screen.getByRole('button', { name: /^next$/i })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: /^next$/i }))
    await waitFor(() => expect(screen.getByRole('heading', { name: /where do you want to publish it\?/i })).toBeInTheDocument())

    expect(screen.getByRole('button', { name: /gbif/i })).toHaveClass('border-blue-500')
    await startPublishing()

    expect(await screen.findByRole('button', { name: /^\d\. gbif/i, expanded: true })).toBeInTheDocument()
  })

  it('skips straight to configuring the persisted repos, pre-filled', async () => {
    render(<WizardPage resumeSession={HFH_ONLY_RESUME_SESSION} />)

    await act(async () => {})
    expect(screen.getByRole('button', { name: /^\d\. hugging face hub/i, expanded: true })).toBeInTheDocument()
    expect(screen.getByLabelText('User or organization')).toHaveValue('alice')
    expect(screen.getByLabelText('Repository name')).toHaveValue('dataset')
  })

  it('calls resumePublishStart (not publishAllStart) once every repo is reconfigured', async () => {
    mockedApi.resumePublishStart.mockResolvedValue({ task_id: 'resume-task-1' })
    mockedApi.publishAllStatus.mockResolvedValue({
      status: 'done', error: null, dry_run: false,
      repos: {
        hfh: {
          status: 'done', stage: 'done', error: null,
          repo_url: 'https://huggingface.co/datasets/alice/dataset', doi: null, pid: null, output_dir: '/hfh/output',
        },
      },
    })

    render(<WizardPage resumeSession={HFH_ONLY_RESUME_SESSION} />)
    // User/org and repository name are already pre-filled from the session
    // (see the first test above) — only the token needs retyping.
    await act(async () => {})
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    await act(async () => {})
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /start publishing/i }))
    await vi.advanceTimersByTimeAsync(2000)
    vi.useRealTimers()

    expect(mockedApi.resumePublishStart).toHaveBeenCalledWith(
      'resume-task-1',
      expect.arrayContaining([expect.objectContaining({ repo: 'hfh', token: '', repoId: 'alice/dataset' })]),
      undefined, 60,
    )
    expect(mockedApi.publishAllStart).not.toHaveBeenCalled()
  })
})

describe('WizardPage new version of a published product', () => {
  const record: PublicationRecord = {
    id: 'a'.repeat(32), product_type: 'camtrapdp', title: 'Doñana 2025', sandbox: true,
    source: { kind: 'local', params: { path: '/data/camtrapdp' } },
    changes: { datapackage: { title: { value: 'My title', source: 'Old title' } } },
    options: { anonymize_coordinates: true, coordinate_decimals: 1, randomize_media_ids: true, media_id_domain: 'donana.example' },
    versions: [{ version: '1.0', published_at: '2026-12-01T10:00:00Z', counts: { media: 10 }, targets: [
      { repo: 'zenodo', id: '123', environment: 'sandbox', url: 'https://sandbox.zenodo.org/records/123' },
    ] }],
    created_at: '2026-12-01T10:00:00Z', updated_at: '2026-12-01T10:00:00Z',
  }

  beforeEach(() => {
    mockedApi.previousVersion.mockResolvedValue({ title: 'Doñana 2025', version: '1.0', warnings: [] })
    mockedApi.datapackageFields.mockResolvedValue({ name: 'donana', title: 'New title of the source', description: null, version: '1.0', homepage: null })
    mockedApi.applyPublicationChanges.mockResolvedValue({
      values: { title: 'My title' },
      conflicts: [{ field: 'title', yours: 'My title', theirs: 'New title of the source', was: 'Old title' }],
    })
    mockedApi.comparePublication.mockResolvedValue({ previous_version: '1.0', previous: { media: 10 }, current: { media: 12 } })
  })

  it('reads the recorded source, puts the earlier changes over it and keeps the same options', async () => {
    render(<WizardPage fromRecord={record} />)
    expect(screen.getByText('Folder /data/camtrapdp')).toBeInTheDocument()
    expect(mockedApi.previousVersion).toHaveBeenCalledWith('zenodo', 'https://sandbox.zenodo.org/records/123')

    await userEvent.click(screen.getByRole('button', { name: 'Read it again' }))
    await waitFor(() => expect(mockedApi.applyPublicationChanges).toHaveBeenCalledWith(
      record.id, 'datapackage', expect.objectContaining({ title: 'New title of the source' }),
    ))
    expect(mockedApi.resolveLocalSource).toHaveBeenCalledWith('/data/camtrapdp')

    const noS3 = screen.queryByRole('radio', { name: /^no —/i })
    if (noS3) await userEvent.click(noS3)
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to find the previous publication' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to review the metadata' }))
    expect(await screen.findByDisplayValue('My title')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Use the source’s' }))
    expect(screen.getByDisplayValue('New title of the source')).toBeInTheDocument()
  })

  it('says why the folder cannot be read, and lets another source be chosen', async () => {
    mockedApi.resolveLocalSource.mockResolvedValue({ status: 'invalid', workingDir: null, sourceDir: null, taskId: null, error: 'No datapackage.json there.' } as never)
    render(<WizardPage fromRecord={record} />)

    await userEvent.click(screen.getByRole('button', { name: 'Read it again' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No datapackage.json there.')

    await userEvent.click(screen.getByRole('button', { name: 'Choose a different source' }))
    expect(screen.getByRole('button', { name: /folder, zip or url/i })).toBeInTheDocument()
  })

  it('asks Trapper to package it again, with the recorded project and deployment', async () => {
    mockedApi.trapperStartDownload.mockResolvedValue({ task_id: 't1' })
    render(<WizardPage fromRecord={{ ...record, source: { kind: 'trapper', params: { url: 'https://trapper.example', project_id: 7, deployment_id: 'd1', include_events: false } } }} />)

    await userEvent.click(screen.getByRole('button', { name: 'Read it again' }))
    await waitFor(() => expect(mockedApi.trapperStartDownload).toHaveBeenCalledWith('https://trapper.example', '', '', 7, 'd1', false, true))
  })
})

describe('WizardPage software source', () => {
  it('copies a folder or a zip with no git, and clones an address of a repository, from the one box that asks for it', async () => {
    mockedApi.softwareResolveSource.mockResolvedValue({ status: 'valid', workingDir: '/work/code', sourceDir: '/data/code', taskId: 't-s', error: null })
    mockedApi.generateProductMetadata.mockResolvedValue({
      title: 'My Software', description: 'A software application.', version: '1.0',
      license: { id: 'MIT', name: 'MIT', url: '' }, authors: [{ name: 'Alice', affiliation: '' }], source_snapshot: true,
    })
    render(<WizardPage />)
    await chooseProduct(/software application/i)

    // No card of a git repository: what is given says what it is.
    expect(screen.queryByRole('button', { name: /git repository/i })).not.toBeInTheDocument()
    await pickFolder('/data/code')
    await screen.findByText(/Application read/)
    expect(mockedApi.softwareResolveSource).toHaveBeenCalledWith('/data/code', undefined)
    expect(mockedApi.softwareCloneStart).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    await answerNewDataset()
    await userEvent.click(screen.getByRole('button', { name: /^continue$/i }))

    // A code with no history has no tag to look for: the snapshot is the version, and the step does not stop.
    expect(await screen.findByText(/has no git history/i)).toBeInTheDocument()
    expect(screen.queryByText(/No git tag matches/i)).not.toBeInTheDocument()
  })

  it('sends an address of a zip to be downloaded, not cloned', async () => {
    mockedApi.softwareResolveSource.mockResolvedValue({ status: 'invalid', workingDir: null, sourceDir: 'x', taskId: 't-s', error: 'It is not a zip.' })
    render(<WizardPage />)
    await chooseProduct(/software application/i)
    await userEvent.type(await screen.findByLabelText('Import from a URL'), 'https://example.org/code-1.0.zip')
    await userEvent.click(screen.getByRole('button', { name: 'Import' }))

    expect(await screen.findByText('It is not a zip.')).toBeInTheDocument()
    expect(mockedApi.softwareResolveSource).toHaveBeenCalledWith('https://example.org/code-1.0.zip', undefined)
    expect(mockedApi.softwareCloneStart).not.toHaveBeenCalled()
  })
})

describe('WizardPage AI model', () => {
  async function reachModelEditor() {
    mockedApi.modelResolveSource.mockResolvedValue({ status: 'valid', workingDir: '/work/model', sourceDir: '/data/model', taskId: 't-m', error: null })
    mockedApi.modelCard.mockResolvedValue({ card: {}, weights: [{ name: 'best.pt', size: 2_000_000 }] })
    mockedApi.updateModelCard.mockResolvedValue({ ok: true })
    render(<WizardPage />)
    await chooseProduct(/ai model/i)
    await pickFolder('/data/model')
    await screen.findByText(/Model read/)
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    await answerNewDataset()
    await screen.findByLabelText(/^Title/)
  }

  it('gives the source of a model the three steps of a dataset, and a check set to Must pass stops it', async () => {
    mockedApi.sourceChecks.mockResolvedValue([
      { id: 'base_model_license', label: 'The license is the one of the base model', description: 'A difference', unit: { one: 'difference', many: 'differences' }, default: 'warn' },
      { id: 'everything_published', label: 'Everything in the folder is published', description: 'Only some entries are taken', unit: { one: 'entry', many: 'entries' }, default: 'warn' },
    ])
    mockedApi.runSourceChecks.mockResolvedValue({
      results: [
        { check: 'base_model_license', label: 'The license is the one of the base model', ok: true, message: 'Passed.', total: 0, failures: [], truncated: false, failure_message: '' },
        { check: 'everything_published', label: 'Everything in the folder is published', ok: false, message: '1 entry fail it.', total: 1, failures: ['train.py'], truncated: false, failure_message: 'What fails it.' },
      ],
      report_id: null,
    })
    mockedApi.modelResolveSource.mockResolvedValue({ status: 'valid', workingDir: '/work/model', sourceDir: '/data/model', taskId: 't-m', error: null })
    render(<WizardPage />)
    await chooseProduct(/ai model/i)
    await pickFolder('/data/model')
    await screen.findByText(/Model read/)
    await userEvent.click(screen.getByRole('button', { name: 'Continue to the checks' }))
    // Choosing Must pass for the one that fails stops the step; the Warn it has by default would let it go on.
    await userEvent.click(within(screen.getByRole('radiogroup', { name: 'How strict: Everything in the folder is published' })).getByRole('radio', { name: 'Must pass' }))
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    expect(await screen.findByText(/set to Must pass/)).toBeInTheDocument()
    expect(mockedApi.runSourceChecks).toHaveBeenCalledWith('ai_model', '/work/model', ['base_model_license', 'everything_published'], 't-m',
                                                         { base_model_license: 'warn', everything_published: 'must' })
    expect(screen.getByRole('button', { name: 'Continue to the metadata' })).toBeDisabled()
  })

  const type = (label: RegExp | string, text: string) => userEvent.type(screen.getByLabelText(label), text)

  it('writes what the editor holds to model.yaml and offers the repositories that take a model', async () => {
    await reachModelEditor()
    expect(screen.getByText('best.pt')).toBeInTheDocument()
    const go = screen.getByRole('button', { name: 'Continue' })
    expect(go).toBeDisabled()

    await type(/^Title/, 'My detector')
    await type(/^Description/, 'Finds lynxes.')
    await type(/^Version/, '1.0')
    await type(/^License/, 'AGPL-3.0')
    await type(/^Metrics/, 'F1: 0.9')
    await userEvent.click(screen.getByRole('tab', { name: /Credits & Rights/ }))
    await type('Author 1 given names', 'Ana')
    await type('Author 1 family names', 'López')
    await type('ROR of the affiliation of author 1', 'https://ror.org/03a1kt624')
    await userEvent.click(screen.getByRole('tab', { name: /Funding & Notes/ }))
    await type('Link to the code', 'github.com/x')
    expect(go).toBeDisabled() // not a web address
    await userEvent.clear(screen.getByLabelText('Link to the code'))
    await userEvent.click(go)

    await waitFor(() => expect(mockedApi.updateModelCard).toHaveBeenCalledWith('/work/model', expect.objectContaining({
      title: 'My detector', version: '1.0', license: 'AGPL-3.0', metrics: { F1: '0.9' }, code_url: null,
      authors: [{ name: 'Ana López', given_names: 'Ana', family_names: 'López', affiliation: '', ror: 'https://ror.org/03a1kt624' }],
    })))
    expect(await screen.findByText('Where do you want to publish it?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /zenodo/i })).toHaveTextContent(/required/i)
    expect(screen.getByRole('button', { name: /hugging face/i })).toBeEnabled()
    expect(screen.queryByRole('button', { name: /gbif/i })?.hasAttribute('disabled') ?? true).toBe(true)
  })

  it('shows the sections of the model, keeps what model.yaml already says and writes what is added', async () => {
    mockedApi.modelResolveSource.mockResolvedValue({ status: 'valid', workingDir: '/work/model', sourceDir: '/data/model', taskId: 't-m', error: null })
    mockedApi.modelCard.mockResolvedValue({
      card: {
        title: 'M', description: 'D', version: '1.0', license: 'MIT', authors: [{ name: 'Ana' }],
        base_model: { name: 'YOLOv8n', license: 'AGPL-3.0' },
        training: { seed: '42', hyperparameters: { batch: '16' }, library_versions: { torch: '2.2' } },
        evaluation: { images: '120', per_class: { circle: { precision: '0.9', recall: '0.8' } } },
        usage: { dependencies: ['torch'], operating_systems: ['Linux'], inference_example: 'print(1)' },
        grants: [{ funder_doi: '10.13039/501100000780', code: '101052342' }], language: 'eng',
        related_publications: [{ citation: 'Paper.', doi: '10.1/x' }], contact: { name: 'Ana', email: 'a@x.org' },
      },
      weights: [{ name: 'best.pt', size: 2_000_000 }],
    })
    mockedApi.updateModelCard.mockResolvedValue({ ok: true })
    render(<WizardPage />)
    await chooseProduct(/ai model/i)
    await pickFolder('/data/model')
    await screen.findByText(/Model read/)
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    await answerNewDataset()
    await screen.findByLabelText(/^Title/)

    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual([
      expect.stringContaining('Overview & Core'), expect.stringContaining('Credits & Rights'),
      expect.stringContaining('Funding & Notes'), expect.stringContaining('Documentation'),
    ])
    expect(screen.getByLabelText('Name')).toHaveValue('YOLOv8n')
    await userEvent.click(screen.getByRole('tab', { name: /Documentation/ }))
    expect(screen.getByLabelText('Random seed')).toHaveValue('42')
    expect(screen.getByLabelText('Hyperparameters')).toHaveValue('batch: 16')
    expect(screen.getByLabelText('Results by class')).toHaveValue('circle: precision=0.9, recall=0.8')
    await userEvent.type(screen.getByLabelText('Confidence threshold'), '0.25')
    await userEvent.click(screen.getByRole('button', { name: 'Continue' }))

    await waitFor(() => expect(mockedApi.updateModelCard).toHaveBeenCalledWith('/work/model', expect.objectContaining({
      language: 'eng', contact: { name: 'Ana', email: 'a@x.org' },
      base_model: { name: 'YOLOv8n', license: 'AGPL-3.0' },
      training: { seed: '42', hyperparameters: { batch: '16' }, library_versions: { torch: '2.2' } },
      evaluation: { images: '120', per_class: { circle: { precision: '0.9', recall: '0.8' } } },
      inference: { confidence_threshold: '0.25' },
      usage: { dependencies: ['torch'], operating_systems: ['Linux'], inference_example: 'print(1)' },
      grants: [{ funder_doi: '10.13039/501100000780', code: '101052342' }],
      related_publications: [{ citation: 'Paper.', doi: '10.1/x' }],
      artifact: null,
    })))
  })
})

describe('WizardPage image gallery', () => {
  it('describes the images, warns of positions in them and offers the repositories of a dataset', async () => {
    mockedApi.galleryResolveSource.mockResolvedValue({ status: 'valid', workingDir: '/work/gallery', sourceDir: '/data/photos', datasetDir: '/data/photos', taskId: 't-g', error: null })
    mockedApi.galleryCard.mockResolvedValue({ card: { title: 'Doñana', version: '1.0' }, images: { count: 12, size: 3_000_000, with_gps: 2 } })
    mockedApi.updateGalleryCard.mockResolvedValue({ ok: true })
    mockedApi.sourceChecks.mockResolvedValue([
      { id: 'catalog_rows', label: 'Every row of the catalog matches an image', description: 'A row with no image', unit: { one: 'row', many: 'rows' }, default: 'warn' },
      { id: 'gps_privacy', label: 'No image carries the GPS that the privacy says is not published', description: 'The EXIF data', unit: { one: 'image', many: 'images' }, default: 'warn' },
    ])
    mockedApi.runSourceChecks.mockResolvedValue({
      results: [
        { check: 'catalog_rows', label: 'Every row of the catalog matches an image', ok: true, message: 'Passed.', total: 0, failures: [], truncated: false, failure_message: '' },
        { check: 'gps_privacy', label: 'No image carries the GPS that the privacy says is not published', ok: false, message: '2 images fail it.', total: 2, failures: ['images/a.jpg', 'images/b.jpg'], truncated: false, failure_message: 'What fails it, and where.' },
      ],
      report_id: null,
    })
    render(<WizardPage />)
    await chooseProduct(/image gallery/i)
    await pickFolder('/data/photos')
    await screen.findByText(/Images read/)
    await userEvent.click(screen.getByRole('button', { name: 'Continue to the checks' }))
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    expect(await screen.findByText('2 images fail it.')).toBeInTheDocument()
    expect(mockedApi.runSourceChecks).toHaveBeenCalledWith('image_gallery', '/work/gallery', ['catalog_rows', 'gps_privacy'], 't-g', { catalog_rows: 'warn', gps_privacy: 'warn' })
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the metadata' }))
    await answerNewDataset()

    expect(await screen.findByText(/12 images/)).toBeInTheDocument()
    expect(screen.getByText(/2 images say where/)).toBeInTheDocument()
    const go = screen.getByRole('button', { name: 'Continue' })
    expect(go).toBeDisabled()
    await userEvent.type(screen.getByLabelText(/^Description/), 'Pictures.')
    await userEvent.type(screen.getByLabelText(/^License/), 'CC-BY-4.0')
    await userEvent.click(screen.getByRole('tab', { name: /Credits & Rights/ }))
    await userEvent.type(screen.getByLabelText('Author 1 given names'), 'Ana')
    await userEvent.type(screen.getByLabelText('Author 1 family names'), 'Ruiz')
    await userEvent.click(go)

    await waitFor(() => expect(mockedApi.updateGalleryCard).toHaveBeenCalledWith('/work/gallery', expect.objectContaining({
      title: 'Doñana', description: 'Pictures.', license: 'CC-BY-4.0', authors: [{ name: 'Ana Ruiz', given_names: 'Ana', family_names: 'Ruiz', affiliation: '' }],
    })))
    expect(await screen.findByText('Where do you want to publish it?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /zenodo/i })).toHaveTextContent(/required/i)
    expect(screen.getByRole('button', { name: /hugging face/i })).toBeEnabled()
    expect(screen.getByRole('button', { name: /b2share/i })).toBeEnabled()
  })
})

describe('WizardPage Camtrap DP source with checks', () => {
  it('reads the package, offers its checks with their levels and goes on to the metadata', async () => {
    mockedApi.sourceChecks.mockResolvedValue([
      { id: 'identifiers_unique', label: 'No identifier is given twice', description: 'GBIF refuses repeats', unit: { one: 'kind of identifier', many: 'kinds of identifiers' }, default: 'must' },
      { id: 'data_license', label: 'The data have a license', description: 'No license with the scope data', unit: { one: 'license', many: 'licenses' }, default: 'warn' },
      { id: 'addresses_answer', label: 'The addresses of the images answer', description: 'Asks for a sample', unit: { one: 'kind of problem', many: 'kinds of problems' }, default: 'skip' },
    ])
    mockedApi.resolveLocalSource.mockResolvedValue({ status: 'valid', workingDir: '/work/package', sourceDir: '/data/package', taskId: 't-c', error: null })
    mockedApi.runSourceChecks.mockResolvedValue({
      results: [
        { check: 'identifiers_unique', label: 'No identifier is given twice', ok: true, message: 'Passed.', total: 0, failures: [], truncated: false, failure_message: '' },
        { check: 'data_license', label: 'The data have a license', ok: false, message: '1 license fail it.', total: 1, failures: ['datapackage.json has no license with scope "data".'], truncated: false, failure_message: 'What fails it, and where.' },
      ],
      report_id: null,
    })
    render(<WizardPage />)
    await chooseProduct(/camtrap dp/i)
    await userEvent.click(screen.getByRole('button', { name: /folder, zip or url/i }))
    await pickFolder('/data/package')
    await screen.findByText(/Package read/)
    await userEvent.click(screen.getByRole('button', { name: 'Continue to the checks' }))
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    expect(await screen.findByText('1 license fail it.')).toBeInTheDocument()
    // What asks the network starts as Skip, so it is not run unless the user changes it.
    expect(mockedApi.runSourceChecks).toHaveBeenCalledWith('camtrapdp', '/work/package', ['identifiers_unique', 'data_license'], 't-c', { identifiers_unique: 'must', data_license: 'warn', addresses_answer: 'skip' })
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to the metadata' }))
    expect(await screen.findByRole('radio', { name: /^new dataset/i })).toBeInTheDocument()
  })
})
