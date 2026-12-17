import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Comentario, Partido } from '../model/partido';
import { ServicioPartidos } from '../servicio-partidos';
import { fecha, precio } from '../formato';

@Component({
  selector: 'app-detalles-partido',
  imports: [RouterLink, FormsModule],
  templateUrl: './detalles-partido.html',
  styleUrl: './detalles-partido.css',
})
export class DetallesPartido {
  servicio = inject(ServicioPartidos);
  ruta = inject(ActivatedRoute);
  id = 0;
  partido = signal<Partido | null>(null);
  comentarios = signal<Comentario[]>([]);
  error = signal('');
  errorComentario = signal('');
  enviando = signal(false);
  cambiando = signal(false);
  nombre = '';
  texto = '';
  fecha = fecha;
  precio = precio;

  ngOnInit() {
    this.id = Number(this.ruta.snapshot.paramMap.get('id'));
    this.servicio.obtenerDetallesPartido(this.id).subscribe({
      next: (p) => {
        this.partido.set(p);
        this.servicio.comentarios(this.id).subscribe({
          next: (c) => this.comentarios.set(c),
          error: () => this.errorComentario.set('No se pudieron leer los comentarios.'),
        });
      },
      error: () => this.error.set('No se pudo encontrar el partido.'),
    });
  }

  like() {
    if (this.cambiando()) return;
    this.cambiando.set(true);
    this.servicio.like(this.id).subscribe({
      next: (r) => {
        this.partido.update((p) => (p ? { ...p, ...r } : p));
        this.cambiando.set(false);
        this.error.set('');
      },
      error: () => {
        this.error.set('No se pudo guardar el favorito.');
        this.cambiando.set(false);
      },
    });
  }

  comentar() {
    if (this.enviando()) return;
    this.enviando.set(true);
    this.servicio.comentar(this.id, this.nombre, this.texto).subscribe({
      next: (c) => {
        this.comentarios.set(c);
        this.texto = '';
        this.errorComentario.set('');
        this.enviando.set(false);
      },
      error: (e) => {
        this.errorComentario.set(e.error?.error || 'No se pudo publicar el comentario.');
        this.enviando.set(false);
      },
    });
  }
}
