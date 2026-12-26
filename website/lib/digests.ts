import { getActiveCountries } from './countries'
import truncatedDigests from '@/data/truncated-digests.json'

const TRUNCATED_DIGESTS = new Set(
  (truncatedDigests as Array<{ country: string; date: string }>).map(
    (d) => `${d.country}|${d.date}`
  )
)

// These digests' narrative got cut off mid-sentence by a generation-time fault
// (see website/data/truncated-digests.json). We keep them in the archive as
// published rather than deleting them, but they shouldn't rank in search.
export function isTruncatedDigest(country: string, date: string): boolean {
  return TRUNCATED_DIGESTS.has(`${country}|${date}`)
}

// A digest whose narrative is very short (a slow news day, a failed source)
// adds little for search readers: it stays on the site but out of the index.
export const THIN_DIGEST_WORDS = 400
export function isThinDigest(rawContent: string): boolean {
  const body = rawContent
    .split(/\n(?:---\n)?## Related (?:Coverage|Opinion)/)[0]
    .replace(/^>.*$/gm, '')
    .replace(/^#.*$/gm, '')
  return body.split(/\s+/).filter(Boolean).length < THIN_DIGEST_WORDS
}

const EDITORS_NOTE =
  "*Editor's note: this digest was cut short by a technical fault at the time of publication. We have kept it in the archive as published.*"

function appendEditorsNote(rawContent: string): string {
  const match = rawContent.match(/\n(?:---\n)?## Related Coverage/)
  if (!match || match.index === undefined) return rawContent
  return rawContent.slice(0, match.index) + `\n\n${EDITORS_NOTE}` + rawContent.slice(match.index)
}

const REPO = '24econews/argentina'
export const API_BASE = `https://api.github.com/repos/${REPO}/contents`
export const RAW_BASE = `https://raw.githubusercontent.com/${REPO}/main`
export const FETCH_OPTS = { next: { revalidate: 300 } } as const

function digestDir(country: string): string {
  return country === 'argentina' ? 'digests' : `digests/${country}`
}

export async function fetchText(url: string): Promise<string | null> {
  try {
    const res = await fetch(url, FETCH_OPTS)
    return res.ok ? res.text() : null
  } catch {
    return null
  }
}

export interface Article {
  title: string
  url: string
  summary: string
  source: string
  publishedAt: string
}

export interface DigestMeta {
  date: string
  country: string
  title: string
  articleCount: number
  sources: string[]
  firstHeadline: string
  image_url?: string
  image_thumb?: string
  image_credit?: string
  image_credit_url?: string
}

export interface Correction {
  date: string
  text: string
}

export interface DigestContent extends DigestMeta {
  articles: Article[]
  rawContent: string
  corrections?: Correction[]
}

// Corrections are recorded in the digest file as metadata lines, placed
// above the TITLE line (TITLE runs to the next blank line):
//   > CORRECTION: 2026-12-22 — what was wrong and what changed.
// The page shows each one as a dated note under the headline.
export function parseCorrections(content: string): Correction[] {
  return [...content.matchAll(/^>\s*CORRECTION:\s*(\d{4}-\d{2}-\d{2})\s*[—–-]\s*(.+)$/gm)].map((m) => ({
    date: m[1],
    text: m[2].trim(),
  }))
}

export async function getAllDigests(): Promise<DigestMeta[]> {
  const results = await Promise.all(getActiveCountries().map((c) => getCountryDigests(c.slug)))
  return results
    .flat()
    .sort((a, b) => b.date.localeCompare(a.date) || a.country.localeCompare(b.country))
}

// The site is English-first (original-language content with EN translations,
// no language toggle), so the title shown in <title>/<h1> everywhere must come
// from .en.md when available. .md remains the fallback for the rare case where
// the EN translation cache lags behind the backfilled source-language file.
function withEnglishTitle(
  meta: DigestMeta,
  enContent: string | null,
  date: string,
  country: string
): DigestMeta {
  if (!enContent) return meta
  const enTitle = parseDigestMetadata(enContent, date, country).title
  return enTitle ? { ...meta, title: enTitle } : meta
}

export async function getCountryDigests(country: string): Promise<DigestMeta[]> {
  const apiUrl = `${API_BASE}/${digestDir(country)}`
  let files: Array<{ name: string; type: string }>

  try {
    const res = await fetch(apiUrl, FETCH_OPTS)
    if (!res.ok) return []
    files = await res.json()
  } catch {
    return []
  }

  const digestFiles = files
    .filter((f) => f.type === 'file' && /^digest_\d{4}-\d{2}-\d{2}\.md$/.test(f.name))
    .sort((a, b) => b.name.localeCompare(a.name))

  return Promise.all(
    digestFiles.map(async (f) => {
      const date = f.name.replace('digest_', '').replace('.md', '')
      const [content, enContent] = await Promise.all([
        fetchText(`${RAW_BASE}/${digestDir(country)}/${f.name}`),
        fetchText(`${RAW_BASE}/${digestDir(country)}/digest_${date}.en.md`),
      ])
      if (!content) return { date, country, title: '', articleCount: 0, sources: [], firstHeadline: '' }
      return withEnglishTitle(parseDigestMetadata(content, date, country), enContent, date, country)
    })
  )
}

export async function getDigest(
  country: string,
  date: string
): Promise<DigestContent | null> {
  const dir = digestDir(country)

  const [enContent, mdContent] = await Promise.all([
    fetchText(`${RAW_BASE}/${dir}/digest_${date}.en.md`),
    fetchText(`${RAW_BASE}/${dir}/digest_${date}.md`),
  ])

  const displayContent = enContent ?? mdContent
  if (!displayContent) return null

  const meta = withEnglishTitle(
    parseDigestMetadata(mdContent ?? displayContent, date, country),
    enContent,
    date,
    country
  )
  const articles = parseArticles(displayContent)
  // TITLE is stripped separately (with a blank-line lookahead) since its value can
  // wrap onto a following line; the other metadata fields are always single-line.
  let rawContent = displayContent
    .replace(/^(?:> )?TITLE:\s*[\s\S]+?(?=\n\s*\n)/m, '')
    .replace(/^(?:> )?(?:IMAGE_URL|IMAGE_THUMB|IMAGE_CREDIT|IMAGE_CREDIT_URL):.*\n?/gm, '')
  if (isTruncatedDigest(country, date)) rawContent = appendEditorsNote(rawContent)
  console.log(`[getDigest] ${country}/${date} title="${meta.title}"`)
  return { ...meta, articles, rawContent, corrections: parseCorrections(displayContent) }
}

export async function searchDigests(
  query: string,
  country?: string
): Promise<Array<DigestMeta & { matchCount: number; snippet: string }>> {
  const targets = country ? [country] : getActiveCountries().map((c) => c.slug)
  const results: Array<DigestMeta & { matchCount: number; snippet: string }> = []
  const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const pattern = new RegExp(escapedQuery, 'gi')

  for (const c of targets) {
    const digests = await getCountryDigests(c)
    for (const digest of digests) {
      const content = await fetchText(`${RAW_BASE}/${digestDir(c)}/digest_${digest.date}.md`)
      if (!content) continue

      const matches = content.match(pattern) ?? []
      if (matches.length === 0) continue

      const idx = content.search(pattern)
      const start = Math.max(0, idx - 80)
      const end = Math.min(content.length, idx + 160)
      const snippet = content.slice(start, end).replace(/[#*\n]+/g, ' ').trim()

      results.push({ ...digest, matchCount: matches.length, snippet })
    }
  }

  return results.sort((a, b) => b.matchCount - a.matchCount)
}

export function parseDigestMetadata(
  content: string,
  date: string,
  country: string
): DigestMeta {
  // Not anchored with `^`/`m`, and no `s` flag — so `$` means "end of string", not
  // "end of line". That lets the lazy [\s\S]+? span a TITLE value that got
  // word-wrapped onto a following line, instead of stopping at the first \n.
  const titleMatch = content.match(/>\s*TITLE:\s*([\s\S]+?)(?:\n\s*\n|$)/)
  const title = titleMatch ? titleMatch[1].replace(/\s+/g, ' ').trim() : ''
  if (!titleMatch) console.log(`[digests] no TITLE line found in ${country}/${date}`)

  const imageUrlMatch = content.match(/^> IMAGE_URL: (.+)$/m)
  const imageThumbMatch = content.match(/^> IMAGE_THUMB: (.+)$/m)
  const imageCreditMatch = content.match(/^> IMAGE_CREDIT: (.+)$/m)
  const imageCreditUrlMatch = content.match(/^> IMAGE_CREDIT_URL: (.+)$/m)

  const countMatch = content.match(/\*(\d+)\s+(?:artículos|artigos|articles)/)
  const articleCount = countMatch ? parseInt(countMatch[1]) : 0

  const sources: string[] = []
  const sourcesSection = content.match(/## (?:Fuentes|Fontes|Sources)([\s\S]*?)(?=\n---|\n## [^F])/)
  if (sourcesSection) {
    for (const m of sourcesSection[1].matchAll(/\[([^\]]+)\]\(#/g)) {
      sources.push(m[1])
    }
  }

  const headlineMatch = content.match(/### \[([^\]]+)\]/)
  const firstHeadline = headlineMatch ? headlineMatch[1] : ''

  return {
    date,
    country,
    title,
    articleCount,
    sources,
    firstHeadline,
    image_url: imageUrlMatch?.[1].trim(),
    image_thumb: imageThumbMatch?.[1].trim(),
    image_credit: imageCreditMatch?.[1].trim(),
    image_credit_url: imageCreditUrlMatch?.[1].trim(),
  }
}

function parseArticles(content: string): Article[] {
  const articles: Article[] = []

  const sections = content.split('\n## ')

  for (const section of sections) {
    if (!section.trim() || /^(?:Fuentes|Fontes|Sources)/.test(section)) continue

    const firstNewline = section.indexOf('\n')
    if (firstNewline === -1) continue
    const source = section.slice(0, firstNewline).trim()
    const sectionBody = section.slice(firstNewline + 1)

    const articleParts = sectionBody.split('\n### ')

    for (let i = 1; i < articleParts.length; i++) {
      const part = articleParts[i]
      const nl = part.indexOf('\n')
      if (nl === -1) continue

      const titleLine = part.slice(0, nl)
      const titleMatch = titleLine.match(/^\[([^\]]+)\]\(([^)]+)\)/)
      if (!titleMatch) continue

      const title = titleMatch[1]
      const url = titleMatch[2]
      const body = part.slice(nl + 1).trim()

      const pubMatch = body.match(/\*(?:Publicado|Published|Publicação): ([^*]+)\*/)
      const publishedAt = pubMatch ? pubMatch[1].trim() : ''

      const summary = body
        .replace(/\*(?:Publicado|Published|Publicação):[^*]+\*/g, '')
        .replace(/^---+\s*$/gm, '')
        .trim()

      articles.push({ title, url, summary, source, publishedAt })
    }
  }

  return articles
}

export function extractTeaser(rawContent: string): string {
  const lines = rawContent.replace(/^(?:> )?TITLE:\s*[\s\S]+?(?=\n\s*\n)/m, '').split('\n')
  let collected = ''

  for (const line of lines) {
    const t = line.trim()
    if (!t || t.startsWith('#') || t.startsWith('>') || t.startsWith('*') ||
        t.startsWith('-') || t.startsWith('_') || t.startsWith('|')) {
      if (collected) break
      continue
    }
    collected += (collected ? ' ' : '') + t
    // A "." flanked by digits (e.g. "12.5") is a decimal point, not a sentence
    // boundary — same guard the Python posters apply for "U.S."/"U.K." abbreviations,
    // just keyed on digit context instead of a fixed set of strings.
    const sents = collected.match(/(?:[^.!?]|(?<=\d)\.(?=\d))+[.!?]+/g) ?? []
    if (sents.length >= 2) return sents.slice(0, 2).join(' ')
  }

  return collected.slice(0, 220)
}

export function formatDate(dateStr: string): string {
  const [year, month, day] = dateStr.split('-').map(Number)
  const d = new Date(year, month - 1, day)
  return d.toLocaleDateString('en-US', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}
