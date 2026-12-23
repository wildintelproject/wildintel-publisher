#!/usr/bin/env node
/**
 * Regenerates the screenshots of the Software Application walkthrough (docs/guide-web-software.md): docs/img/web/software-*.png.
 *
 * Unlike generate-screenshots.mjs (a mocked backend), this one walks the REAL app: it starts the backend on its own port,
 * with a throwaway home folder (so no settings, no tokens and no earlier sessions of yours are touched), serves the built
 * frontend from it, and drives it with Playwright and the system Chrome. The software is the example of
 * examples/software/full: make_repos.py makes a git repository of it, and a small local git server (serve-git-repos.py)
 * serves it over HTTP, because the wizard clones from the address of a repository.
 *
 * Nothing is sent anywhere. Only two things are simulated, because they would need a real account: the "Test token"
 * buttons, and the last part of a real publication (the live view and the final screen). A practice run is NOT simulated.
 *
 * Usage (from frontend/):  npm run build && npm run screenshots:software
 * Needs: Playwright, Chrome, and the Python environment of the project (set PYTHON to use another interpreter).
 */
import { chromium } from 'playwright'
import { spawn } from 'node:child_process'
import { mkdir, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO = path.resolve(__dirname, '../..')
const OUT_DIR = path.join(REPO, 'docs/img/web')
const PORT = Number(process.env.SCREENSHOTS_PORT ?? 8799)
const BASE_URL = `http://127.0.0.1:${PORT}`
const WORK = '/tmp/wildintel-docs-software'
const HOME = path.join(WORK, 'home')
const REPOS = path.join(WORK, 'repos')
const GIT_PORT = Number(process.env.SCREENSHOTS_GIT_PORT ?? 8797)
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

const earlier_title = () => 'Example Shape Counter'
const click = (page, name) => page.getByRole('button', { name }).first().click()

/** A repository card of "Where do you want to publish it?" */
const card = (page, title) => page.getByRole('button', { name: new RegExp(title, 'i') }).first()

// What the live view and the final screen show: a publication of three repositories, in the order of the run.
const REPO_URL = { zenodo: 'https://sandbox.zenodo.org/records/8241234', b2share: 'https://trng-b2share.eudat.eu/records/8f1a2b3c4d5e' }
const finishedRepo = (repo) => ({
  status: 'done', stage: 'done', error: null, repo_url: REPO_URL[repo],
  doi: repo === 'zenodo' ? '10.5281/zenodo.8241234' : null, pid: repo === 'b2share' ? '11304/8f1a2b3c-4d5e' : null,
  output_dir: `${WORK}/exports/${repo}`,
})

async function installMocks(page) {
  const json = (route, body) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
  // A token cannot be tested without an account.
  await page.route('**/api/*/test-token', (route) => json(route, { ok: true, username: 'wildintel', version_conflict: false }))
  // What an earlier publication of the dataset would answer when a new version is published.
  const earlier = { id: '8241234', title: 'Example Shape Counter', version: '0.9', published: '2026-09-14' }
  await page.route('**/api/zenodo/depositions', (route) => json(route, [earlier]))
  await page.route('**/api/publish/previous-version', (route) => json(route, {
    title: earlier.title, version: earlier.version, warnings: [],
    hfh: { repo_id: 'wildintel/shape-counter', url: 'https://huggingface.co/wildintel/shape-counter', version: '0.9' },
    zenodo: { record_id: earlier.id, environment: 'sandbox', url: 'https://sandbox.zenodo.org/records/8241234', doi: '10.5072/zenodo.8241234', title: earlier.title, version: '0.9' },
    b2share: { record_id: '8f1a2b3c4d5e', environment: 'sandbox', url: 'https://trng-b2share.eudat.eu/records/8f1a2b3c4d5e', title: earlier.title, version: '0.9' },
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
            zenodo: { status: 'running', stage: 'uploading', error: null, repo_url: null, doi: '10.5281/zenodo.8241234', pid: null, output_dir: null },
            hfh: { status: 'pending', stage: 'preparing', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
            b2share: { status: 'pending', stage: 'preparing', error: null, repo_url: null, doi: null, pid: null, output_dir: null },
          }
        : { zenodo: finishedRepo('zenodo'), hfh: finishedRepo('hfh'), b2share: finishedRepo('b2share') },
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
  await page.getByText('Software Application', { exact: true }).click()
  await shot(page, 'software-product-type.png')
  await click(page, /^continue/i)

  // 2. Source: one box; the address of a git repository is cloned (an address of a zip, a folder or a zip are copied), then the
  // checks and their results
  await page.getByLabel(/import from a url/i).fill(`http://127.0.0.1:${GIT_PORT}/full/.git`)
  await click(page, /^import$/i)
  await page.getByText('Application read.').waitFor({ timeout: 60_000 })
  await shot(page, 'software-source.png')
  await click(page, /continue to the checks/i)
  await page.getByRole('button', { name: /run checks/i }).waitFor()
  await shot(page, 'software-source-checks.png')
  await click(page, /run checks/i)
  await page.getByRole('button', { name: /continue to the metadata/i }).waitFor()
  await shot(page, 'software-source-results.png')
  await click(page, /continue to the metadata/i)

  // 3. Metadata: new or new version
  await page.getByText('New dataset', { exact: true }).waitFor()
  await shot(page, 'software-metadata-kind.png')
  // A new version first, for the two screenshots of "Find the previous publication" ...
  await page.getByText('New version of an existing dataset', { exact: true }).click()
  await click(page, /list what i published here/i)
  await page.getByText(earlier_title()).first().waitFor()
  await shot(page, 'software-previous-list.png')
  await page.getByText(earlier_title()).first().click()
  await page.getByText(/previous publication found|found/i).first().waitFor()
  await shot(page, 'software-previous-found.png')
  // ... and then, the path of this walk: a new dataset.
  await page.getByText('New dataset', { exact: true }).click()
  await click(page, /^continue/i)

  // 4. Package: the clone, the tag and the description
  await page.getByText('Package ready').waitFor()
  await page.getByText(/Checked out tag/).waitFor()
  await shot(page, 'software-package.png')
  for (const [file, tab] of [['credits', /credits & rights/i], ['related', /funding & related works/i]]) {
    await page.getByRole('tab', { name: tab }).click()
    await page.keyboard.press('Escape')
    await page.evaluate(() => document.activeElement?.blur())
    await shot(page, `software-describe-${file}.png`)
  }
  await click(page, /save the metadata/i)
  await page.waitForTimeout(800)
  await click(page, /^next$/i)

  // 4. Publish: repositories and order
  await card(page, 'B2SHARE').click()
  await shot(page, 'software-publish-repos.png')
  await click(page, /continue to the publish order/i)
  await shot(page, 'software-publish-order.png')
  await click(page, /set the settings/i)

  // 5. Settings of each repository (the tokens come from the settings; "Test token" is simulated)
  await shot(page, 'software-publish-settings.png')
  for (let i = 0; i < 2; i++) {
    const name = page.getByLabel('Repository name')
    if (await name.isVisible().catch(() => false)) await name.fill('shape-counter')
    const next = page.getByRole('button', { name: /^continue/i }).first()
    await next.waitFor()
    if (await next.isEnabled()) await next.click()
    await page.waitForTimeout(500)
  }

  // 6. Review and publish: a real run first (the live view and the final screen are simulated) ...
  // The step is locked until every repository is reviewed: its button says when it is open.
  await page.getByRole('button', { name: /start (publishing|practice run)/i }).waitFor()
  await page.getByRole('heading', { name: 'Review and publish' }).scrollIntoViewIfNeeded()
  await shot(page, 'software-publish-ready.png')
  await click(page, /start publishing/i)
  await page.getByText('Publishing to').waitFor()
  await shot(page, 'software-publishing.png')
  await page.getByText('All done!').waitFor({ timeout: 30_000 })
  await shot(page, 'software-done.png')
  await page.close()
}

let gitServer
async function main() {
  await mkdir(OUT_DIR, { recursive: true })
  await rm(WORK, { recursive: true, force: true })
  await mkdir(path.join(HOME, '.config', 'wildintel-publisher'), { recursive: true })
  await writeFile(path.join(HOME, '.config', 'wildintel-publisher', 'settings.toml'), SETTINGS)
  await new Promise((res, rej) => spawn(PYTHON, ['examples/software/make_repos.py', REPOS], { cwd: REPO, stdio: 'ignore' }).on('exit', (c) => (c === 0 ? res() : rej(new Error('make_repos.py failed')))))
  gitServer = spawn(PYTHON, [path.join(__dirname, 'serve-git-repos.py'), REPOS, String(GIT_PORT)], { stdio: 'ignore' })
  await new Promise((r) => setTimeout(r, 800))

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
    gitServer?.kill()
    await rm(WORK, { recursive: true, force: true })
  }
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
