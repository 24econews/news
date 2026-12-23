import Link from 'next/link'
import { notFound } from 'next/navigation'
import type { Metadata } from 'next'
import { getCountry } from '@/lib/countries'
import { REVIEW_ORDER, getCountryReview, REVIEW_PUBLISH_DATE } from '@/lib/review'
import ShareBar from '@/components/ShareBar'

const BASE = 'https://www.24econews.com'
export const revalidate = 300

export async function generateMetadata({ params }: { params: Promise<{ country: string }> }): Promise<Metadata> {
  const { country } = await params
  const review = await getCountryReview(country)
  const c = getCountry(country)
  if (!review || !c) return {}
  const url = `${BASE}/review/2026/${country}`
  return {
    title: `${c.name} 2026 in review: ${review.title} | 24EcoNews`,
    description: review.standfirst,
    alternates: { canonical: url },
    openGraph: {
      title: `${c.name}: 2026 in review`,
      description: review.standfirst,
      url,
      siteName: '24EcoNews',
      type: 'article',
      publishedTime: `${REVIEW_PUBLISH_DATE}T00:00:00.000Z`,
    },
  }
}

export default async function CountryReviewPage({ params }: { params: Promise<{ country: string }> }) {
  const { country } = await params
  const c = getCountry(country)
  const review = await getCountryReview(country)
  if (!c || !review) notFound()

  const url = `${BASE}/review/2026/${country}`
  const i = REVIEW_ORDER.indexOf(country)
  const next = REVIEW_ORDER[(i + 1) % REVIEW_ORDER.length]
  const nextCountry = getCountry(next)
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'NewsArticle',
    headline: `${c.name}: 2026 in review — ${review.title}`,
    datePublished: `${REVIEW_PUBLISH_DATE}T00:00:00.000Z`,
    author: { '@type': 'Organization', name: '24EcoNews' },
    publisher: { '@type': 'Organization', name: '24EcoNews' },
    description: review.standfirst,
    mainEntityOfPage: { '@type': 'WebPage', '@id': url },
  }

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <article className="max-w-3xl mx-auto px-4 sm:px-6 py-10">
        <Link href="/review/2026" className="text-sm text-slate-500 hover:text-slate-900 transition-colors">
          ← 2026 Mercosur in Review
        </Link>
        <p className="text-xs font-bold uppercase tracking-widest text-red-600 mt-6 mb-3">
          {c.flag}&nbsp; {c.name} · 2026 in review
        </p>
        <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 leading-tight tracking-tight mb-4 font-serif">{review.title}</h1>
        {review.standfirst && <p className="text-lg text-slate-600 leading-relaxed mb-6">{review.standfirst}</p>}
        <ShareBar title={review.title} canonicalUrl={url} label="Share this review" />
        <div
          className="mt-8 text-slate-800 leading-relaxed [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-slate-900 [&_h2]:mt-10 [&_h2]:mb-3 [&_p]:mb-4 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:mb-6 [&_li]:mb-2 [&_strong]:text-slate-900"
          dangerouslySetInnerHTML={{ __html: review.html }}
        />
        <div className="mt-12 pt-6 border-t border-slate-100 flex justify-between text-sm">
          <Link href="/review/2026" className="text-slate-500 hover:text-slate-900">All eight countries</Link>
          {nextCountry && (
            <Link href={`/review/2026/${next}`} className="font-semibold text-red-600 hover:text-red-700">
              Next: {nextCountry.flag} {nextCountry.name} →
            </Link>
          )}
        </div>
      </article>
    </>
  )
}
