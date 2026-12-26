// French edition of the daily digests (digest_<date>.fr.md, written by
// generation/french_digest.py from the finished English digest).
//
// French pages live under /fr/<country>/<date>-<french-title-slug>. The
// English page and its French version point at each other with hreflang
// alternates, and each is its own canonical.

import {
  API_BASE,
  FETCH_OPTS,
  RAW_BASE,
  fetchText,
  parseDigestMetadata,
  parseCorrections,
  type DigestContent,
  type DigestMeta,
} from './digests'
import { buildDigestUrl } from './slugify'

export const FRENCH_COUNTRY_NAMES: Record<string, string> = {
  argentina: 'Argentine',
  brazil: 'Brésil',
  chile: 'Chili',
  uruguay: 'Uruguay',
  paraguay: 'Paraguay',
  bolivia: 'Bolivie',
  peru: 'Pérou',
  colombia: 'Colombie',
}

function digestDir(country: string): string {
  return country === 'argentina' ? 'digests' : `digests/${country}`
}

export function frenchDigestUrl(country: string, date: string, title: string): string {
  return `/fr${buildDigestUrl(country, date, title)}`
}

export function formatDateFr(dateStr: string): string {
  const [year, month, day] = dateStr.split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export async function getFrenchDigest(country: string, date: string): Promise<DigestContent | null> {
  const content = await fetchText(`${RAW_BASE}/${digestDir(country)}/digest_${date}.fr.md`)
  if (!content) return null
  const meta = parseDigestMetadata(content, date, country)
  const rawContent = content
    .replace(/^(?:> )?TITLE:\s*[\s\S]+?(?=\n\s*\n)/m, '')
    .replace(/^(?:> )?(?:IMAGE_URL|IMAGE_THUMB|IMAGE_CREDIT|IMAGE_CREDIT_URL):.*\n?/gm, '')
  return { ...meta, articles: [], rawContent, corrections: parseCorrections(content) }
}

// Dates of every French digest for a country, newest first.
export async function listFrenchDates(country: string): Promise<string[]> {
  try {
    const res = await fetch(`${API_BASE}/${digestDir(country)}`, FETCH_OPTS)
    if (!res.ok) return []
    const files: Array<{ name: string; type: string }> = await res.json()
    return files
      .map((f) => (f.type === 'file' ? f.name.match(/^digest_(\d{4}-\d{2}-\d{2})\.fr\.md$/)?.[1] : undefined))
      .filter((d): d is string => !!d)
      .sort((a, b) => b.localeCompare(a))
  } catch {
    return []
  }
}

export async function listFrenchDigests(country: string): Promise<DigestMeta[]> {
  const dates = await listFrenchDates(country)
  const metas = await Promise.all(
    dates.map(async (date) => {
      const content = await fetchText(`${RAW_BASE}/${digestDir(country)}/digest_${date}.fr.md`)
      return content ? parseDigestMetadata(content, date, country) : null
    })
  )
  return metas.filter((m): m is DigestMeta => !!m && !!m.title)
}
