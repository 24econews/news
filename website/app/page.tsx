import Link from 'next/link'
import HolidayNotice from '@/components/HolidayNotice'
import type { Metadata } from 'next'
import { countries, getActiveCountries, type Country } from '@/lib/countries'
import { getCountryDigests, getDigest, formatDate, extractTeaser, type DigestContent } from '@/lib/digests'
import { getAllOpeds, extractOpedExcerpt } from '@/lib/oped'
import { buildDigestUrl, buildOpinionUrl } from '@/lib/slugify'
import { getAllBriefings } from '@/lib/weekly'
import { reviewPublished } from '@/lib/review'
import NewsletterSignup from '@/components/NewsletterSignup'

const BASE = 'https://www.24econews.com'

const SITE_TITLE = '24EcoNews — Global Economic Intelligence'
const SITE_DESCRIPTION =
  'Daily economic coverage of Argentina, Brazil, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia: country digests with our analysis, a weekly briefing and opinion.'

export const metadata: Metadata = {
  title: SITE_TITLE,
  description: SITE_DESCRIPTION,
  alternates: { canonical: BASE },
  openGraph: {
    title: SITE_TITLE,
    description: SITE_DESCRIPTION,
    url: BASE,
    siteName: '24EcoNews',
    locale: 'en_US',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: SITE_TITLE,
    description: SITE_DESCRIPTION,
  },
}

export default async function HomePage() {
  const activeCountries = getActiveCountries()

  const [latestMetaEntries, allOpeds, briefings] = await Promise.all([
    Promise.all(
      activeCountries.map(async (c) => {
        const digests = await getCountryDigests(c.slug)
        return [c.slug, digests[0] ?? null] as const
      })
    ),
    getAllOpeds(),
    getAllBriefings(),
  ])
  const latestBriefing = briefings[0] ?? null
  // The year-end special edition leads the page until the end of January.
  const featureReview = reviewPublished() && new Date().toISOString().slice(0, 10) <= '2027-01-31'
  const latestMetaBySlug = Object.fromEntries(latestMetaEntries)
  const latestOpeds = allOpeds.slice(0, 3)

  const latestContentBySlug = Object.fromEntries(
    await Promise.all(
      activeCountries.map(async (c) => {
        const meta = latestMetaBySlug[c.slug]
        if (!meta) return [c.slug, null] as const
        const content = await getDigest(c.slug, meta.date)
        return [c.slug, content] as const
      })
    )
  )

  const allWithContent: Array<{ country: Country; content: DigestContent; title: string }> = activeCountries
    .flatMap((c) => {
      const content = latestContentBySlug[c.slug]
      if (!content) return []
      // Prefer title from getCountryDigests() (.md source) — confirmed working
      const title = latestMetaBySlug[c.slug]?.title || content.title || ''
      console.log(`[homepage] ${c.slug} title="${title}"`)
      return [{ country: c, content, title }]
    })
    .sort((a, b) => b.content.date.localeCompare(a.content.date))

  return (
    <div className="bg-white">
      <HolidayNotice />

      {/* ── FROM THE EDITORS — our original work leads the page ── */}
      {(featureReview || latestBriefing) && (
        <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-10 pb-4">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {featureReview ? (
              <Link
                href="/review/2026"
                className="lg:col-span-2 block bg-slate-900 text-white p-8 sm:p-10 hover:bg-slate-800 transition-colors"
              >
                <span className="text-xs font-bold uppercase tracking-widest text-amber-400">Special edition</span>
                <h2 className="mt-3 text-3xl sm:text-4xl font-bold font-serif leading-tight">2026 Mercosur in Review</h2>
                <p className="mt-4 text-slate-300 leading-relaxed max-w-xl">
                  Eight economies, eight columnists, and what to watch in 2027: a review of the year for Argentina,
                  Brazil, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia, and our columnists&apos; verdicts.
                </p>
                <span className="mt-6 inline-block text-sm font-semibold text-amber-400">Read the special edition →</span>
              </Link>
            ) : latestBriefing ? (
              <Link
                href={`/briefing/${latestBriefing.date}`}
                className="lg:col-span-2 block bg-slate-900 text-white p-8 sm:p-10 hover:bg-slate-800 transition-colors"
              >
                <span className="text-xs font-bold uppercase tracking-widest text-amber-400">
                  Mercosur Weekly Briefing · {formatDate(latestBriefing.date)}
                </span>
                <h2 className="mt-3 text-3xl sm:text-4xl font-bold font-serif leading-tight">{latestBriefing.title}</h2>
                {latestBriefing.standfirst && (
                  <p className="mt-4 text-slate-300 leading-relaxed max-w-xl line-clamp-4">{latestBriefing.standfirst}</p>
                )}
                <span className="mt-6 inline-block text-sm font-semibold text-amber-400">Read the briefing →</span>
              </Link>
            ) : null}
            <div className="flex flex-col gap-6">
              {featureReview && latestBriefing && (
                <Link
                  href={`/briefing/${latestBriefing.date}`}
                  className="block border border-slate-200 p-6 hover:border-slate-400 hover:shadow-sm transition-all"
                >
                  <span className="text-xs font-bold uppercase tracking-widest text-red-600">Weekly Briefing</span>
                  <h3 className="mt-2 text-lg font-bold text-slate-900 font-serif leading-snug line-clamp-3">{latestBriefing.title}</h3>
                  <p className="mt-2 text-xs text-slate-500">{formatDate(latestBriefing.date)} · John Dominguez, Editor</p>
                </Link>
              )}
              <div className="border border-slate-200 p-6 bg-slate-50">
                <p className="text-sm font-bold text-slate-900 mb-1">How we work</p>
                <p className="text-sm text-slate-600 leading-relaxed">
                  Local business press in eight countries, AI-assisted drafting, every figure checked against its
                  source, and our own analysis on top.
                </p>
                <Link href="/editorial-standards" className="mt-3 inline-block text-sm font-semibold text-red-600 hover:text-red-700">
                  Our editorial standards →
                </Link>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* ── LATEST OPINION ── */}
      {latestOpeds.length > 0 && (
        <section className="border-t border-slate-100 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
            <div className="flex items-center gap-3 mb-8">
              <span className="inline-flex items-center px-2.5 py-1 border-2 border-slate-900 text-slate-900 text-xs font-bold uppercase tracking-widest">
                Opinion
              </span>
              <h2 className="text-2xl font-bold text-slate-900 font-serif italic">Latest Opinion</h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {latestOpeds.map((oped) => {
                const excerpt = extractOpedExcerpt(oped.paragraphs)
                return (
                  <Link
                    key={`${oped.slug}-${oped.date}`}
                    href={buildOpinionUrl(oped.slug, oped.date, oped.title)}
                    className="block border border-slate-200 bg-white p-6 hover:border-slate-400 hover:shadow-sm transition-all group"
                  >
                    <div className="flex flex-wrap items-center gap-2 mb-3">
                      <span className="inline-flex items-center px-2 py-0.5 border border-slate-900 text-slate-900 text-[10px] font-bold uppercase tracking-widest">
                        Opinion
                      </span>
                      <span className="text-xs font-semibold text-slate-700">{oped.personaName}</span>
                    </div>
                    <h3 className="text-lg font-bold text-slate-900 leading-snug mb-2 font-serif group-hover:text-red-700 transition-colors line-clamp-2">
                      {oped.title}
                    </h3>
                    {excerpt && (
                      <p className="text-slate-600 text-sm leading-relaxed mb-3 line-clamp-2">{excerpt}</p>
                    )}
                    <p className="text-xs text-slate-400">{formatDate(oped.date)}</p>
                  </Link>
                )
              })}
            </div>
            <div className="mt-6">
              <Link href="/opinion" className="text-sm font-semibold text-red-600 hover:text-red-700 transition-colors">
                More Opinion →
              </Link>
            </div>
          </div>
        </section>
      )}

      {/* ── NEWSLETTER SIGNUP ── */}
      <section className="bg-slate-50 border-y border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900 mb-1">
              Get the Weekly Mercosur Briefing in your inbox
            </h2>
            <p className="text-slate-500 text-sm">
              One email every Friday. The region&apos;s biggest economic stories, distilled.
            </p>
          </div>
          <NewsletterSignup />
        </div>
      </section>

      {/* ── TODAY'S BRIEFINGS ── */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
        <h2 className="text-2xl font-bold text-slate-900 mb-8 pl-4 border-l-4 border-red-600">
          Today&apos;s Country Digests
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {allWithContent.map(({ country: c, content, title }) => {
            const teaser = extractTeaser(content.rawContent)
            return (
              <div
                key={c.slug}
                className="border border-slate-200 bg-white p-6 hover:shadow-md transition-shadow"
              >
                <span className="text-xs font-bold uppercase tracking-widest text-red-600 mb-3 block">
                  {c.flag}&nbsp; {c.name}
                </span>
                <h3 className="text-xl font-bold text-slate-900 leading-snug mb-2 line-clamp-2">
                  <Link
                    href={buildDigestUrl(c.slug, content.date, title)}
                    className="hover:text-red-600 transition-colors"
                  >
                    {title || 'Read Today\'s Analysis'}
                  </Link>
                </h3>
                <p className="text-xs text-slate-500 mb-4">{formatDate(content.date)}</p>
                {teaser && (
                  <p className="text-slate-600 text-sm leading-relaxed mb-4 line-clamp-3">
                    {teaser}
                  </p>
                )}
                <Link
                  href={buildDigestUrl(c.slug, content.date, title)}
                  className="text-sm font-semibold text-red-600 hover:text-red-700 transition-colors"
                >
                  Read Analysis →
                </Link>
              </div>
            )
          })}
        </div>
      </section>

      {/* ── COVERAGE MAP ── */}
      <section id="countries" className="border-t border-slate-100 bg-white">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
          <h2 className="text-2xl font-bold text-slate-900 mb-8">Our Coverage</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
            {countries.map((country) => {
              const meta = country.active ? (latestMetaBySlug[country.slug] ?? null) : null

              if (!country.active) {
                return (
                  <div
                    key={country.slug}
                    className="bg-white border border-slate-200 p-5 opacity-50 cursor-not-allowed"
                  >
                    <div className="text-3xl mb-2">{country.flag}</div>
                    <p className="font-semibold text-slate-700 text-sm">{country.name}</p>
                    <span className="inline-block mt-2 px-2 py-0.5 bg-slate-100 text-slate-500 text-xs font-medium uppercase tracking-wide">
                      Coming Soon
                    </span>
                  </div>
                )
              }

              return (
                <Link
                  key={country.slug}
                  href={`/${country.slug}`}
                  className="bg-white border border-slate-200 p-5 hover:border-red-300 hover:shadow-sm transition-all group"
                >
                  <div className="text-3xl mb-2">{country.flag}</div>
                  <p className="font-semibold text-slate-900 text-sm group-hover:text-red-600 transition-colors">
                    {country.name}
                  </p>
                  {meta && (
                    <p className="text-xs text-slate-500 mt-1">Latest: {formatDate(meta.date)}</p>
                  )}
                  {meta?.title ? (
                    <p className="text-xs text-slate-600 mt-1 line-clamp-2 leading-snug">
                      {meta.title}
                    </p>
                  ) : null}
                </Link>
              )
            })}
          </div>
        </div>
      </section>

      {/* ── ABOUT STRIP ── */}
      <section className="bg-slate-50 border-t border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10">
          <p className="text-slate-600 text-sm leading-relaxed max-w-2xl">
            24EcoNews covers the economies of South America every weekday: country digests with our own
            analysis, a weekly briefing and eight opinion columnists.{' '}
            <Link href="/editorial-standards" className="text-red-600 hover:text-red-700 font-medium">How we work →</Link>
          </p>
        </div>
      </section>

    </div>
  )
}
