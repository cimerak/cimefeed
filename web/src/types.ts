export interface FeedItem {
  id: string
  hash: string
  domain: string
  date: string
  published_at: string
  category: string
  title: string
  source: string
  url: string
  tags: string[]
  summary: string
}

export interface Status {
  last_run: string
  new_items: number
  sources: number
  failed: string[]
}
