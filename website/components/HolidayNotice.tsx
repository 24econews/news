import Link from 'next/link'
import { reviewPublished } from '@/lib/review'

// Holiday break notice. Shown on the front pages, and on the last digests
// before the break, until the day publication resumes. Edit or empty
// HOLIDAY to change or remove it.

const HOLIDAY = {
  lastDigestDate: '2026-12-23', // digests of this date carry the notice
  until: '2027-01-04', // the notice disappears on this day (UTC)
  en: 'Holiday Season Break — 24EcoNews is taking a short pause. Daily briefings resume on Monday, January 4, and the weekly newsletter on Friday, January 8. Happy holidays!',
  fr: 'Un break pour les fêtes — 24EcoNews fait une courte pause. Les analyses quotidiennes reprennent le lundi 4 janvier, et la newsletter hebdomadaire le vendredi 8 janvier. Bonnes fêtes !',
}

export function holidayActive(): boolean {
  return new Date().toISOString().slice(0, 10) < HOLIDAY.until
}

export function isLastDigestBeforeBreak(date: string): boolean {
  return date === HOLIDAY.lastDigestDate
}

export default function HolidayNotice({ lang = 'en' }: { lang?: 'en' | 'fr' }) {
  if (!holidayActive()) return null
  return (
    <div className="bg-red-50 border-b border-red-100" lang={lang}>
      <p className="max-w-6xl mx-auto px-4 sm:px-6 py-3 text-sm text-red-800 text-center">
        {HOLIDAY[lang]}
        {reviewPublished() && (
          <>
            {' '}
            <Link href="/review/2026" className="font-semibold underline hover:text-red-900">
              {lang === 'fr' ? 'Lire notre bilan 2026 du Mercosur (en anglais) →' : 'Read our 2026 Mercosur in Review →'}
            </Link>
          </>
        )}
      </p>
    </div>
  )
}
