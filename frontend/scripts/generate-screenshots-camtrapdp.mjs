#!/usr/bin/env node
/**
 * Regenerates the screenshots of the Camtrap DP walkthrough (docs/guide-web-camtrapdp.md): docs/img/web/camtrapdp-*.png.
 *
 * It walks the REAL app, like generate-screenshots-model.mjs: the backend on its own port, with a throwaway home folder (so no
 * settings, no tokens and no earlier sessions of yours are touched), the built frontend served from it, Playwright and the system
 * Chrome. The package is the example of examples/camtrapdp/basic, copied to a temporary folder and read as a Local Directory.
 *
 * Nothing is sent anywhere. Only these are simulated, because they would need a real account or a real publication: the
 * "Test token" buttons, the previous publication of a new version, and the live view and the final screen of the publication.
 *
 * Usage (from frontend/):  npm run build && npm run screenshots:camtrapdp
 * Needs: Playwright, Chrome, and the Python environment of the project (set PYTHON to use another interpreter).
 */
import { chromium } from 'playwright'
import { spawn } from 'node:child_process'
import { cp, mkdir, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO = path.resolve(__dirname, '../..')
const OUT_DIR = path.join(REPO, 'docs/img/web')
const PORT = Number(process.env.SCREENSHOTS_PORT ?? 8799)
const BASE_URL = `http://127.0.0.1:${PORT}`
const WORK = '/tmp/wildintel-docs-camtrapdp'
const HOME = path.join(WORK, 'home')
const PACKAGE = path.join(WORK, 'camtrap')
const PYTHON = process.env.PYTHON ?? 'python'

// The settings of the throwaway home: the wizard reads the tokens from here. All made up, none is ever sent anywhere.
const SETTINGS = `
[ZENODO]
environment = "sandbox"
sandbox_token = "zen_ExAmPle1234567890abcdefghijklmno"

[HFH]
username = "wildintel"
token = "hf_ExAmPle1234567890abcdefghijklmnopqr"

[B2SHARE]
sandbox_token = "b2s_ExAmPle1234567890abcdefghijklmno"
sandbox_community_id = "b2c1e6b0-79ad-4d97-a4a1-2b0e9a6f1a11"

[GBIF]
environment = "sandbox"
sandbox_username = "example-user"
sandbox_password = "example-password"
sandbox_publishing_organization_key = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
sandbox_installation_key = "11111111-2222-4333-8444-555555555555"

[[GBIF.installations]]
title = "Example installation"
sandbox_installation_key = "11111111-2222-4333-8444-555555555555"

[PRODUCT]
enabled_products = ["camtrapdp"]

[[PRODUCT.organizations]]
title = "WildINTEL Example Institute"
path = "https://example.org/"
email = "contact@example.org"
gbif_sandbox_organization_key = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"

[[PRODUCT.organizations]]
title = "Example University"
path = "https://example.edu/"
email = "contact@example.edu"
gbif_sandbox_organization_key = "99999999-8888-4777-8666-555555555555"
`

const SERVER = `
import uvicorn
from wildintel_publisher.web.main import app
uvicorn.run(app, host="127.0.0.1", port=${PORT}, log_level="warning")
`

async function waitForServer(url, timeoutMs = 60_000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    try {
      if ((await fetch(url)).ok) return
    } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 400))
  }
  throw new Error(`Timed out waiting for ${url}`)
}

/** One screenshot of the wizard (the whole of <main>). */
async function shot(page, name) {
  await page.waitForTimeout(600) // the open step animates in
  await page.locator('main').screenshot({ path: path.join(OUT_DIR, name) })
  console.log(`  ✔ ${name}`)
}

const earlier_title = () => 'Example Camera Trap Survey'
const click = (page, name) => page.getByRole('button', { name }).first().click()

/** Chooses a folder or a file with the buttons of the source step: the system's window is not opened, the answer it would give is. */
async function pick(page, kind, chosen) {
  const endpoint = kind === 'file' ? '**/api/fs/pick-zip' : '**/api/fs/pick-directory'
  await page.route(endpoint, (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ path: chosen }) }))
  await page.getByRole('button', { name: kind === 'file' ? /^select file$/i : /^select folder$/i }).click()
  await page.unroute(endpoint)
}

/** A repository card of "Where do you want to publish it?" */
const card = (page, title) => page.getByRole('button', { name: new RegExp(title, 'i') }).first()

// What the live view and the final screen show: a publication of three repositories, in the order of the run.
const REPO_URL = { zenodo: 'https://sandbox.zenodo.org/records/8241234', hfh: 'https://huggingface.co/datasets/wildintel/examplecameratrapsurvey', gbif: 'https://www.gbif.org/dataset/9b6c1f3e-0d2a-4b7e-8c1a-5e6f7a8b9c0d' }
const finishedRepo = (repo) => ({
  status: 'done', stage: 'done', error: null, repo_url: REPO_URL[repo],
  doi: repo === 'zenodo' ? '10.5281/zenodo.8241234' : repo === 'gbif' ? '10.15468/example' : null, pid: null,
  output_dir: `${WORK}/exports/${repo}`,
})

async function installMocks(page) {
  const json = (route, body) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
  // A token cannot be tested without an account.
  await page.route('**/api/*/test-token', (route) => json(route, { ok: true, username: 'wildintel', version_conflict: false }))
  // What an earlier publication of the dataset would answer when a new version is published.
  const earlier = { id: '8241234', title: 'Example Camera Trap Survey', version: '0.9', published: '2026-09-14' }
  await page.route('**/api/zenodo/depositions', (route) => json(route, [earlier]))
  await page.route('**/api/publish/previous-version', (route) => json(route, {
    title: earlier.title, version: earlier.version, warnings: [],
    hfh: { repo_id: 'wildintel/examplecameratrapsurvey', url: 'https://huggingface.co/datasets/wildintel/examplecameratrapsurvey', version: '0.9' },
    zenodo: { record_id: earlier.id, environment: 'sandbox', url: 'https://sandbox.zenodo.org/records/8241234', doi: '10.5072/zenodo.8241234', title: earlier.title, version: '0.9' },
  }))
  // The live view and the final screen of a real publication.
  let polls = 0
  await page.route('**/api/publish/start', (route) => json(route, { task_id: 'docs-demo' }))
  await page.route('**/api/publish/docs-demo', (route) => {
    polls += 1
    const running = polls < 3
    return json(route, {
      status: running ? 'running' : 'done', error: null, dry_run: false,
      repos: running
        ? {
            hfh: { status: 'running', stage: 'uploading', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
            gbif: { status: 'pending', stage: 'preparing', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
            zenodo: { status: 'pending', stage: 'preparing', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
          }
        : { hfh: finishedRepo('hfh'), gbif: finishedRepo('gbif'), zenodo: finishedRepo('zenodo') },
    })
  })
}

async function walk(browser) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  await installMocks(page)
  // When a step cannot be done, what was on screen helps to see why.
  page.setDefaultTimeout(20_000)
  await page.goto(BASE_URL)
  await click(page, /get started/i)

  // 1. Product type
  await page.getByText('Camtrap DP', { exact: true }).click()
  await shot(page, 'camtrapdp-product-type.png')
  await click(page, /^continue/i)

  // 2. Source: the three ways, then the package read from a folder, its checks and the results
  await shot(page, 'camtrapdp-source.png')
  await page.getByText('Folder, zip or URL', { exact: true }).first().click()
  await pick(page, 'folder', PACKAGE)
  await page.getByText('Package read.').waitFor()
  await shot(page, 'camtrapdp-source-local.png')
  await click(page, /continue to the checks/i)
  await page.getByRole('button', { name: /run checks/i }).waitFor()
  await shot(page, 'camtrapdp-source-checks.png')
  await click(page, /run checks/i)
  await page.getByRole('button', { name: /continue to the metadata/i }).waitFor()
  await shot(page, 'camtrapdp-source-results.png')
  await click(page, /continue to the metadata/i)

  // 3. Metadata: images to a public repository? new or new version? review
  await page.getByText(/^No — /).first().click()
  await shot(page, 'camtrapdp-metadata-kind.png')
  await page.getByText('New version of an existing dataset', { exact: true }).click()
  await click(page, /^continue/i)
  await page.getByLabel('Previous publication ID').or(page.getByLabel(/identifier/i)).first().waitFor()
  await page.getByText('Zenodo', { exact: true }).first().click()
  await click(page, /list what i published here/i)
  await page.getByText(earlier_title()).first().waitFor()
  await shot(page, 'camtrapdp-previous-list.png')
  await page.getByText(earlier_title()).first().click()
  await page.getByText(/previous publication found/i).first().waitFor()
  await shot(page, 'camtrapdp-previous-found.png')
  // ... and then, the path of this walk: a new dataset.
  await page.getByRole('button', { name: /edit what are you publishing/i }).click()
  await page.getByText('New dataset', { exact: true }).click()
  await click(page, /^continue/i)
  await page.getByText('Review metadata').first().waitFor()
  await page.getByLabel('Title').waitFor()
  await shot(page, 'camtrapdp-review-metadata.png')
  await page.getByText('Anonymize deployment coordinates').first().scrollIntoViewIfNeeded()
  await click(page, /^continue/i)

  // 4. Package
  await page.getByText('Package ready').waitFor()
  await shot(page, 'camtrapdp-package.png')
  await click(page, /^next$/i)

  // 5. Publish: repositories and order (GBIF is mandatory; Hugging Face Hub and Zenodo are added)
  await card(page, 'Hugging Face Hub').click()
  await card(page, 'Zenodo').click()
  await shot(page, 'camtrapdp-publish-repos.png')
  await click(page, /continue to the publish order/i)
  await shot(page, 'camtrapdp-publish-order.png')
  await click(page, /set the settings/i)

  // 6. Settings of each repository (the tokens come from the settings; "Test token" is simulated)
  await page.getByText('What gets uploaded').first().waitFor()
  await shot(page, 'camtrapdp-settings-hfh.png')
  await click(page, /^continue/i)
  await page.getByText('Archive URL').waitFor()
  await shot(page, 'camtrapdp-settings-gbif.png')
  await click(page, /^continue/i)
  await page.getByText('Archive size limit (GiB)').waitFor()
  await shot(page, 'camtrapdp-settings-zenodo.png')
  await click(page, /^continue/i)

  // 7. Review and publish: the live view and the final screen are simulated
  // The step is locked until every repository is reviewed: its button says when it is open.
  await page.getByRole('button', { name: /start (publishing|practice run)/i }).waitFor()
  await page.getByRole('heading', { name: 'Review and publish' }).scrollIntoViewIfNeeded()
  await shot(page, 'camtrapdp-publish-ready.png')
  await click(page, /start publishing/i)
  await page.getByText('Publishing to').waitFor()
  await shot(page, 'camtrapdp-publishing.png')
  await page.getByText('All done!').waitFor({ timeout: 30_000 })
  await shot(page, 'camtrapdp-done.png')
  await page.close()
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true })
  await rm(WORK, { recursive: true, force: true })
  await mkdir(path.join(HOME, '.config', 'wildintel-publisher'), { recursive: true })
  await writeFile(path.join(HOME, '.config', 'wildintel-publisher', 'settings.toml'), SETTINGS)
  await cp(path.join(REPO, 'examples/camtrapdp/basic'), PACKAGE, { recursive: true })

  console.log(`Starting the backend on ${BASE_URL} (home: ${HOME}) ...`)
  const env = { ...process.env, HOME, XDG_CONFIG_HOME: path.join(HOME, '.config'), XDG_STATE_HOME: path.join(HOME, '.local/state'), APPDATA: path.join(HOME, 'AppData') }
  const server = spawn(PYTHON, ['-c', SERVER], { cwd: REPO, env, stdio: ['ignore', 'inherit', 'inherit'] })
  try {
    await waitForServer(`${BASE_URL}/api/version`)
    const browser = await chromium.launch({ channel: 'chrome' })
    console.log('Walking the wizard ...')
    await walk(browser).catch(async (err) => {
      const pages = browser.contexts().flatMap((c) => c.pages())
      if (process.env.SCREENSHOTS_DEBUG && pages[0]) await pages[0].screenshot({ path: process.env.SCREENSHOTS_DEBUG, fullPage: true })
      throw err
    })
    await browser.close()
    console.log(`\nDone — screenshots written to ${OUT_DIR}`)
  } finally {
    server.kill()
    await rm(WORK, { recursive: true, force: true })
  }
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
