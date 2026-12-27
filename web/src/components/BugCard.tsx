import { useState } from 'react'
import type { FeedItem } from '../types'

const badge = 'border px-1.5 py-0.5 font-mono text-xs'

export default function BugCard({ item, showDomain }: { item: FeedItem; showDomain: boolean }) {
  const [open, setOpen] = useState(false)
  const safe = /^https?:\/\//i.test(item.url)

  return (
    <li className="border border-zinc-800 bg-zinc-900 hover:border-zinc-600">
      <button
        className="w-full cursor-pointer px-3 py-2 text-left"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <div className="mb-1 flex flex-wrap items-center gap-1.5">
          {showDomain && (
            <span className={`${badge} border-sky-800 text-sky-300`}>{item.domain}</span>
          )}
          {item.tags.includes('actively-exploited') && (
            <span className={`${badge} border-red-700 text-red-300`}>exploited</span>
          )}
          <span className={`${badge} border-emerald-800 text-emerald-300`}>{item.category}</span>
          <span className="font-mono text-xs text-zinc-500">
            {item.source}
          </span>
        </div>
        <h3 className="font-medium break-words text-zinc-100">{item.title}</h3>
      </button>
      {open && (
        <div className="space-y-2 border-t border-zinc-800 p-3 text-sm break-words">
          <p className="text-zinc-300">{item.summary || 'No summary.'}</p>
          {item.tags.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {item.tags.map((tag) => (
                <span key={tag} className={`${badge} border-zinc-700 text-zinc-400`}>
                  {tag}
                </span>
              ))}
            </div>
          )}
          {safe && (
            <a
              className="inline-block break-all font-mono text-xs text-sky-400 underline"
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
            >
              {item.url}
            </a>
          )}
        </div>
      )}
    </li>
  )
}
