import Link from 'next/link'
import type { Metadata } from 'next'
import { getAllBriefings } from '@/lib/weekly'
import { formatDate } from '@/lib/digests'

const BASE = 'https://www.24econews.com'
export const revalidate = 300

export const metadata: Metadata = {
  title: 'John Dominguez, Editor | 24EcoNews',
  description:
    'John Dominguez is the editorial byline of 24EcoNews, used for the Mercosur Weekly Briefing and editor’s notes.',
  alternates: { canonical: `${BASE}/author/john-dominguez` },
}

export default async function JohnDominguezPage() {
  const briefings = await getAllBriefings()
  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12 text-slate-600 leading-relaxed">
      <p className="text-xs font-bold uppercase tracking-widest text-red-600 mb-3">Editor</p>
      <h1 className="text-3xl font-bold text-slate-900 mb-4">John Dominguez</h1>
      <p className="mb-4">
        &ldquo;John Dominguez, Editor&rdquo; is the editorial byline of 24EcoNews. It signs the Mercosur Weekly
        Briefing, which goes out every Friday, and the editor&apos;s notes on our special editions. It stands for the
        judgment of the editorial team as a whole, not for a single staff member.
      </p>
      <p className="mb-8">
        Each briefing reads the week&apos;s digests across our eight countries, connects the stories that belong
        together, sets out what to watch next week and presents our columnists&apos; arguments. How the briefing is
        produced and checked is described in our{' '}
        <Link href="/editorial-standards" className="text-red-600 hover:text-red-700 underline underline-offset-2">editorial standards</Link>.
        To reach the editor, write to{' '}
        <a href="mailto:contact-the-team@24econews.com" className="text-red-600 hover:text-red-700 underline underline-offset-2">contact-the-team@24econews.com</a>.
      </p>
      <h2 className="text-xl font-bold text-slate-900 border-l-4 border-red-600 pl-3 mb-4">Weekly briefings</h2>
      <ul className="divide-y divide-slate-100">
        {briefings.map((b) => (
          <li key={b.date} className="py-3">
            <Link href={`/briefing/${b.date}`} className="font-semibold text-slate-900 hover:text-red-700">{b.title}</Link>
            <p className="text-xs text-slate-500">{formatDate(b.date)}</p>
          </li>
        ))}
      </ul>
    </div>
  )
}
