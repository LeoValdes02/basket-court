const euros = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' });
const calendario = new Intl.DateTimeFormat('es-ES', {
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});

export function precio(valor: number) {
  return valor === 0 ? 'Gratis' : euros.format(valor);
}

export function fecha(valor: string) {
  return calendario
    .format(new Date(valor.replace(' ', 'T')))
    .replaceAll('.', '')
    .replace(',', '');
}

// Abreviaturas para los equipos de ejemplo y para nuevas altas.
const equipos: Record<string, [string, string]> = {
  'Real Madrid': ['RMA', '#404f9f'],
  'FC Barcelona': ['BAR', '#a3244c'],
  'Valencia Basket': ['VBC', '#ca4f11'],
  Baskonia: ['BAS', '#183c65'],
  Joventut: ['JOV', '#136346'],
  Unicaja: ['UNI', '#217244'],
  'Bilbao Basket': ['BIL', '#222b35'],
  'Gran Canaria': ['GCA', '#9d6607'],
  'UCAM Murcia': ['MUR', '#992e32'],
  Zaragoza: ['ZAR', '#c63132'],
  'Bàsquet Girona': ['GIR', '#af3d25'],
  Tenerife: ['TEN', '#775719'],
};

export function equipo(nombre: string) {
  return equipos[nombre] || [nombre.slice(0, 3).toUpperCase(), '#36567a'];
}
