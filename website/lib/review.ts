// 2026 year-in-review special edition: one review per country, published
// from digests/review/2026/<country>.md (written by generation/year_review.py
// and moved there by publish_year_review.py after approval). Nothing shows
// before PUBLISH_DATE, so the files can be committed ahead of time.

import { marked } from 'marked'
import { RAW_BASE, fetchText } from './digests'
import { getAllOpeds, type OpedContent } from './oped'

export const REVIEW_YEAR = 2026
export const REVIEW_PUBLISH_DATE = '2026-12-23'
export const REVIEW_ORDER = ['argentina', 'brazil', 'chile', 'uruguay', 'paraguay', 'bolivia', 'peru', 'colombia']

export interface CountryReview {
  country: string
  title: string
  standfirst: string
  html: string
}

export function reviewPublished(): boolean {
  return REVIEW_PUBLISH_DATE <= new Date().toISOString().slice(0, 10)
}

export async function getCountryReview(country: string): Promise<CountryReview | null> {
  if (!reviewPublished() || !REVIEW_ORDER.includes(country)) return null
  const content = await fetchText(`${RAW_BASE}/digests/review/${REVIEW_YEAR}/${country}.md`)
  if (!content) return null
  const title = content.match(/^>\s*TITLE:\s*(.+)$/m)?.[1]?.trim() ?? ''
  const standfirst = content.match(/^>\s*STANDFIRST:\s*(.+)$/m)?.[1]?.trim() ?? ''
  const body = content.replace(/^>\s*[A-Z_]+:.*\n?/gm, '').trim()
  const html = await marked.parse(body)
  return { country, title, standfirst, html }
}

export async function getAllCountryReviews(): Promise<CountryReview[]> {
  const reviews = await Promise.all(REVIEW_ORDER.map((c) => getCountryReview(c)))
  return reviews.filter((r): r is CountryReview => r !== null && !!r.title)
}

// The eight columnists' year-end pieces are ordinary opinion columns dated
// on the publication day.
export async function getReviewColumns(): Promise<OpedContent[]> {
  if (!reviewPublished()) return []
  return (await getAllOpeds()).filter((o) => o.date === REVIEW_PUBLISH_DATE)
}
