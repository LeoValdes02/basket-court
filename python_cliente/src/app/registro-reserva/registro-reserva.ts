import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Reserva } from '../model/reserva';
import { Partido } from '../model/partido';
import { ServicioPartidos } from '../servicio-partidos';
import { fecha, precio } from '../formato';

@Component({
  selector: 'app-registro-reserva',
  imports: [FormsModule, RouterLink],
  templateUrl: './registro-reserva.html',
  styleUrl: './registro-reserva.css',
})
export class RegistroReserva {
  servicio = inject(ServicioPartidos);
  ruta = inject(ActivatedRoute);
  id = 0;
  reserva = new Reserva();
  partido = signal<Partido | null>(null);
  mensaje = signal('');
  error = signal('');
  ocupado = signal(false);
  fecha = fecha;
  precio = precio;

  ngOnInit() {
    this.id = Number(this.ruta.snapshot.paramMap.get('id'));
    this.servicio.obtenerDetallesPartido(this.id).subscribe({
      next: (p) => this.partido.set(p),
      error: () => this.error.set('No se pudo encontrar el partido.'),
    });
  }

  registrarReserva() {
    if (this.ocupado() || this.mensaje()) return;
    this.ocupado.set(true);
    this.error.set('');
    this.servicio.registrarReserva(this.reserva, this.id).subscribe({
      next: (r) => {
        if (r.url) {
          window.location.assign(r.url);
          return;
        }
        const tipo = r.simulacion ? ' en simulación' : ' sin coste';
        this.mensaje.set(
          'Reserva #' + r.id + ' confirmada' + tipo + '. Total: ' + precio(r.total) + '.',
        );
        this.ocupado.set(false);
      },
      error: (e) => {
        this.ocupado.set(false);
        this.error.set(e.error?.error || 'No se pudo registrar la reserva.');
      },
    });
  }
}
