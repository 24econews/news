import Link from 'next/link'
import type { Metadata } from 'next'
import { getAllBriefings } from '@/lib/weekly'
import { formatDate } from '@/lib/digests'
import NewsletterSignup from '@/components/NewsletterSignup'

const BASE = 'https://www.24econews.com'
export const revalidate = 300

export const metadata: Metadata = {
  title: 'Mercosur Weekly Briefing — all issues | 24EcoNews',
  description:
    'Every Friday, our editor connects the week’s economic stories across Argentina, Brazil, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia. All past issues.',
  alternates: { canonical: `${BASE}/briefing` },
}

export default async function BriefingIndex() {
  const briefings = await getAllBriefings()
  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-10">
      <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 leading-tight tracking-tight mb-3 font-serif">
        Mercosur Weekly Briefing
      </h1>
      <p className="text-lg text-slate-600 leading-relaxed mb-6">
        Every Friday, our editor John Dominguez connects the week&apos;s stories across the eight economies we cover:
        the big picture, what to watch next week, our columnists&apos; arguments and the companies in the news.
      </p>
      <div className="mb-10"><NewsletterSignup /></div>
      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {briefings.map((b) => (
          <li key={b.date} className="py-5">
            <p className="text-xs font-semibold uppercase tracking-widest text-slate-500 mb-1">{formatDate(b.date)}</p>
            <Link href={`/briefing/${b.date}`} className="text-lg font-bold text-slate-900 hover:text-red-700 font-serif leading-snug">
              {b.title}
            </Link>
            {b.standfirst && <p className="text-sm text-slate-600 mt-1 line-clamp-2">{b.standfirst}</p>}
          </li>
        ))}
      </ul>
    </div>
  )
}
