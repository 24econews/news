import Link from 'next/link'
import type { Metadata } from 'next'

const BASE = 'https://www.24econews.com'

export const metadata: Metadata = {
  title: 'Editorial standards | 24EcoNews',
  description:
    'How 24EcoNews chooses its sources, uses AI, checks figures, separates news from opinion and corrects mistakes.',
  alternates: { canonical: `${BASE}/editorial-standards` },
}

const SOURCES: Array<[string, string]> = [
  ['Argentina', 'Infobae, La Nación, Ámbito Financiero, El Cronista'],
  ['Brazil', 'Valor Econômico, Folha de S.Paulo, InfoMoney, Brazil Journal'],
  ['Chile', 'Diario Financiero, La Tercera, La Nación, SOFOFA'],
  ['Uruguay', 'El País, El Observador, La Diaria, Montevideo Portal, Uruguay Economía'],
  ['Paraguay', 'ABC Color, Última Hora, La Nación, Hoy'],
  ['Bolivia', 'El Deber, Los Tiempos, Opinión, Bolivia Economía'],
  ['Peru', 'Gestión, El Comercio, La República, RPP, Andina, Semana Económica'],
  ['Colombia', 'Portafolio, La República, El Tiempo, El Espectador, Valora Analitik'],
]

function H2({ children }: { children: React.ReactNode }) {
  return <h2 className="text-xl font-bold text-slate-900 border-l-4 border-red-600 pl-3 mt-10 mb-4">{children}</h2>
}

export default function EditorialStandardsPage() {
  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12 text-slate-600 leading-relaxed">
      <h1 className="text-3xl font-bold text-slate-900 mb-4">Editorial standards</h1>
      <p className="mb-4">
        24EcoNews covers the economies of Argentina, Brazil, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia
        every weekday. This page explains how that coverage is produced, where AI is used, how we check it and how we
        correct it when we get something wrong.
      </p>

      <H2>Our sources</H2>
      <p className="mb-4">
        Each daily digest is built from the business and economic reporting of established news outlets in the
        country concerned, read in Spanish or Portuguese. Official data releases, central bank statements and
        international institutions (IMF, World Bank, ECLAC) enter our coverage through that reporting. The outlets we
        currently monitor:
      </p>
      <ul className="mb-4 space-y-1 text-sm">
        {SOURCES.map(([c, s]) => (
          <li key={c}><span className="font-semibold text-slate-800">{c}:</span> {s}</li>
        ))}
      </ul>
      <p className="mb-4">
        Digests name their sources in the text (&ldquo;according to Valor Econômico&rdquo;). We do not republish
        articles; we select, connect and explain.
      </p>

      <H2>How AI is used</H2>
      <p className="mb-4">
        We use AI openly, and every AI-assisted piece is labelled. Software gathers the day&apos;s reporting; an AI
        model ranks the stories by economic significance and drafts one narrative per country. A second step writes
        the <strong className="text-slate-800">&ldquo;Why it matters&rdquo;</strong> box at the top of each digest:
        our own analysis of how the day&apos;s news fits the trend of recent weeks, drawn from our archive. Stories
        that connect across borders are linked between countries. The French edition is a translation of the English
        one, checked for identical figures and structure.
      </p>
      <p className="mb-4">
        The editorial team chooses the sources and the coverage priorities, writes and maintains the rules the
        drafting follows, reviews the output, and decides on corrections and special editions such as our{' '}
        <Link href="/review/2026" className="text-red-600 hover:text-red-700 underline underline-offset-2">2026 Mercosur in Review</Link>.
      </p>

      <H2>How we check figures</H2>
      <p className="mb-4">
        Numbers are what our readers act on, so they get the strictest treatment. The drafting rules forbid any
        figure, date or name that is not in the day&apos;s source reporting. After drafting, an automatic check
        compares every number in the digest (percentages, amounts, basis points, written-out numbers) with the
        source articles in their original language. A figure that cannot be matched is sent back for correction;
        if the correction would add anything new, it is refused. The weekly briefing and the &ldquo;Why it
        matters&rdquo; analysis go through the same check, and a box that fails it is not published.
      </p>

      <H2>News and opinion</H2>
      <p className="mb-4">
        Our daily digests and the weekly briefing aim to be neutral reporting. Opinion is published separately,
        under a clear &ldquo;Opinion&rdquo; label, by eight recurring columnists, each with a declared perspective:
        market-liberal, social-democratic, regional-sovereigntist, geopolitical-realist, institutionalist, and
        specialists in agriculture, technology and commodities. The columnists are editorial personas: each column is
        drafted with AI to that perspective and must rest on facts from our own reporting. Their views are theirs, not
        those of 24EcoNews.
      </p>

      <H2>Bylines</H2>
      <p className="mb-4">
        The weekly Mercosur Briefing and editor&apos;s notes are signed{' '}
        <Link href="/author/john-dominguez" className="text-red-600 hover:text-red-700 underline underline-offset-2">John Dominguez, Editor</Link>:
        a recurring editorial byline that represents the team&apos;s judgment, not a single staff member.
      </p>

      <H2>Corrections</H2>
      <p className="mb-4">
        When we get a fact wrong, we correct the page and add a dated note saying what changed. We do not silently
        rewrite published figures. If a technical fault damages a page, we keep it in the archive with an
        editor&apos;s note rather than delete it. To report an error, write to{' '}
        <a href="mailto:contact-the-team@24econews.com" className="text-red-600 hover:text-red-700 underline underline-offset-2">contact-the-team@24econews.com</a>{' '}
        with the page address; we review every report.
      </p>

      <H2>Independence</H2>
      <p className="mb-4">
        24EcoNews is independent. It is not affiliated with any government, party, bank or company in the region, and
        no one pays to appear in or influence our coverage. Advertising, where shown, is served by Google and has no
        say over editorial content. See our <Link href="/privacy" className="text-red-600 hover:text-red-700 underline underline-offset-2">privacy policy</Link> for
        how ads and analytics use cookies.
      </p>
    </div>
  )
}
