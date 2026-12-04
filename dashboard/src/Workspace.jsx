import { useState } from 'react'

export const SECTIONS = [
  ['overview', 'Overview'],
  ['battle', 'Battle'],
  ['evidence', 'Evidence'],
  ['aireasoning', 'AI Reasoning'],
  ['history', 'History'],
]
export const SECTION_IDS = SECTIONS.map(([id]) => id)

export const DETECTOR_PROFILES = {
  default: 'Default detector',
  'multi-session': 'Multi-session candidate',
}

const ATTACKS = [
  'network-latency', 'pod-kill', 'pod-failure', 'network-loss', 'network-partition',
  'cpu-stress', 'memory-stress',
]
const TARGETS = [
  'payment-service', 'order-service', 'cart-service', 'product-service',
  'user-service', 'redis', 'postgres',
]

const GLYPHS = {
  brand: 'M3 7 12 2l9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v5',
  refresh: 'M20 7v5h-5M4 17v-5h5M5 10a7.2 7.2 0 0 1 12-5l3 3M19 14a7.2 7.2 0 0 1-12 5l-3-3',
  shield: 'M12 22s7-3 7-10V5l-7-3-7 3v7c0 7 7 10 7 10Zm-3-10 2 2 4-4',
  score: 'M4 19a9 9 0 1 1 16 0H4Zm8-4 4-4M8 11h.01M12 8h.01',
  pulse: 'M2 12h5l3-8 4 16 3-8h5',
  timer: 'M9 2h6m-3 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16Zm0 3v5l3 2',
  play: 'M8 5v14l11-7L8 5Z',
  book: 'M12 6C9 4 6 4 3 5v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1Zm0 0v14',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 4 4',
  download: 'M6 3h8l4 4v14H6V3Zm8 0v5h4M9 13h6m-6 4h6',
  copy: 'M8 8h12v12H8V8Zm8-2V4H4v12h2',
}

export function Glyph({ name, size = 19 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={GLYPHS[name]} />
  </svg>
}

export function Header({ activeSection, labMode, running, refreshing, onRefresh }) {
  const status = running ? 'running' : labMode
  const labLabel = {
    ready: 'Lab ready', replay: 'Replay mode', offline: 'API offline',
    checking: 'Checking lab', running: 'Running', demo: 'Portfolio demo',
  }[status]
  return <header className="site-header">
    <div className="site-header-inner">
      <a className="brand" href="#overview" aria-label="ChaosArena overview">
        <span className="brandmark"><Glyph name="brand" size={22} /></span>
        <span className="brandname">Chaos<span>Arena</span></span>
      </a>
      <nav className="nav" aria-label="Primary navigation">
        {SECTIONS.map(([id, name]) => <a href={`#${id}`} key={id}
          className={activeSection === id ? 'active' : undefined}
          aria-current={activeSection === id ? 'location' : undefined}>{name}</a>)}
      </nav>
      <div className="header-controls">
        <span className={`lab-status lab-status--${status}`} title={status === 'replay' ? 'API connected · lab not ready' : undefined}>
          <i aria-hidden="true" />{labLabel}
        </span>
        {onRefresh && <button className="icon-button" type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh dashboard" title="Refresh dashboard">
          <Glyph name="refresh" size={18} />
        </button>}
      </div>
    </div>
  </header>
}

export function SectionHeading({ title, description, children }) {
  return <div className="sectionheading">
    <div><h2>{title}</h2><p>{description}</p></div>
    {children && <div className="section-meta">{children}</div>}
  </div>
}

export function Panel({ title, subtitle, children, className = '' }) {
  return <div className={`panel ${className}`}>
    <div className="panelheader">
      <h3>{title}</h3>
      {subtitle && <small>{subtitle}</small>}
    </div>
    {children}
  </div>
}

export function Overview({ metrics, scenario, saved, demo }) {
  return <section className="section overview" id="overview" aria-labelledby="page-title">
    <div className="hero">
      <div className="hero-content">
        <p className="hero-kicker">Chaos engineering lab</p>
        <h1 id="page-title">Resilience<br /><span>under pressure.</span></h1>
        <p className="hero-description">Run controlled faults, measure recovery, and see the evidence behind every release decision.</p>
        <div className="hero-actions">
          <a className="btn" href="#battle"><Glyph name={demo ? 'book' : 'play'} size={17} />{demo ? 'View recorded battle' : 'Configure a battle'}</a>
          <a className="btnsub" href="#evidence"><Glyph name="book" size={17} />Explore evidence</a>
        </div>
      </div>
      {scenario && <div className="hero-scenario">
        <span>{saved ? 'Recorded scenario' : 'Latest experiment'}</span>
        <strong>{scenario}</strong>
      </div>}
    </div>
    <dl className="kpi-grid" aria-label="Latest release metrics">
      {metrics.map(({ label, value, detail, icon, tone }) => <div className="kpi" key={label}>
        <dt>{label}<Glyph name={icon} size={19} /></dt>
        <dd className={`kpi-number ${tone || ''}`}>{value}</dd>
        <dd className="kpi-detail">{detail}</dd>
      </div>)}
    </dl>
  </section>
}

function Field({ name, label, value, onChange, options, min, max, optional = false, placeholder }) {
  return <div className="field">
    <label htmlFor={name}>{label}{optional && <span>Optional</span>}</label>
    {options ? <select id={name} value={value} onChange={e => onChange(name, e.target.value)}>
      {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select> : <input id={name} type={min == null ? 'text' : 'number'} min={min} max={max}
      step={min == null ? undefined : 1} required={!optional} placeholder={placeholder} value={value}
      onChange={e => onChange(name, min == null || e.target.value === '' ? e.target.value : e.target.valueAsNumber)} />}
  </div>
}

export function BattleForm({ form, setForm, onRun, running, labMode }) {
  const update = (name, value) => setForm(previous => ({ ...previous, [name]: value }))
  const field = (name, label, props) => <Field name={name} label={label} value={form[name]} onChange={update} {...props} />
  const needsLab = labMode !== 'ready'
  const hint = {
    ready: 'This experiment runs in shop-test.',
    replay: 'Start the local Kind lab to run an experiment.',
    offline: 'Start the gate API and Kind lab to run an experiment.',
    checking: 'Checking the local lab.',
    demo: 'This demo shows recorded experiments.',
  }[labMode]
  return <Panel title="Run a battle" subtitle="shop-test">
    <form className="cardbody battle-form" onSubmit={onRun}>
      <fieldset className="battle-inputs" disabled={labMode === 'demo' || running} aria-label="Battle settings">
        <div className="fields">
          {field('attack', 'Fault', { options: ATTACKS.map(value => [value, value]) })}
          {field('target', 'Target', { options: TARGETS.map(value => [value, value]) })}
          {field('version', 'Release version')}
          {field('detector', 'Detector', { options: Object.entries(DETECTOR_PROFILES) })}
        </div>
        <div className="three">
          {field('duration', 'Duration (s)', { min: 1, max: 300 })}
          {field('settle', 'Settle (s)', { min: 0, max: 180 })}
          {field('threshold', 'Score cutoff', { min: 0, max: 100 })}
        </div>
        {field('maxRecoverySeconds', 'Recovery limit in seconds', { min: 1, optional: true, placeholder: 'No limit' })}
        <label className="aiflag" htmlFor="aiEnabled">
          <span><strong>AI battle</strong><small>Generate Groq and Gemini advisory notes after the run.</small></span>
          <input id="aiEnabled" type="checkbox" checked={form.aiEnabled} onChange={e => update('aiEnabled', e.target.checked)} />
        </label>
      </fieldset>
      <div className="actions">
        <p>{hint}</p>
        <button className="btn" type="submit" disabled={running || needsLab}>
          <Glyph name="play" size={17} />{running ? 'Running experiment…' : 'Run battle'}
        </button>
      </div>
    </form>
  </Panel>
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function decisionTime(value) {
  const date = new Date(value || '')
  return Number.isNaN(date.getTime()) ? null : dateFormat.format(date)
}

export function DecisionHistory({ items, loading, error, runId, grade, onOpen }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('ALL')
  const term = query.trim().toLowerCase()
  const filtered = items.filter(row => (filter === 'ALL' || row.verdict === filter)
    && [row.version, row.attack, row.target, row.verdict, row.score, DETECTOR_PROFILES[row.detector_profile]].join(' ').toLowerCase().includes(term))

  return <div className="panel history-panel">
    <div className="history-tools">
      <label className="search-field">
        <Glyph name="search" size={18} />
        <input className="search" value={query} onChange={e => setQuery(e.target.value)}
          aria-label="Search decisions" placeholder="Search release, fault, or detector" />
      </label>
      <div className="filters" aria-label="Filter by verdict">
        {Object.entries({ ALL: 'All', PROMOTE: 'Promote', BLOCK: 'Block' }).map(([value, label]) =>
          <button type="button" key={value} aria-pressed={filter === value} onClick={() => setFilter(value)}>{label}</button>)}
      </div>
    </div>
    {filtered.length > 0 && <div className="tablewrap" tabIndex={0} aria-label="Decision history table">
      <table className="history-table">
        <thead><tr>{['Release', 'Fault', 'Target', 'Detector', 'Score', 'Grade', 'Decision'].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
        <tbody>{filtered.map((row, index) => {
          const time = decisionTime(row.evaluated_at)
          const version = row.version ?? 'Untitled release'
          return <tr key={row.detail_id ?? row.run_id ?? `${row.version}-${index}`}>
          <th scope="row">
            <button className="history-open" type="button" onClick={() => onOpen(row)} aria-label={time ? `Open ${version}, ${time}` : `Open ${version}`}>{version}</button>
            {time ? <time className="history-timestamp" dateTime={row.evaluated_at}>{time}</time> : <span className="history-timestamp">Time not recorded</span>}
            {runId && row.run_id === runId && <span className="history-current">Viewing</span>}
          </th>
          <td>{row.attack ?? '—'}</td>
          <td>{row.target ?? '—'}</td>
          <td>{DETECTOR_PROFILES[row.detector_profile] ?? 'Not recorded'}</td>
          <td className="mono">{row.score ?? '—'}</td>
          <td className="mono">{row.grade ?? (Number.isFinite(row.score) ? grade(row.score) : '—')}</td>
          <td><span className={`pill ${row.verdict === 'PROMOTE' ? 'promote' : row.verdict === 'BLOCK' ? 'block' : ''}`}>{row.verdict ?? '—'}</span></td>
        </tr>})}</tbody>
      </table>
    </div>}
    {loading && !items.length ? <p className="state">Loading decision history…</p>
      : error ? <p className="state error">History unavailable: {error}</p>
      : !filtered.length && <p className="state">{items.length ? 'No matching decisions.' : 'No decisions recorded.'}</p>}
  </div>
}
