import { Routes } from '@angular/router';
import { Partidos } from './partidos/partidos';
import { DetallesPartido } from './detalles-partido/detalles-partido';
import { RegistroReserva } from './registro-reserva/registro-reserva';

export const routes: Routes = [
  { path: '', redirectTo: 'partidos', pathMatch: 'full' },
  { path: 'partidos', component: Partidos },
  { path: 'detalles-partido/:id', component: DetallesPartido },
  { path: 'registro-reserva/:id', component: RegistroReserva },
  { path: '**', redirectTo: 'partidos' },
];
