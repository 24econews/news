import type { MetadataRoute } from 'next'
import { getActiveCountries } from '@/lib/countries'
import { getCountryDigests, isTruncatedDigest } from '@/lib/digests'
import { getAllOpeds, getAllFrenchOpeds, frenchOpinionUrl } from '@/lib/oped'
import { buildDigestUrl, buildOpinionUrl } from '@/lib/slugify'
import { frenchDigestUrl, listFrenchDigests } from '@/lib/french'
import { REVIEW_ORDER, REVIEW_PUBLISH_DATE, reviewPublished } from '@/lib/review'
import { listBriefingDates } from '@/lib/weekly'

export const revalidate = 300

const BASE = 'https://www.24econews.com'

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const countries = getActiveCountries()

  const staticEntries: MetadataRoute.Sitemap = [
    { url: BASE, changeFrequency: 'daily', priority: 1 },
    { url: `${BASE}/fr`, changeFrequency: 'daily', priority: 0.9 },
    { url: `${BASE}/opinion`, changeFrequency: 'weekly', priority: 0.7 },
    { url: `${BASE}/archive`, changeFrequency: 'daily', priority: 0.7 },
    { url: `${BASE}/briefing`, changeFrequency: 'weekly', priority: 0.8 },
    { url: `${BASE}/editorial-standards`, changeFrequency: 'yearly', priority: 0.4 },
    { url: `${BASE}/author/john-dominguez`, changeFrequency: 'weekly', priority: 0.4 },
    { url: `${BASE}/about`, changeFrequency: 'yearly', priority: 0.3 },
    ...countries.map((c) => ({
      url: `${BASE}/${c.slug}`,
      changeFrequency: 'daily' as const,
      priority: 0.9,
    })),
  ]

  const digestEntries = (
    await Promise.all(
      countries.map(async (c) => {
        const digests = await getCountryDigests(c.slug)
        return digests
          .filter((d) => !isTruncatedDigest(c.slug, d.date))
          .map((d) => ({
            url: `${BASE}${buildDigestUrl(c.slug, d.date, d.title)}`,
            lastModified: new Date(d.date),
            changeFrequency: 'daily' as const,
            priority: 0.8,
          }))
      })
    )
  ).flat()

  const frenchEntries = (
    await Promise.all(
      countries.map(async (c) => {
        const digests = await listFrenchDigests(c.slug)
        return digests.map((d) => ({
          url: `${BASE}${frenchDigestUrl(c.slug, d.date, d.title)}`,
          lastModified: new Date(d.date),
          changeFrequency: 'daily' as const,
          priority: 0.8,
        }))
      })
    )
  ).flat()

  const opeds = await getAllOpeds()
  const opedEntries: MetadataRoute.Sitemap = opeds.map((o) => ({
    url: `${BASE}${buildOpinionUrl(o.slug, o.date, o.title)}`,
    lastModified: new Date(o.date),
    changeFrequency: 'monthly' as const,
    priority: 0.6,
  }))

  const frenchOpeds = await getAllFrenchOpeds()
  const frenchOpedEntries: MetadataRoute.Sitemap = frenchOpeds.map((o) => ({
    url: `${BASE}${frenchOpinionUrl(o.slug, o.date, o.title)}`,
    lastModified: new Date(o.date),
    changeFrequency: 'monthly' as const,
    priority: 0.6,
  }))

  const reviewEntries: MetadataRoute.Sitemap = reviewPublished()
    ? ['', ...REVIEW_ORDER.map((c) => `/${c}`)].map((suffix) => ({
        url: `${BASE}/review/2026${suffix}`,
        lastModified: new Date(REVIEW_PUBLISH_DATE),
        changeFrequency: 'yearly' as const,
        priority: 0.8,
      }))
    : []

  const briefingEntries: MetadataRoute.Sitemap = (await listBriefingDates()).map((d) => ({
    url: `${BASE}/briefing/${d}`,
    lastModified: new Date(d),
    changeFrequency: 'yearly' as const,
    priority: 0.8,
  }))

  return [...staticEntries, ...briefingEntries, ...digestEntries, ...frenchEntries, ...opedEntries, ...frenchOpedEntries, ...reviewEntries]
}
