export interface Partido {
  id: number;
  equipo_local: string;
  equipo_visitante: string;
  pabellon: string;
  ciudad: string;
  fecha: string;
  precio_entrada: number;
  puntos_local: number | null;
  puntos_visitante: number | null;
  estado: string;
  notas: string;
  imagen: string;
  likes: number;
  activo: boolean;
  stripe?: boolean;
}

export interface Pagina {
  items: Partido[];
  total: number;
  siguiente: number | null;
}

export interface Comentario {
  id: number;
  nombre: string;
  texto: string;
  creado: string;
}
