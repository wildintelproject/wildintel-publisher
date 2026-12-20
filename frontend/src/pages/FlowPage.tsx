import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import Notice from '../components/Notice'
import { PAGE_CLASS, PageTitle } from '../components/PageBar'
import { ComparisonNotice } from '../components/RecordNotices'
import { TRAIL_ICONS, usePageTrail } from '../components/Trail'
import { REPO_NAMES } from '../publications'
import type { Flow, FlowDecisions, FlowStep, FlowStepStatus, PublicationRecord } from '../types'

const inputClass = 'px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100'
const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'
const btnPrimary = 'px-4 py-2 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors disabled:opacity-40'

const PREPARATION = [
  ['source', 'Read the dataset'], ['checks', 'Check'], ['previous', 'Find the last version'],
  ['metadata', 'Metadata'], ['destinations', 'Destinations'],
] as const

const STATUS: Record<FlowStepStatus, { mark: string; text: string; tone: string }> = {
  pending: { mark: '○', text: 'Pending', tone: 'border-zinc-300 dark:border-zinc-700 text-zinc-500' },
  running: { mark: '…', text: 'Running', tone: 'border-blue-500 text-blue-600 dark:text-blue-400' },
  ok: { mark: '✓', text: 'Done', tone: 'border-emerald-500 text-emerald-700 dark:text-emerald-400' },
  warning: { mark: '!', text: 'Done with warnings', tone: 'border-amber-500 text-amber-700 dark:text-amber-400' },
  waiting: { mark: '⏸', text: 'Waiting for you', tone: 'border-amber-500 text-amber-700 dark:text-amber-400' },
  failed: { mark: '✗', text: 'Failed', tone: 'border-red-500 text-red-700 dark:text-red-400' },
}

type Publication = Awaited<ReturnType<typeof api.publishAllStatus>>

/** One box of the flow. */
function Node({ name, status, children }: { name: string; status: FlowStepStatus; children?: React.ReactNode }) {
  const look = STATUS[status]
  return (
    <li aria-label={`${name}: ${look.text}`} className={`rounded-lg border-2 px-4 py-3 ${look.tone}`}>
      <p className="text-sm font-semibold"><span aria-hidden="true" className="mr-2">{look.mark}</span>{name}</p>
      <div className="text-sm text-zinc-600 dark:text-zinc-400 break-words">{children}</div>
    </li>
  )
}

/** The stages of a publication in the order a repository goes through them. */
const UPLOADED = ['uploaded', 'finalizing', 'finalized', 'releasing', 'done']
const CROSSED = ['finalizing', 'finalized', 'releasing', 'done']

function publicationSteps(flow: Flow, publication: Publication) {
  const repos = flow.targets.map((t) => ({ ...t, state: publication.repos?.[t.repo] }))
  const failed = publication.status === 'error' || publication.status === 'cancelled'
  const uploads = repos.map(({ repo, state }) => {
    const stage = state?.stage ?? ''
    const status: FlowStepStatus = state?.status === 'error' ? 'failed'
      : UPLOADED.includes(stage) ? 'ok' : state?.status === 'running' ? 'running' : 'pending'
    return { name: `Upload to ${REPO_NAMES[repo]}`, status, message: state?.error ?? (status === 'running' ? stage : '') }
  })
  const allUploaded = uploads.every((u) => u.status === 'ok')
  const crossed = repos.some(({ state }) => CROSSED.includes(state?.stage ?? ''))
  const released = publication.status === 'done' && repos.every(({ state }) => state?.status === 'done')
  const cross: FlowStepStatus = crossed || released ? 'ok' : allUploaded ? (failed ? 'failed' : 'running') : 'pending'
  const release: FlowStepStatus = released ? 'ok' : crossed ? (failed ? 'failed' : 'running') : 'pending'
  const record: FlowStepStatus = publication.record_error ? 'failed'
    : publication.dry_run || !released ? 'pending' : publication.record_id ? 'ok' : 'running'
  return [
    ...uploads,
    { name: 'Cross the DOIs', status: cross, message: '' },
    { name: publication.dry_run ? 'Release (simulated)' : 'Release', status: release, message: '' },
    { name: 'Record', status: record, message: publication.record_error ?? (publication.dry_run ? 'A dry run is not recorded.' : '') },
  ]
}

interface Props {
  record: PublicationRecord
  onClose: () => void
  /** Leaves the flow for the assistant, for what the flow cannot do. */
  onAssistant: (record: PublicationRecord) => void
}

/** A new version of a record, published the way the last one was: each step is shown, and nothing is published until confirmed. */
export default function FlowPage({ record, onClose, onAssistant }: Props) {
  usePageTrail({ title: 'Repeat', icon: TRAIL_ICONS.publish, description: `A new version of ${record.title}` })
  const [flow, setFlow] = useState<Flow | null>(null)
  const [publication, setPublication] = useState<Publication | null>(null)
  const [taskId, setTaskId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tokens, setTokens] = useState<Record<string, string>>({})
  const [dryRun, setDryRun] = useState(false)
  const [path, setPath] = useState('')
  const [version, setVersion] = useState('')
  const [busy, setBusy] = useState(false)
  const started = useRef(false)

  const start = useCallback(async (decisions: FlowDecisions = {}) => {
    setError(null)
    setPublication(null)
    setTaskId(null)
    try {
      const opened = await api.openFlow(record.id, decisions)
      setFlow(opened)
      setPath(opened.path)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The flow could not be started.')
    }
  }, [record.id])

  useEffect(() => {
    if (started.current) return // development mode mounts twice, and one flow is enough
    started.current = true
    void start()
  }, [start])

  // The preparation, followed until it stops.
  useEffect(() => {
    if (!flow?.running) return
    const timer = setTimeout(() => {
      api.getFlow(flow.flow_id).then((next) => {
        setFlow(next)
        if (!next.running && next.version) setVersion(next.version)
      }).catch((e) => setError(e instanceof Error ? e.message : 'The flow could not be followed.'))
    }, 700)
    return () => clearTimeout(timer)
  }, [flow])

  // The publication, once confirmed.
  const publishing = taskId !== null && (publication === null || publication.status === 'running'
    // The record is written just after the run says it is done.
    || (publication.status === 'done' && !publication.dry_run && !publication.record_id && !publication.record_error))
  useEffect(() => {
    if (!taskId || !publishing) return
    const timer = setTimeout(() => {
      api.publishAllStatus(taskId).then(setPublication)
        .catch((e) => setError(e instanceof Error ? e.message : 'The publication could not be followed.'))
    }, publication ? 1500 : 0)
    return () => clearTimeout(timer)
  }, [taskId, publication, publishing])

  /** Runs the steps again with one more decision, keeping the ones already taken. */
  function decide(decisions: FlowDecisions) {
    if (!flow) return
    void start({
      flow_id: flow.flow_id, path: flow.path, resolved: flow.resolved,
      ...(version && version !== flow.version ? { version } : {}), ...decisions,
    })
  }

  async function confirm() {
    if (!flow) return
    setBusy(true)
    setError(null)
    try {
      const { task_id } = await api.confirmFlow(flow.flow_id, tokens, dryRun)
      setTaskId(task_id)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'It could not be published.')
    } finally {
      setBusy(false)
    }
  }

  async function close() {
    // What was prepared and not published is of no further use.
    if (flow && !taskId) await api.cancelFlow(flow.flow_id).catch(() => {})
    onClose()
  }

  const steps: Flow['steps'] | null = flow?.steps ?? null
  const conflicts = steps?.metadata?.conflicts ?? []
  const stopped = flow && !flow.running && !flow.ready
  const failedPublication = publication && (publication.status === 'error' || publication.status === 'cancelled')

  function detail(name: keyof Flow['steps'], step: FlowStep) {
    return (
      <>
        <p>{step.message}</p>
        {step.report_id && (
          <p><a className="underline underline-offset-2" href={api.reportUrl(step.report_id, 'csv')} download>Download the report</a></p>
        )}
        {name === 'source' && step.status === 'failed' && (
          <div className="mt-2 flex flex-wrap gap-2">
            <input aria-label="Folder, zip file or URL" className={`${inputClass} min-w-[16rem] flex-1 font-mono`} value={path} onChange={(e) => setPath(e.target.value)} />
            <button type="button" className={btnOutline} onClick={() => decide({ path })}>Read this one</button>
          </div>
        )}
      </>
    )
  }

  return (
    <div className={PAGE_CLASS}>
      <PageTitle title={`New version of ${record.title}`} description="Published the way the last version was. Nothing is published until you confirm."
                 actions={<button type="button" className={btnOutline} disabled={publishing} onClick={() => void close()}>Close</button>} />
      {error && <Notice kind="error" role="alert" className="mb-4">{error}</Notice>}

      <ol aria-label="Flow" className="m-0 list-none space-y-2 p-0">
        {steps && PREPARATION.map(([name, label]) => { const step = steps[name]; return step && <Node key={name} name={label} status={step.status}>{detail(name, step)}</Node> })}
        {flow && publication && publicationSteps(flow, publication).map((s) => <Node key={s.name} name={s.name} status={s.status}>{s.message}</Node>)}
      </ol>

      {flow && !flow.running && conflicts.length > 0 && (
        <div className="mt-4 space-y-2">
          {conflicts.map((c) => (
            <Notice key={c.field} kind="warning" role="status" action={
              <span className="flex gap-2">
                <button type="button" className={btnOutline} onClick={() => decide({ resolved: { ...flow.resolved, [c.field]: 'mine' } })}>Keep mine</button>
                <button type="button" className={btnOutline} onClick={() => decide({ resolved: { ...flow.resolved, [c.field]: 'source' } })}>Use the source’s</button>
              </span>
            }>
              <strong>{c.field}</strong>: the source now says «{String(JSON.stringify(c.theirs))}»; yours is «{String(JSON.stringify(c.yours))}».
            </Notice>
          ))}
        </div>
      )}

      {flow && !flow.running && !taskId && (flow.ready || steps?.metadata?.status === 'waiting') && (
        <div className="mt-6 flex flex-wrap items-end gap-3">
          <label className="text-sm font-semibold">
            Version
            <input className={`${inputClass} ml-2 w-32 font-mono`} value={version} onChange={(e) => setVersion(e.target.value)} />
          </label>
          {version && version !== flow.version && <button type="button" className={btnOutline} onClick={() => decide({ version })}>Apply the version</button>}
          <span className="text-sm text-zinc-500 dark:text-zinc-400">Last published: {flow.previous_version ?? '(none)'}</span>
        </div>
      )}

      {flow?.ready && !flow.running && !taskId && (
        <section aria-label="Confirm" className="mt-4 space-y-4 rounded-xl border-2 border-zinc-300 dark:border-zinc-700 p-5">
          {flow.comparison && <ComparisonNotice comparison={flow.comparison} />}
          <p className="text-sm">
            To be published to {flow.targets.map((t) => `${REPO_NAMES[t.repo]}${t.environment ? ` (${t.environment})` : ''}`).join(', ')}.
          </p>
          {flow.needs_token.map((repo) => (
            <label key={repo} className="block text-sm font-semibold">
              {REPO_NAMES[repo as keyof typeof REPO_NAMES]} token
              <input type="password" className={`${inputClass} ml-2 w-72`} value={tokens[repo] ?? ''} disabled={dryRun}
                     onChange={(e) => setTokens((all) => ({ ...all, [repo]: e.target.value }))} />
            </label>
          ))}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />
            Dry run: go through everything without publishing
          </label>
          <button type="button" className={btnPrimary} onClick={() => void confirm()}
                  disabled={busy || version !== flow.version || (!dryRun && flow.needs_token.some((r) => !tokens[r]?.trim()))}>
            {dryRun ? `Try version ${flow.version}` : `Publish version ${flow.version}`}
          </button>
        </section>
      )}

      {failedPublication && (
        <Notice kind="error" role="alert" className="mt-4">
          The publication stopped{publication.error ? `: ${publication.error}` : '.'} What was already uploaded is kept: resume it from the unfinished sessions.
        </Notice>
      )}
      {publication?.status === 'done' && (
        <Notice kind="success" role="status" className="mt-4" action={
          publication.dry_run ? <button type="button" className={btnOutline} onClick={() => { setDryRun(false); void start() }}>Prepare it again, for real</button> : undefined
        }>
          {publication.dry_run ? 'The dry run finished: nothing was published.' : `Version ${flow?.version} published.`}
          {!publication.dry_run && Object.entries(publication.repos ?? {}).map(([repo, r]) => r.repo_url && (
            <a key={repo} className="ml-3 underline underline-offset-2" href={r.repo_url} target="_blank" rel="noopener noreferrer">{REPO_NAMES[repo as keyof typeof REPO_NAMES]}</a>
          ))}
        </Notice>
      )}

      {stopped && (
        <div className="mt-4 flex gap-2">
          <button type="button" className={btnOutline} onClick={() => decide({})}>Try again</button>
          <button type="button" className={btnOutline} onClick={() => { void api.cancelFlow(flow.flow_id).catch(() => {}); onAssistant(record) }}>Use the assistant instead</button>
        </div>
      )}
    </div>
  )
}
