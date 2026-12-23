import Link from 'next/link'
import HolidayNotice from '@/components/HolidayNotice'
import type { Metadata } from 'next'
import { getActiveCountries } from '@/lib/countries'
import { extractTeaser, type DigestContent } from '@/lib/digests'
import {
  FRENCH_COUNTRY_NAMES,
  formatDateFr,
  frenchDigestUrl,
  getFrenchDigest,
  listFrenchDates,
} from '@/lib/french'
import { getAllFrenchOpeds, extractOpedExcerpt, frenchOpinionUrl } from '@/lib/oped'

const BASE = 'https://www.24econews.com'
const TITLE = '24EcoNews en français — l’économie de l’Amérique du Sud, chaque jour'
const DESCRIPTION =
  'Chaque matin, l’essentiel de l’actualité économique de l’Argentine, du Brésil, du Chili, de l’Uruguay, du Paraguay, de la Bolivie, du Pérou et de la Colombie, en français.'

export const revalidate = 300

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  alternates: {
    canonical: `${BASE}/fr`,
    languages: { en: BASE, fr: `${BASE}/fr`, 'x-default': BASE },
  },
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    url: `${BASE}/fr`,
    siteName: '24EcoNews',
    locale: 'fr_FR',
    type: 'website',
  },
}

export default async function FrenchHomePage() {
  const latest = (
    await Promise.all(
      getActiveCountries().map(async (c) => {
        const [date] = await listFrenchDates(c.slug)
        if (!date) return null
        const digest = await getFrenchDigest(c.slug, date)
        return digest?.title ? { country: c, digest } : null
      })
    )
  )
    .filter((x): x is { country: ReturnType<typeof getActiveCountries>[number]; digest: DigestContent } => !!x)
    .sort((a, b) => b.digest.date.localeCompare(a.digest.date))

  const tribunes = (await getAllFrenchOpeds()).slice(0, 3)

  return (
    <div className="bg-white" lang="fr">
      <HolidayNotice lang="fr" />
      <section className="border-b border-slate-200 bg-slate-50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 tracking-tight mb-2">
              L’économie de l’Amérique du Sud, chaque jour
            </h1>
            <p className="text-slate-600 max-w-2xl">
              Huit pays, une analyse par pays chaque matin : Argentine, Brésil, Chili, Uruguay, Paraguay,
              Bolivie, Pérou et Colombie.
            </p>
          </div>
          <Link
            href="/"
            hrefLang="en"
            className="text-sm font-semibold text-red-600 hover:text-red-700 transition-colors shrink-0"
          >
            Read in English →
          </Link>
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
        <h2 className="text-2xl font-bold text-slate-900 mb-8 pl-4 border-l-4 border-red-600">
          Les analyses du jour
        </h2>
        {latest.length === 0 ? (
          <p className="text-slate-600">Les premières analyses en français arrivent très bientôt.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {latest.map(({ country: c, digest }) => {
              const href = frenchDigestUrl(c.slug, digest.date, digest.title)
              const teaser = extractTeaser(digest.rawContent)
              return (
                <div key={c.slug} className="border border-slate-200 bg-white p-6 hover:shadow-md transition-shadow">
                  <span className="text-xs font-bold uppercase tracking-widest text-red-600 mb-3 block">
                    {c.flag}&nbsp; {FRENCH_COUNTRY_NAMES[c.slug] ?? c.name}
                  </span>
                  <h3 className="text-xl font-bold text-slate-900 leading-snug mb-2 line-clamp-2">
                    <Link href={href} className="hover:text-red-600 transition-colors">
                      {digest.title}
                    </Link>
                  </h3>
                  <p className="text-xs text-slate-500 mb-4">{formatDateFr(digest.date)}</p>
                  {teaser && <p className="text-slate-600 text-sm leading-relaxed mb-4 line-clamp-3">{teaser}</p>}
                  <Link href={href} className="text-sm font-semibold text-red-600 hover:text-red-700 transition-colors">
                    Lire l’analyse →
                  </Link>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {tribunes.length > 0 && (
        <section className="border-t border-slate-100 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
            <div className="flex items-center gap-3 mb-8">
              <span className="inline-flex items-center px-2.5 py-1 border-2 border-slate-900 text-slate-900 text-xs font-bold uppercase tracking-widest">
                Tribunes
              </span>
              <h2 className="text-2xl font-bold text-slate-900 font-serif italic">Les dernières tribunes</h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {tribunes.map((o) => {
                const excerpt = extractOpedExcerpt(o.paragraphs)
                return (
                  <Link
                    key={`${o.slug}-${o.date}`}
                    href={frenchOpinionUrl(o.slug, o.date, o.title)}
                    className="block border border-slate-200 bg-white p-6 hover:border-slate-400 hover:shadow-sm transition-all group"
                  >
                    <p className="text-xs font-semibold text-slate-700 mb-3">{o.personaName}</p>
                    <h3 className="text-lg font-bold text-slate-900 leading-snug mb-2 font-serif group-hover:text-red-700 transition-colors line-clamp-2">
                      {o.title}
                    </h3>
                    {excerpt && <p className="text-slate-600 text-sm leading-relaxed mb-3 line-clamp-2">{excerpt}</p>}
                    <p className="text-xs text-slate-400">{formatDateFr(o.date)}</p>
                  </Link>
                )
              })}
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
