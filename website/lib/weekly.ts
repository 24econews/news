// The Friday "Mercosur Weekly Briefing", also published on the site at
// /briefing/<date>. Source: digests/weekly/briefing_<date>.md, written by
// publishing/weekly_briefing.py. The file opens with the email greeting
// paragraph and the editor's signature, then "# Title", "*date*" and the
// sections; on the site the greeting becomes the standfirst.

import { marked } from 'marked'
import { API_BASE, FETCH_OPTS, RAW_BASE, fetchText } from './digests'

export interface BriefingMeta {
  date: string
  title: string
  standfirst: string
}

export interface Briefing extends BriefingMeta {
  html: string
  words: number
}

function parse(date: string, content: string): Briefing {
  const sig = content.match(/^—\s*John Dominguez, Editor\s*$/m)
  const intro = sig && sig.index !== undefined ? content.slice(0, sig.index).trim() : ''
  const afterSig = sig && sig.index !== undefined ? content.slice(sig.index + sig[0].length) : content
  const title = (afterSig.match(/^#\s+(.+)$/m)?.[1]?.trim() ?? 'Mercosur Weekly Briefing').replace(/^"(.*)"$/, '$1')
  const body = afterSig
    .replace(/^#\s+.+$/m, '')
    .replace(/^\*[A-Z][a-z]+day, [^*]+\*\s*$/m, '')
    .replace(/https:\/\/www\.24econews\.com(\/[^\s)]*)/g, '$1')
    .trim()
  return {
    date,
    title,
    standfirst: intro.replace(/\s+/g, ' '),
    html: marked.parse(body, { async: false }) as string,
    words: content.split(/\s+/).length,
  }
}

// One briefing per week: if two files fall in the same week (an early test
// run), keep the later one.
export async function listBriefingDates(): Promise<string[]> {
  try {
    const res = await fetch(`${API_BASE}/digests/weekly`, FETCH_OPTS)
    if (!res.ok) return []
    const files: Array<{ name: string }> = await res.json()
    const dates = files
      .map((f) => f.name.match(/^briefing_(\d{4}-\d{2}-\d{2})\.md$/)?.[1])
      .filter((d): d is string => !!d)
      .sort()
      .reverse()
    const kept: string[] = []
    for (const d of dates) {
      const prev = kept[kept.length - 1]
      if (prev && (Date.parse(prev) - Date.parse(d)) / 86400000 < 5) continue
      kept.push(d)
    }
    return kept
  } catch {
    return []
  }
}

export async function getBriefing(date: string): Promise<Briefing | null> {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return null
  const content = await fetchText(`${RAW_BASE}/digests/weekly/briefing_${date}.md`)
  return content ? parse(date, content) : null
}

export async function getAllBriefings(): Promise<BriefingMeta[]> {
  const dates = await listBriefingDates()
  const all = await Promise.all(dates.map((d) => getBriefing(d)))
  return all
    .filter((b): b is Briefing => b !== null)
    .map(({ date, title, standfirst }) => ({ date, title, standfirst }))
}
