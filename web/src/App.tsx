import { useEffect, useMemo, useState } from 'react'
import BugCard from './components/BugCard'
import HtmlViewer from './components/HtmlViewer'
import Links from './components/Links'
import MarkdownViewer from './components/MarkdownViewer'
import Pagination, { PAGE_SIZES } from './components/Pagination'
import type { FeedItem, Status } from './types'

const chip = 'cursor-pointer border px-1.5 py-0.5 font-mono text-xs'
const control = 'border border-zinc-700 bg-zinc-900 px-2 py-1.5 font-mono text-sm'
const unique = (values: string[]) => [...new Set(values)].sort()
const CHIP_LIMIT = 10
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

type Section = 'vulnerabilities' | 'news'
const SECTIONS: [Section, string][] = [
  ['vulnerabilities', 'index.json'],
  ['news', 'news.json'],
]

/** "2024-11-12" -> "12 Nov 2024", independent of the viewer's time zone. */
function dayLabel(date: string) {
  const [year, month, day] = date.split('-').map(Number)
  return `${day} ${MONTHS[month - 1]} ${year}`
}

function byDay(items: FeedItem[]) {
  const days = new Map<string, FeedItem[]>()
  for (const item of items) days.set(item.date, [...(days.get(item.date) ?? []), item])
  return [...days]
}

export default function App() {
  const [section, setSection] = useState<Section>(() =>
    location.hash === '#news' ? 'news' : 'vulnerabilities',
  )
  const [feeds, setFeeds] = useState<Partial<Record<Section, FeedItem[]>>>({})
  const items = feeds[section] ?? null
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [domain, setDomain] = useState('')
  const [category, setCategory] = useState('')
  const [allChips, setAllChips] = useState(false)
  const [status, setStatus] = useState<Status | null>(null)
  const [page, setPage] = useState(1)
  const [size, setSize] = useState(PAGE_SIZES[0])

  useEffect(() => {
    for (const [name, file] of SECTIONS) {
      fetch(`data/${file}`, { cache: 'no-cache' })
        .then((response) => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`)
          return response.json()
        })
        .then((loaded: FeedItem[]) => setFeeds((all) => ({ ...all, [name]: loaded })))
        .catch((e: Error) => setError(`${file}: ${e.message}`))
    }
    // Optional: the feed still works without a status file.
    fetch('data/status.json', { cache: 'no-cache' })
      .then((response) => (response.ok ? response.json() : null))
      .then(setStatus)
      .catch(() => {})
  }, [])

  const searchable = useMemo(
    () =>
      (items ?? []).map((item) => ({
        item,
        text: [item.title, item.summary, item.source, ...item.tags].join(' ').toLowerCase(),
      })),
    [items],
  )
  const inDomain = (items ?? []).filter((i) => !domain || i.domain === domain)
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean)
  const results = searchable
    .filter(
      ({ item, text }) =>
        (!domain || item.domain === domain) &&
        (!category || item.category === category) &&
        terms.every((term) => text.includes(term)),
    )
    .map(({ item }) => item)

  const total = Math.max(1, Math.ceil(results.length / size))
  const current = Math.min(page, total)
  const shown = results.slice((current - 1) * size, current * size)

  /** Any filter change returns to the first page. */
  const filter = (set: (value: string) => void) => (value: string) => {
    set(value)
    setPage(1)
  }

  const counts = new Map<string, number>()
  for (const item of inDomain) counts.set(item.category, (counts.get(item.category) ?? 0) + 1)
  const categories = unique([...counts.keys()])
  const chips = categories.filter((c, i) => allChips || i < CHIP_LIMIT || c === category)

  const age = status ? (Date.now() - Date.parse(status.last_run)) / 3_600_000 : 0
  const problems = status ? status.failed.map((name) => `Failed last run: ${name}`) : []
  if (age > 36) problems.unshift(`No ingestion for ${Math.floor(age)} hours: check the Actions tab.`)

  /** Each section has its own filters, so switching starts clean. */
  const open = (next: Section) => {
    setSection(next)
    history.replaceState(null, '', next === 'news' ? '#news' : location.pathname)
    setDomain('')
    setCategory('')
    setPage(1)
  }

  const pagination = (
    <Pagination
      page={current}
      total={total}
      size={size}
      onPage={setPage}
      onSize={(n) => {
        setSize(n)
        setPage(1)
      }}
    />
  )

  return (
    <main className="mx-auto max-w-4xl space-y-4 p-4 pb-16 lg:pb-4">
      <Links />
      <MarkdownViewer />
      <HtmlViewer />
      <header className="flex items-baseline justify-between border-b border-zinc-800 pb-2">
        <h1 className="font-mono text-xl font-bold text-emerald-400">
          <a
            href="https://github.com/cimerak/cimefeed"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:underline"
            title="View the repository on GitHub"
          >
            cime-feed
          </a>
        </h1>
        <span className="font-mono text-xs text-zinc-500">
          {results.length} / {items?.length ?? 0} items
          {status && ` · updated ${age < 1 ? 'under 1' : Math.floor(age)}h ago`}
        </span>
      </header>

      {problems.length > 0 && (
        <>
          {/* In the side margin on wide screens, the bottom corner on narrow ones. */}
          <button
            popoverTarget="problems"
            aria-label={`Feed problems: ${problems.length}`}
            title="Feed problems"
            className="fixed right-4 bottom-4 flex size-8 cursor-pointer items-center justify-center rounded-full border border-amber-800 bg-zinc-950 font-mono text-sm font-bold text-amber-300 lg:top-4 lg:bottom-auto"
          >
            !
            <span className="absolute -top-1 -right-1 rounded-full bg-amber-300 px-1 text-[10px] leading-4 text-zinc-950">
              {problems.length}
            </span>
          </button>
          <div
            id="problems"
            popover="auto"
            className="inset-auto right-4 bottom-14 max-h-[60vh] w-64 overflow-y-auto border border-amber-800 bg-zinc-950 p-3 font-mono text-xs text-amber-300 lg:top-14 lg:bottom-auto"
          >
            <ul className="space-y-1">
              {problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          </div>
        </>
      )}

      <nav className="flex gap-4 font-mono text-sm" aria-label="Section">
        {SECTIONS.map(([name]) => (
          <button
            key={name}
            aria-current={name === section ? 'page' : undefined}
            className={`cursor-pointer border-b-2 pb-1 capitalize ${name === section ? 'border-emerald-500 text-emerald-300' : 'border-transparent text-zinc-500'}`}
            onClick={() => open(name)}
          >
            {name}
          </button>
        ))}
      </nav>

      <div className="flex flex-wrap gap-2">
        <input
          type="search"
          autoFocus
          aria-label="Search"
          placeholder="Search title, summary, source, tags"
          className={`${control} min-w-60 flex-1`}
          value={query}
          onChange={(e) => filter(setQuery)(e.target.value)}
        />
        {section === 'vulnerabilities' && (
          <select
            aria-label="Domain"
            className={control}
            value={domain}
            onChange={(e) => {
              filter(setDomain)(e.target.value)
              setCategory('')
            }}
          >
            <option value="">All domains</option>
            {unique((items ?? []).map((i) => i.domain)).map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        )}
      </div>

      <div className="flex flex-wrap gap-1" role="group" aria-label="Category">
        {['', ...chips].map((c) => (
          <button
            key={c}
            aria-pressed={c === category}
            className={`${chip} ${c === category ? 'border-emerald-500 text-emerald-300' : 'border-zinc-800 text-zinc-400'}`}
            onClick={() => filter(setCategory)(c)}
          >
            {c || 'all'} <span className="text-zinc-600">{c ? counts.get(c) : inDomain.length}</span>
          </button>
        ))}
        {categories.length > CHIP_LIMIT && (
          <button className={`${chip} border-zinc-800 text-sky-400`} onClick={() => setAllChips(!allChips)}>
            {allChips ? 'less' : `+${categories.length - chips.length} more`}
          </button>
        )}
      </div>

      {error && !items ? (
        <p className="text-red-400">Could not load data/{error}</p>
      ) : items === null ? (
        <p className="text-zinc-500">Loading…</p>
      ) : (
        <>
          {pagination}
          {byDay(shown).map(([date, group]) => (
            <section key={date} aria-label={dayLabel(date)}>
              <h2 className="mb-2 flex items-center gap-3 font-mono text-xs text-zinc-400">
                {dayLabel(date)}
                <span className="h-px flex-1 bg-zinc-800" />
              </h2>
              <ul className="space-y-1.5">
                {group.map((item) => (
                  <BugCard key={item.url} item={item} showDomain={section === 'vulnerabilities' && !domain} />
                ))}
              </ul>
            </section>
          ))}
          {shown.length === 0 ? <p className="text-zinc-500">No matching items.</p> : pagination}
        </>
      )}
    </main>
  )
}
