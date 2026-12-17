import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ServicioPartidos } from './servicio-partidos';
import { Reserva } from './model/reserva';

describe('ServicioPartidos', () => {
  let servicio: ServicioPartidos;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    servicio = TestBed.inject(ServicioPartidos);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('conserva el filtro al pedir otra página de favoritos', () => {
    servicio.obtenerPartidos('Madrid', 2, true).subscribe();
    const peticion = http.expectOne((r) => r.url === '/rest/partidos');
    expect(peticion.request.params.get('pagina')).toBe('2');
    expect(peticion.request.params.get('favoritos')).toBe('1');
    expect(peticion.request.params.get('q')).toBe('Madrid');
    peticion.flush({ total: 0, items: [], siguiente: null });
  });

  it('envía las entradas del partido sin incluir el importe', () => {
    const reserva = new Reserva();
    reserva.cantidad = 2;
    servicio.registrarReserva(reserva, 8).subscribe();
    const peticion = http.expectOne('/rest/partidos/8/reservas');
    expect(peticion.request.method).toBe('POST');
    expect(peticion.request.body.cantidad).toBe(2);
    expect(peticion.request.body.total).toBeUndefined();
    peticion.flush({ id: 1, total: 42, simulacion: true });
  });
});
