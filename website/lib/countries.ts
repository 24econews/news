export interface Country {
  slug: string
  name: string
  flag: string
  language: string
  active: boolean
  sources: string[]
}

export const countries: Country[] = [
  {
    slug: 'argentina',
    name: 'Argentina',
    flag: '🇦🇷',
    language: 'es',
    active: true,
    sources: ['Infobae', 'Clarín', 'La Nación'],
  },
  {
    slug: 'brazil',
    name: 'Brazil',
    flag: '🇧🇷',
    language: 'pt',
    active: true,
    sources: ['Folha de S.Paulo', 'Valor Econômico', 'InfoMoney'],
  },
  {
    slug: 'uruguay',
    name: 'Uruguay',
    flag: '🇺🇾',
    language: 'es',
    active: true,
    sources: ['El País Uruguay', 'El Observador', 'La Diaria'],
  },
  {
    slug: 'paraguay',
    name: 'Paraguay',
    flag: '🇵🇾',
    language: 'es',
    active: true,
    sources: ['ABC Color', 'La Nación Paraguay', 'Última Hora'],
  },
  {
    slug: 'chile',
    name: 'Chile',
    flag: '🇨🇱',
    language: 'es',
    active: true,
    sources: ['Diario Financiero', 'La Tercera', 'La Nación'],
  },
  {
    slug: 'bolivia',
    name: 'Bolivia',
    flag: '🇧🇴',
    language: 'es',
    active: true,
    sources: ['El Deber', 'Opinión Bolivia', 'Los Tiempos'],
  },
  // Peru and Colombia: added 2026-12. Active from the start so that Bluesky
  // links to their first digests don't hit a 404 (inactive countries 404).
  {
    slug: 'peru',
    name: 'Peru',
    flag: '🇵🇪',
    language: 'es',
    active: true,
    sources: ['Gestión', 'El Comercio', 'La República'],
  },
  {
    slug: 'colombia',
    name: 'Colombia',
    flag: '🇨🇴',
    language: 'es',
    active: true,
    sources: ['La República', 'Portafolio', 'El Tiempo'],
  },
]

export function getCountry(slug: string): Country | undefined {
  return countries.find((c) => c.slug === slug)
}

export function getActiveCountries(): Country[] {
  return countries.filter((c) => c.active)
}
