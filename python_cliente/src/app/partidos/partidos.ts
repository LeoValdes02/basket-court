import { Component, HostListener, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Partido } from '../model/partido';
import { ServicioPartidos } from '../servicio-partidos';
import { equipo, fecha, precio } from '../formato';

@Component({
  selector: 'app-partidos',
  imports: [FormsModule, RouterLink],
  templateUrl: './partidos.html',
  styleUrl: './partidos.css',
})
export class Partidos {
  servicio = inject(ServicioPartidos);
  ruta = inject(ActivatedRoute);
  router = inject(Router);
  partidos = signal<Partido[]>([]);
  siguiente = signal<number | null>(1);
  total = signal(0);
  cargando = signal(false);
  error = signal('');
  cambiando = signal<number | null>(null);
  busqueda = '';
  filtro = '';
  favoritos = false;
  fecha = fecha;
  equipo = equipo;
  precio = precio;

  ngOnInit() {
    this.ruta.queryParamMap.subscribe((params) => {
      this.busqueda = this.filtro = params.get('q') || '';
      this.favoritos = params.get('favoritos') === '1';
      this.reiniciar();
    });
  }

  buscar(favoritos = this.favoritos) {
    const q = this.busqueda.trim();
    if (q === this.filtro && favoritos === this.favoritos) {
      this.reiniciar();
      return;
    }
    this.router.navigate(['/partidos'], {
      queryParams: { q: q || null, favoritos: favoritos ? 1 : null },
    });
  }

  limpiar() {
    this.busqueda = '';
    this.buscar(false);
  }

  reiniciar() {
    this.partidos.set([]);
    this.siguiente.set(1);
    this.total.set(0);
    this.cargando.set(false);
    this.cargar();
  }

  cargar() {
    const pagina = this.siguiente();
    if (!pagina || this.cargando()) return;
    const filtro = this.filtro;
    const favoritos = this.favoritos;
    this.cargando.set(true);
    this.error.set('');
    this.servicio.obtenerPartidos(filtro, pagina, favoritos).subscribe({
      next: (r) => {
        if (filtro !== this.filtro || favoritos !== this.favoritos) return;
        this.partidos.update((previos) => [...previos, ...r.items]);
        this.total.set(r.total);
        this.siguiente.set(r.siguiente);
        this.cargando.set(false);
      },
      error: () => {
        if (filtro !== this.filtro || favoritos !== this.favoritos) return;
        this.error.set('No se pudieron cargar los partidos.');
        this.cargando.set(false);
      },
    });
  }

  like(p: Partido) {
    if (this.cambiando()) return;
    this.cambiando.set(p.id);
    this.servicio.like(p.id).subscribe({
      next: (r) => {
        this.cambiando.set(null);
        if (this.favoritos && !r.activo) {
          this.reiniciar();
        } else {
          this.partidos.update((lista) =>
            lista.map((item) => (item.id === p.id ? { ...item, ...r } : item)),
          );
        }
      },
      error: () => {
        this.cambiando.set(null);
        this.error.set('No se pudo guardar el favorito.');
      },
    });
  }

  // Si queda poco para llegar al final, pedimos otra página a Flask.
  @HostListener('window:scroll')
  alDesplazar() {
    if (
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 160 &&
      !this.error()
    ) {
      this.cargar();
    }
  }
}
