import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const button = 'cursor-pointer border border-zinc-700 px-2 py-1 font-mono text-xs text-zinc-300 hover:border-zinc-500'

export default function MarkdownViewer() {
  const [text, setText] = useState('')
  const popup = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  // Listens on the document, so pasting works wherever the focus is while the popup is open.
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      if (!popup.current?.matches(':popover-open')) return
      const pasted = e.clipboardData?.getData('text/plain')
      if (!pasted) return
      e.preventDefault()
      setText(pasted)
      popup.current.scrollTop = 0
    }
    document.addEventListener('paste', onPaste)
    return () => document.removeEventListener('paste', onPaste)
  }, [])

  return (
    <>
      {/* Stacked with the other corner button. */}
      <button
        popoverTarget="markdown"
        aria-label="Markdown viewer"
        title="Markdown viewer"
        className="fixed bottom-14 left-4 flex size-8 cursor-pointer items-center justify-center rounded-full border border-zinc-700 bg-zinc-950 font-mono text-xs font-bold text-emerald-400 lg:top-14 lg:bottom-auto"
      >
        M↓
      </button>
      <div
        ref={popup}
        id="markdown"
        popover="auto"
        aria-label="Markdown viewer"
        onToggle={(e) => e.newState === 'open' && input.current?.focus()}
        className="m-auto h-[85vh] w-[min(48rem,calc(100vw-2rem))] overflow-y-auto border border-zinc-700 bg-zinc-950 text-zinc-200 backdrop:bg-black/70"
      >
        <div className="sticky top-0 flex items-center gap-2 border-b border-zinc-800 bg-zinc-950 px-3 py-2">
          <h2 className="mr-auto font-mono text-sm font-bold text-emerald-400">markdown viewer</h2>
          {text && (
            <button className={button} onClick={() => setText('')}>
              clear
            </button>
          )}
          <button className={button} popoverTarget="markdown" popoverTargetAction="hide">
            close
          </button>
        </div>
        {text ? (
          <article className="prose prose-sm prose-invert max-w-none p-4 break-words">
            <Markdown
              remarkPlugins={[remarkGfm]}
              components={{
                // A new tab, so following a link does not lose the pasted text.
                a: ({ node: _, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" />,
              }}
            >
              {text}
            </Markdown>
          </article>
        ) : (
          <div className="p-4">
            <textarea
              ref={input}
              aria-label="Paste markdown here"
              placeholder="Paste markdown here"
              className="h-40 w-full resize-none border border-dashed border-zinc-700 bg-zinc-900 p-3 font-mono text-sm"
              value=""
              onChange={() => {}}
            />
          </div>
        )}
      </div>
    </>
  )
}
