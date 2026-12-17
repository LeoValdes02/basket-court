import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Comentario, Pagina, Partido } from './model/partido';
import { Reserva } from './model/reserva';

@Injectable({ providedIn: 'root' })
export class ServicioPartidos {
  private http = inject(HttpClient);
  private api = '/rest/partidos';

  obtenerPartidos(q: string, pagina: number, favoritos: boolean) {
    return this.http.get<Pagina>(this.api, {
      params: { q, pagina, favoritos: favoritos ? 1 : 0 },
    });
  }

  obtenerDetallesPartido(id: number) {
    return this.http.get<Partido>(this.api + '/' + id);
  }

  like(id: number) {
    return this.http.post<{ activo: boolean; likes: number }>(this.api + '/' + id + '/like', {});
  }

  comentarios(id: number) {
    return this.http.get<Comentario[]>(this.api + '/' + id + '/comentarios');
  }

  comentar(id: number, nombre: string, texto: string) {
    return this.http.post<Comentario[]>(this.api + '/' + id + '/comentarios', { nombre, texto });
  }

  registrarReserva(reserva: Reserva, id: number) {
    return this.http.post<{ id?: number; url?: string; total: number; simulacion: boolean }>(
      this.api + '/' + id + '/reservas',
      reserva,
    );
  }
}
