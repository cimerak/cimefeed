/** Sites worth reading that the pipeline cannot collect: no usable feed, or bots are refused. */
const LINKS: [string, string][] = [
  ['Reddit netsec', 'https://www.reddit.com/r/netsec/'],
  ['Medium bug bounty', 'https://medium.com/tag/bug-bounty'],
  ['Pentester Land', 'https://pentester.land/writeups/'],
  ['HackerOne Hacktivity', 'https://hackerone.com/hacktivity'],
  ['Android bulletin', 'https://source.android.com/docs/security/bulletin'],
  ['Samsung mobile security', 'https://security.samsungmobile.com/securityUpdate.smsb'],
  ['Qualcomm bulletins', 'https://docs.qualcomm.com/product/publicresources/securitybulletin/'],
  ['MediaTek bulletins', 'https://www.mediatek.com/product-security-bulletin'],
  ['Apple security releases', 'https://support.apple.com/en-us/100100'],
  ['Microsoft MSRC blog', 'https://msrc.microsoft.com/blog/'],
  ['Red Hat security', 'https://access.redhat.com/security/security-updates/'],
  ['GitHub Security Lab', 'https://securitylab.github.com/research/'],
  ['Packet Storm', 'https://packetstorm.news/'],
  ['Sam Curry', 'https://samcurry.net/'],
  ['Lupin & Holmes', 'https://www.landh.tech/blog'],
  ['Searchlight Cyber', 'https://slcyber.io/research-center/'],
  ['NCC Group', 'https://www.nccgroup.com/research-blog/'],
  ['SpecterOps', 'https://specterops.io/blog/'],
  ['Synacktiv', 'https://www.synacktiv.com/en/publications'],
  ['Hack The Box', 'https://www.hackthebox.com/blog'],
]

export default function Links() {
  return (
    <>
      {/* In the left margin on wide screens, the bottom corner on narrow ones. */}
      <button
        popoverTarget="links"
        aria-label="More sources"
        title="More sources"
        className="fixed bottom-4 left-4 flex size-8 cursor-pointer items-center justify-center rounded-full border border-zinc-700 bg-zinc-950 text-emerald-400 lg:top-4 lg:bottom-auto"
      >
        <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6" />
        </svg>
      </button>
      <div
        id="links"
        popover="auto"
        className="inset-auto bottom-14 left-4 max-h-[60vh] w-64 overflow-y-auto border border-zinc-700 bg-zinc-950 p-2 font-mono text-xs text-zinc-300 lg:top-14 lg:bottom-auto"
      >
        <ul>
          {LINKS.map(([name, url]) => (
            <li key={url}>
              <a href={url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 p-1.5 hover:bg-zinc-900">
                {/* The first letter shows through if the site has no icon. */}
                <span className="relative flex size-4 shrink-0 items-center justify-center text-zinc-500">
                  {name[0]}
                  <img
                    src={`${new URL(url).origin}/favicon.ico`}
                    alt=""
                    loading="lazy"
                    referrerPolicy="no-referrer"
                    className="absolute inset-0 size-4 bg-zinc-950"
                    onError={(e) => e.currentTarget.remove()}
                  />
                </span>
                {name}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </>
  )
}
