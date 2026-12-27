import { useState, type FormEvent } from 'react'

export const PAGE_SIZES = [25, 50, 100]

/** 1 … 4 [5] 6 … N. A gap is null; a gap of a single page shows that page. */
function pageList(current: number, total: number): (number | null)[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const start = Math.max(2, Math.min(current - 1, total - 4))
  const end = Math.min(total - 1, Math.max(current + 1, 5))
  const pages: (number | null)[] = [1]
  if (start > 2) pages.push(start === 3 ? 2 : null)
  for (let p = start; p <= end; p++) pages.push(p)
  if (end < total - 1) pages.push(end === total - 2 ? total - 1 : null)
  pages.push(total)
  return pages
}

interface Props {
  page: number
  total: number
  size: number
  onPage: (page: number) => void
  onSize: (size: number) => void
}

const button =
  'min-w-9 cursor-pointer border px-2 py-1 font-mono text-sm disabled:cursor-default disabled:opacity-40'
const idle = 'border-zinc-700 hover:border-zinc-400'

export default function Pagination({ page, total, size, onPage, onSize }: Props) {
  const [jump, setJump] = useState('')

  const go = (event: FormEvent) => {
    event.preventDefault()
    const target = Number.parseInt(jump, 10)
    if (Number.isFinite(target)) onPage(Math.min(total, Math.max(1, target)))
    setJump('')
  }

  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center gap-1.5">
      <button className={`${button} ${idle}`} disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      {pageList(page, total).map((p, i) =>
        p === null ? (
          <span key={`gap-${i}`} className="px-1 text-zinc-500">
            …
          </span>
        ) : (
          <button
            key={p}
            aria-current={p === page ? 'page' : undefined}
            className={`${button} ${p === page ? 'border-emerald-500 text-emerald-300' : idle}`}
            onClick={() => onPage(p)}
          >
            {p}
          </button>
        ),
      )}
      <button className={`${button} ${idle}`} disabled={page >= total} onClick={() => onPage(page + 1)}>
        Next
      </button>
      <form onSubmit={go} className="ml-auto">
        <input
          className="w-28 border border-zinc-700 bg-zinc-900 px-2 py-1 font-mono text-sm"
          inputMode="numeric"
          aria-label="Go to page"
          placeholder="Go to page"
          value={jump}
          onChange={(e) => setJump(e.target.value)}
        />
      </form>
      <select
        aria-label="Page size"
        className="border border-zinc-700 bg-zinc-900 px-2 py-1 font-mono text-sm"
        value={size}
        onChange={(e) => onSize(Number(e.target.value))}
      >
        {PAGE_SIZES.map((n) => (
          <option key={n} value={n}>
            {n} / page
          </option>
        ))}
      </select>
    </nav>
  )
}
