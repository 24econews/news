import Link from 'next/link'
import { notFound } from 'next/navigation'
import type { Metadata } from 'next'
import { getCountry } from '@/lib/countries'
import { getAllCountryReviews, getReviewColumns, reviewPublished } from '@/lib/review'
import { buildOpinionUrl } from '@/lib/slugify'
import { extractOpedExcerpt } from '@/lib/oped'

const BASE = 'https://www.24econews.com'
const TITLE = '2026 Mercosur in Review — South America’s economic year, country by country'
const DESCRIPTION =
  'Eight countries, one year: how Argentina, Brazil, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia came through 2026 — and what our columnists will be watching in 2027.'

export const revalidate = 300

export const metadata: Metadata = {
  title: `${TITLE} | 24EcoNews`,
  description: DESCRIPTION,
  alternates: { canonical: `${BASE}/review/2026` },
  openGraph: { title: TITLE, description: DESCRIPTION, url: `${BASE}/review/2026`, siteName: '24EcoNews', type: 'website' },
}

export default async function Review2026Page() {
  if (!reviewPublished()) notFound()
  const [reviews, columns] = await Promise.all([getAllCountryReviews(), getReviewColumns()])

  return (
    <div className="bg-white">
      <section className="bg-slate-900 text-white">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14">
          <span className="text-xs font-bold uppercase tracking-widest text-red-400">Special edition</span>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3 mb-4 font-serif">2026 Mercosur in Review</h1>
          <p className="text-slate-300 text-lg max-w-3xl leading-relaxed">{DESCRIPTION}</p>
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
        <h2 className="text-2xl font-bold text-slate-900 mb-8 pl-4 border-l-4 border-red-600">The year, country by country</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {reviews.map((r) => {
            const c = getCountry(r.country)
            return (
              <Link
                key={r.country}
                href={`/review/2026/${r.country}`}
                className="block border border-slate-200 p-6 hover:shadow-md hover:border-slate-300 transition-all group"
              >
                <span className="text-xs font-bold uppercase tracking-widest text-red-600 mb-3 block">
                  {c?.flag}&nbsp; {c?.name}
                </span>
                <h3 className="text-xl font-bold text-slate-900 leading-snug mb-2 group-hover:text-red-600 transition-colors">
                  {r.title}
                </h3>
                {r.standfirst && <p className="text-slate-600 text-sm leading-relaxed line-clamp-3">{r.standfirst}</p>}
              </Link>
            )
          })}
        </div>
      </section>

      {columns.length > 0 && (
        <section className="border-t border-slate-100 bg-slate-50">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
            <h2 className="text-2xl font-bold text-slate-900 mb-2 font-serif italic">Our columnists on 2026 — and 2027</h2>
            <p className="text-slate-600 mb-8">Eight perspectives on what the year proved, and what will decide the next one.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {columns.map((o) => (
                <Link
                  key={o.slug}
                  href={buildOpinionUrl(o.slug, o.date, o.title)}
                  className="block bg-white border border-slate-200 p-6 hover:border-slate-400 hover:shadow-sm transition-all group"
                >
                  <p className="text-xs font-semibold text-slate-700 mb-1">{o.personaName}</p>
                  <p className="text-xs text-slate-500 mb-3">{o.lensShort}</p>
                  <h3 className="text-lg font-bold text-slate-900 leading-snug mb-2 font-serif group-hover:text-red-700 transition-colors">
                    {o.title}
                  </h3>
                  <p className="text-slate-600 text-sm leading-relaxed line-clamp-2">{extractOpedExcerpt(o.paragraphs)}</p>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
