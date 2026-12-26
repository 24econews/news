import Link from 'next/link'
import { notFound } from 'next/navigation'
import type { Metadata } from 'next'
import { getBriefing } from '@/lib/weekly'
import { formatDate } from '@/lib/digests'
import ShareBar from '@/components/ShareBar'
import NewsletterSignup from '@/components/NewsletterSignup'

const BASE = 'https://www.24econews.com'
export const revalidate = 300

export async function generateMetadata({ params }: { params: Promise<{ date: string }> }): Promise<Metadata> {
  const { date } = await params
  const b = await getBriefing(date)
  if (!b) return {}
  const url = `${BASE}/briefing/${date}`
  const description = b.standfirst || `The Mercosur Weekly Briefing for the week ending ${formatDate(date)}.`
  return {
    title: `${b.title} | Mercosur Weekly Briefing`,
    description,
    alternates: { canonical: url },
    openGraph: { title: b.title, description, url, siteName: '24EcoNews', type: 'article', publishedTime: `${date}T13:00:00.000Z` },
  }
}

export default async function BriefingPage({ params }: { params: Promise<{ date: string }> }) {
  const { date } = await params
  const b = await getBriefing(date)
  if (!b) notFound()
  const url = `${BASE}/briefing/${date}`
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'NewsArticle',
    headline: b.title,
    datePublished: `${date}T13:00:00.000Z`,
    author: { '@type': 'Person', name: 'John Dominguez', url: `${BASE}/author/john-dominguez` },
    publisher: { '@type': 'Organization', name: '24EcoNews' },
    description: b.standfirst,
    mainEntityOfPage: { '@type': 'WebPage', '@id': url },
  }

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
      <article className="max-w-3xl mx-auto px-4 sm:px-6 py-10">
        <Link href="/briefing" className="text-sm text-slate-500 hover:text-slate-900 transition-colors">
          ← All weekly briefings
        </Link>
        <p className="text-xs font-bold uppercase tracking-widest text-red-600 mt-6 mb-3">
          Mercosur Weekly Briefing · {formatDate(date)}
        </p>
        <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 leading-tight tracking-tight mb-4 font-serif">{b.title}</h1>
        {b.standfirst && <p className="text-lg text-slate-600 leading-relaxed mb-3">{b.standfirst}</p>}
        <p className="text-sm text-slate-500 mb-6">
          By <Link href="/author/john-dominguez" className="font-medium text-slate-700 hover:text-red-700">John Dominguez</Link>, Editor
        </p>
        <ShareBar title={b.title} canonicalUrl={url} label="Share this briefing" />
        <div
          className="mt-8 text-slate-800 leading-relaxed [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-slate-900 [&_h2]:mt-10 [&_h2]:mb-3 [&_h3]:font-bold [&_h3]:mt-6 [&_h3]:mb-2 [&_p]:mb-4 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:mb-6 [&_li]:mb-2 [&_strong]:text-slate-900 [&_a]:text-red-700 [&_a]:underline [&_a]:underline-offset-2 [&_hr]:my-8 [&_hr]:border-slate-200"
          dangerouslySetInnerHTML={{ __html: b.html }}
        />
        <div className="mt-12 rounded-xl border border-slate-200 bg-slate-50 p-6">
          <p className="font-bold text-slate-900 mb-1">Get the briefing every Friday</p>
          <p className="text-sm text-slate-600 mb-4">One email a week: the region&apos;s biggest economic stories, with our analysis.</p>
          <NewsletterSignup />
        </div>
      </article>
    </>
  )
}
