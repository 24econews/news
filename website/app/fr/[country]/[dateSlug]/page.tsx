import { notFound } from 'next/navigation'
import type { Metadata } from 'next'
import { getCountry } from '@/lib/countries'
import { getDigest, extractTeaser } from '@/lib/digests'
import { buildDigestUrl } from '@/lib/slugify'
import { FRENCH_COUNTRY_NAMES, frenchDigestUrl, getFrenchDigest } from '@/lib/french'
import DigestViewer from '@/components/DigestViewer'
import HolidayNotice, { isLastDigestBeforeBreak } from '@/components/HolidayNotice'
import { getFrenchOped, frenchOpinionUrl } from '@/lib/oped'

const BASE = 'https://www.24econews.com'

// Same URL rule as the English page: only the leading date is used to find
// the digest; the French title slug after it is cosmetic.
function extractDate(dateSlug: string): string | null {
  const match = dateSlug.match(/^(\d{4}-\d{2}-\d{2})(?:-|$)/)
  return match ? match[1] : null
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ country: string; dateSlug: string }>
}): Promise<Metadata> {
  const { country, dateSlug } = await params
  const date = extractDate(dateSlug)
  if (!date) return {}
  const [digest, english] = await Promise.all([getFrenchDigest(country, date), getDigest(country, date)])
  if (!digest) return {}

  const countryName = FRENCH_COUNTRY_NAMES[country] ?? country
  const title = digest.title || `${countryName} : analyse économique`
  const description = extractTeaser(digest.rawContent)
  const url = `${BASE}${frenchDigestUrl(country, date, digest.title)}`
  const englishUrl = english ? `${BASE}${buildDigestUrl(country, date, english.title)}` : null

  return {
    title: `${title} | 24EcoNews`,
    description,
    alternates: {
      canonical: url,
      languages: englishUrl ? { en: englishUrl, fr: url, 'x-default': englishUrl } : { fr: url },
    },
    openGraph: {
      title,
      description,
      url,
      siteName: '24EcoNews',
      images: digest.image_url ? [digest.image_url] : undefined,
      locale: 'fr_FR',
      type: 'article',
      publishedTime: `${date}T00:00:00.000Z`,
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: digest.image_url ? [digest.image_url] : undefined,
    },
  }
}

export default async function FrenchDigestPage({
  params,
}: {
  params: Promise<{ country: string; dateSlug: string }>
}) {
  const { country: countrySlug, dateSlug } = await params

  const countryInfo = getCountry(countrySlug)
  if (!countryInfo || !countryInfo.active) notFound()

  const date = extractDate(dateSlug)
  if (!date) notFound()

  const [digest, english] = await Promise.all([getFrenchDigest(countrySlug, date), getDigest(countrySlug, date)])
  if (!digest) notFound()

  // The digest's "Related Opinion" link points at the English column; use the
  // French one instead when it exists (French columns start 2027-01-04).
  const opinionLink = digest.rawContent.match(
    /(## Related Opinion\s*\n+)\[([^\]]+)\]\((\/opinion\/([a-z-]+)\/(\d{4}-\d{2}-\d{2})[^)]*)\)/
  )
  if (opinionLink) {
    const frOped = await getFrenchOped(opinionLink[4], opinionLink[5])
    if (frOped?.title) {
      digest.rawContent = digest.rawContent.replace(
        opinionLink[0],
        `${opinionLink[1]}[${frOped.title}](${frenchOpinionUrl(frOped.slug, frOped.date, frOped.title)})`
      )
    }
  }

  const countryName = FRENCH_COUNTRY_NAMES[countrySlug] ?? countryInfo.name
  const canonicalUrl = `${BASE}${frenchDigestUrl(countrySlug, date, digest.title)}`
  const publishedDate = `${date}T00:00:00.000Z`
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'NewsArticle',
    headline: digest.title || `${countryName} : analyse économique`,
    inLanguage: 'fr',
    datePublished: publishedDate,
    dateModified: publishedDate,
    author: { '@type': 'Organization', name: '24EcoNews' },
    publisher: { '@type': 'Organization', name: '24EcoNews' },
    ...(digest.image_url ? { image: digest.image_url } : {}),
    description: extractTeaser(digest.rawContent),
    mainEntityOfPage: { '@type': 'WebPage', '@id': canonicalUrl },
  }

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />

      {digest.image_url && (
        <div className="relative w-full overflow-hidden" style={{ height: '300px' }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={digest.image_url} alt="" className="w-full h-full object-cover" aria-hidden="true" />
          <div
            className="absolute inset-0"
            style={{ background: 'linear-gradient(to right, rgba(0,0,0,0.6) 0%, rgba(0,0,0,0.2) 60%, rgba(0,0,0,0) 100%)' }}
            aria-hidden="true"
          />
          {digest.image_credit && (
            <a
              href={digest.image_credit_url ?? 'https://unsplash.com'}
              target="_blank"
              rel="noopener noreferrer"
              className="absolute bottom-2 right-3 text-[10px] text-white/60 hover:text-white/90 transition-colors"
            >
              Photo : {digest.image_credit} sur Unsplash
            </a>
          )}
        </div>
      )}

      {isLastDigestBeforeBreak(date) && <HolidayNotice lang="fr" />}
      <DigestViewer
        digest={digest}
        country={countrySlug}
        countryName={countryName}
        countryFlag={countryInfo.flag}
        canonicalUrl={canonicalUrl}
        lang="fr"
        backHref="/fr"
        altLang={
          english ? { href: buildDigestUrl(countrySlug, date, english.title), label: 'Read in English' } : undefined
        }
      />
    </>
  )
}
