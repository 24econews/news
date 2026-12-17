import Link from 'next/link'
import { notFound } from 'next/navigation'
import type { Metadata } from 'next'
import { getFrenchOped, getOpedBySlugAndDate, extractOpedExcerpt, frenchOpinionUrl } from '@/lib/oped'
import { formatDateFr } from '@/lib/french'
import { buildOpinionUrl } from '@/lib/slugify'
import ShareBar from '@/components/ShareBar'

const BASE = 'https://www.24econews.com'

function extractDate(dateSlug: string): string | null {
  const match = dateSlug.match(/^(\d{4}-\d{2}-\d{2})(?:-|$)/)
  return match ? match[1] : null
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string; dateSlug: string }>
}): Promise<Metadata> {
  const { slug, dateSlug } = await params
  const date = extractDate(dateSlug)
  if (!date) return {}
  const [oped, english] = await Promise.all([getFrenchOped(slug, date), getOpedBySlugAndDate(slug, date)])
  if (!oped) return {}

  const description = extractOpedExcerpt(oped.paragraphs)
  const url = `${BASE}${frenchOpinionUrl(slug, oped.date, oped.title)}`
  const englishUrl = english ? `${BASE}${buildOpinionUrl(slug, english.date, english.title)}` : null

  return {
    title: `${oped.title} | 24EcoNews Opinion`,
    description,
    alternates: {
      canonical: url,
      languages: englishUrl ? { en: englishUrl, fr: url, 'x-default': englishUrl } : { fr: url },
    },
    openGraph: {
      title: oped.title,
      description,
      url,
      siteName: '24EcoNews',
      locale: 'fr_FR',
      type: 'article',
      publishedTime: `${oped.date}T00:00:00.000Z`,
    },
    twitter: { card: 'summary_large_image', title: oped.title, description },
  }
}

export default async function FrenchOpedPage({
  params,
}: {
  params: Promise<{ slug: string; dateSlug: string }>
}) {
  const { slug, dateSlug } = await params
  const date = extractDate(dateSlug)
  if (!date) notFound()

  const [oped, english] = await Promise.all([getFrenchOped(slug, date), getOpedBySlugAndDate(slug, date)])
  if (!oped) notFound()

  const canonicalUrl = `${BASE}${frenchOpinionUrl(slug, oped.date, oped.title)}`
  const publishedDate = `${oped.date}T00:00:00.000Z`
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'OpinionNewsArticle',
    headline: oped.title,
    inLanguage: 'fr',
    datePublished: publishedDate,
    dateModified: publishedDate,
    author: { '@type': 'Person', name: oped.personaName },
    publisher: { '@type': 'Organization', name: '24EcoNews' },
    description: extractOpedExcerpt(oped.paragraphs),
    mainEntityOfPage: { '@type': 'WebPage', '@id': canonicalUrl },
  }

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />

      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8" lang="fr">
        <div className="flex items-center justify-between gap-4 mb-6">
          <Link
            href="/fr"
            className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900 transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
            24EcoNews en français
          </Link>
          {english && (
            <Link
              href={buildOpinionUrl(slug, english.date, english.title)}
              hrefLang="en"
              className="text-sm font-medium text-red-600 hover:text-red-700 transition-colors"
            >
              Read in English
            </Link>
          )}
        </div>

        <div className="mb-8 pb-8 border-b border-slate-100">
          <span className="inline-flex items-center px-2.5 py-1 border-2 border-slate-900 text-slate-900 text-xs font-bold uppercase tracking-widest mb-4">
            Tribune
          </span>
          <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 leading-tight tracking-tight mb-4 font-serif">
            {oped.title}
          </h1>
          <p className="text-sm text-slate-600 mb-1">
            Par <span className="font-semibold text-slate-900">{oped.personaName}</span>
            <span className="text-slate-400"> · </span>
            <span>{oped.lensShort}</span>
          </p>
          <p className="text-xs text-slate-400">{formatDateFr(oped.date)}</p>
        </div>

        <ShareBar title={oped.title} canonicalUrl={canonicalUrl} label="Partager cette tribune" />

        <div className="prose prose-slate max-w-none">
          {oped.paragraphs.map((p, i) => (
            <p key={i} className="text-slate-800 leading-relaxed mb-4 last:mb-0 font-serif">
              {p}
            </p>
          ))}
        </div>

        {oped.bioDisclosure && (
          <p className="mt-8 pt-6 border-t border-slate-100 text-xs italic text-slate-500 leading-relaxed">
            {oped.bioDisclosure}
          </p>
        )}
      </div>
    </>
  )
}
