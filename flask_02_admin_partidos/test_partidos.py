"""Pruebas locales. Usan una base temporal y no envían peticiones a Stripe."""
import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import stripe
from flask_app import app
from model import conexion, repositorio_partidos as repo

RESERVA = dict(nombre="Ana", apellidos="García", telefono="600000000",
               email="ana@example.com", cantidad=2)
RUTA = "/rest/partidos/1/reservas"


class Pruebas(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        base = patch.object(conexion, "DB_PATH", Path(carpeta.name) / "prueba.db")
        base.start()
        self.addCleanup(base.stop)
        entorno = patch.dict(os.environ, SEED_DEMO="1", STRIPE_SECRET_KEY="",
                              STRIPE_WEBHOOK_SECRET="whsec_local", ADMIN_PASSWORD="contraseña")
        entorno.start()
        self.addCleanup(entorno.stop)
        app.testing = True
        self.cliente = app.test_client()

    def test_paginas_y_busqueda(self):
        ids = []
        for pagina in (1, 2, 3):
            respuesta = self.cliente.get(f"/rest/partidos?pagina={pagina}").json
            ids.extend(p["id"] for p in respuesta["items"])
        self.assertEqual(len(ids), 18)
        self.assertEqual(len(set(ids)), 18)
        self.assertIsNone(respuesta["siguiente"])
        for busqueda in ("Malaga", "REAL madrid", "olimpic"):
            self.assertGreater(self.cliente.get("/rest/partidos?q="+busqueda).json["total"], 0)
        self.assertEqual(self.cliente.get("/rest/partidos?pagina=0").status_code, 400)

    def test_like_por_sesion(self):
        ruta = "/rest/partidos/1"
        self.assertTrue(self.cliente.post(ruta+"/like", json={}).json["activo"])
        self.assertTrue(self.cliente.get(ruta).json["activo"])
        self.assertFalse(app.test_client().get(ruta).json["activo"])
        self.assertEqual(self.cliente.get("/rest/partidos?favoritos=1").json["total"], 1)
        self.assertEqual(self.cliente.post(ruta+"/like", json={}).json["likes"], 0)

    def test_comentarios(self):
        ruta = "/rest/partidos/1/comentarios"
        self.assertEqual(self.cliente.post(ruta, json={"nombre":"Ana","texto":"  "}).status_code, 400)
        self.cliente.post(ruta, json={"nombre":"Ana","texto":"¡Qué partido!"})
        self.assertEqual(self.cliente.get(ruta).json[0]["texto"], "¡Qué partido!")
        self.assertEqual(self.cliente.get("/rest/partidos/2/comentarios").json, [])

    def test_reservar(self):
        r = self.cliente.post(RUTA, json={**RESERVA, "total":0})
        self.assertEqual(r.json["total"], 70)
        self.assertTrue(r.json["simulacion"])
        self.assertEqual(repo.obtener_reservas(1)[0]["cantidad"], 2)
        with self.assertRaises(ValueError):
            repo.borrar_partido(1)

    def test_errores_de_reserva(self):
        for datos in (dict(cantidad=0), dict(cantidad=11), dict(cantidad=1.5),
                      dict(telefono="------"), dict(email="incorrecto")):
            self.assertEqual(self.cliente.post(RUTA, json={**RESERVA, **datos}).status_code, 400)
        for id in (5, 800):
            r = self.cliente.post(f"/rest/partidos/{id}/reservas", json=RESERVA)
            self.assertEqual(r.status_code, 400)
        self.assertEqual(repo.obtener_reservas(), [])

    def test_admin(self):
        c = self.cliente
        self.assertEqual(c.get("/admin/reservas").status_code, 403)
        self.assertEqual(c.post("/admin/login", data={"password":"contraseña"}).status_code, 403)
        c.get("/admin/login")
        with c.session_transaction() as sesion:
            token = sesion["csrf"]
        c.post("/admin/login", data={"csrf":token,"password":"contraseña"}, follow_redirects=True)
        with c.session_transaction() as sesion:
            token = sesion["csrf"]
        datos = dict(equipo_local="Norte", equipo_visitante="Sur", ciudad="Mirador",
                     pabellon="Municipal", fecha="2099-12-10T18:00", precio_entrada="12.50", csrf=token)
        self.assertEqual(c.post("/admin/partido/nuevo", data=datos).status_code, 302)
        id = repo.listar_partidos("Norte")[0][0]["id"]
        datos.update(estado="Finalizado", puntos_local="78", puntos_visitante="72")
        self.assertEqual(c.post(f"/admin/partido/{id}/editar", data=datos).status_code, 302)
        self.assertEqual(repo.obtener_partido(id)["puntos_local"], 78)
        self.assertEqual(c.post(f"/rest/partidos/{id}/reservas", json=RESERVA).status_code, 400)
        c.post(f"/admin/partido/{id}/borrar", data={"csrf":token})
        self.assertIsNone(repo.obtener_partido(id))

    def test_modo_pruebas_y_gratis(self):
        os.environ["STRIPE_SECRET_KEY"] = "clave_no_admitida"
        self.assertEqual(self.cliente.post(RUTA, json=RESERVA).status_code, 400)
        self.assertEqual(repo.obtener_reservas(), [])
        os.environ["STRIPE_SECRET_KEY"] = "sk_test_local"
        self.assertEqual(self.cliente.post("/rest/partidos/10/reservas", json=RESERVA).json["total"], 0)
        self.assertEqual(repo.obtener_reservas()[0]["estado"], "Confirmada (gratuita)")

    def checkout(self):
        os.environ["STRIPE_SECRET_KEY"] = "sk_test_local"
        with patch.object(stripe.checkout.Session, "create") as crear:
            crear.return_value = SimpleNamespace(id="cs_test_local", url="https://checkout.stripe.com/test")
            self.assertEqual(self.cliente.post(RUTA, json=RESERVA).json["url"], crear.return_value.url)
            linea = crear.call_args.kwargs["line_items"][0]
            self.assertEqual(linea["quantity"], 2)
            self.assertEqual(linea["price_data"]["unit_amount"], 3500)
        self.assertEqual(repo.estado_pago("cs_test_local"), "Pendiente")
        return dict(id="cs_test_local", object="checkout.session", livemode=False, currency="eur",
                    amount_total=7000, mode="payment", payment_status="paid", status="complete")

    def test_retorno_checkout(self):
        pago = self.checkout()
        with patch.object(stripe.checkout.Session, "retrieve", return_value=SimpleNamespace(**pago)):
            r = self.cliente.get("/resultado?sesion=cs_test_local")
            self.assertIn("Reserva confirmada", r.text)
        self.assertEqual(repo.estado_pago("cs_test_local"), "Confirmada (Stripe test)")
        self.assertEqual(self.cliente.get("/resultado?sesion=inexistente").status_code, 404)

    def aviso(self, pago, tipo="checkout.session.completed"):
        mensaje = json.dumps(dict(id="evt_local", object="event", type=tipo, data={"object":pago}))
        instante = str(int(time.time()))
        firma = hmac.new(b"whsec_local", (instante+"."+mensaje).encode(), hashlib.sha256).hexdigest()
        return self.cliente.post("/rest/stripe-webhook", data=mensaje, content_type="application/json",
                                 headers={"Stripe-Signature": f"t={instante},v1={firma}"})

    def test_aviso_firmado(self):
        pago = self.checkout()
        self.assertEqual(self.cliente.post("/rest/stripe-webhook", json={}).status_code, 400)
        for cambio in (dict(amount_total=50), dict(livemode=True), dict(currency="usd")):
            self.aviso({**pago, **cambio})
            self.assertEqual(repo.estado_pago(pago["id"]), "Pendiente")
        for _ in range(2):
            self.assertEqual(self.aviso(pago).status_code, 200)
        self.assertEqual(repo.estado_pago(pago["id"]), "Confirmada (Stripe test)")
        self.assertEqual(len(repo.obtener_reservas()), 1)

    def test_sesion_caducada(self):
        pago = self.checkout()
        pago.update(payment_status="unpaid", status="expired")
        self.aviso(pago, "checkout.session.expired")
        self.assertEqual(repo.estado_pago(pago["id"]), "Caducada")

    def test_fallo_de_stripe(self):
        os.environ["STRIPE_SECRET_KEY"] = "sk_test_local"
        with patch.object(stripe.checkout.Session, "create", side_effect=stripe.StripeError("Fallo")):
            self.assertEqual(self.cliente.post(RUTA, json=RESERVA).status_code, 502)
        self.assertEqual(repo.obtener_reservas()[0]["estado"], "Error de pago")


if __name__ == "__main__":
    unittest.main()

