import hmac
import io
import uuid
import os
import re
import secrets
from datetime import datetime
from pathlib import Path
from flask import Flask, abort, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from model import repositorio_partidos as repo
import stripe
from PIL import Image, UnidentifiedImageError

BASE = Path(__file__).resolve().parent
CLIENTE = BASE.parent / "python_cliente" / "dist" / "python_cliente" / "browser"
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=5 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1")
MEDIA = BASE / "static" / "imagenes"
ESTADOS = {"Programado", "Agotado", "En juego", "Finalizado", "Cancelado"}


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


app.jinja_env.globals["csrf"] = csrf


def comprobar_csrf():
    if not session.get("csrf") or not hmac.compare_digest(session["csrf"].encode(), request.form.get("csrf", "").encode()):
        abort(403)


def admin():
    if not session.get("admin"):
        abort(403)


@app.before_request
def origen_api():
    if request.path.startswith("/rest/") and request.method == "POST":
        origen = request.headers.get("Origin")
        if origen and origen.rstrip("/") != request.host_url.rstrip("/"):
            abort(403)
        if not request.is_json and request.path != "/rest/stripe-webhook":
            abort(415)


def texto(valor, nombre, minimo=2, maximo=50):
    if not isinstance(valor, str):
        raise ValueError(nombre + " no es válido.")
    valor = valor.strip()
    if not minimo <= len(valor) <= maximo:
        raise ValueError(f"{nombre} debe tener entre {minimo} y {maximo} caracteres.")
    return valor


def validar_partido(form):
    d = {c: texto(form.get(c, ""), c, 2, 100) for c in
         ("equipo_local", "equipo_visitante", "pabellon", "ciudad")}
    if d["equipo_local"].casefold() == d["equipo_visitante"].casefold():
        raise ValueError("Los equipos deben ser distintos.")
    try:
        d["fecha"] = datetime.strptime(form.get("fecha", ""), "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M")
        d["precio_entrada"] = float(form.get("precio_entrada", ""))
        if not 0 <= d["precio_entrada"] <= 99999 or round(d["precio_entrada"], 2) != d["precio_entrada"]:
            raise ValueError()
        for c in ("puntos_local", "puntos_visitante"):
            v = form.get(c, "").strip()
            d[c] = int(v) if v else None
            if d[c] is not None and not 0 <= d[c] <= 999:
                raise ValueError()
    except (ValueError, TypeError):
        raise ValueError("Revisa la fecha, el precio y los puntos.")
    if (d["puntos_local"] is None) != (d["puntos_visitante"] is None):
        raise ValueError("Introduce los dos marcadores o deja ambos vacíos.")
    d["estado"] = form.get("estado", "Programado")
    if d["estado"] not in ESTADOS:
        raise ValueError("Estado incorrecto.")
    d["notas"] = texto(form.get("notas", ""), "Notas", 0, 500)
    d["imagen"] = ""
    return d


@app.errorhandler(ValueError)
def error_valor(error):
    return jsonify(error=str(error)), 400


@app.get("/rest/partidos")
def partidos():
    try:
        pagina = int(request.args.get("pagina", 1))
        if pagina < 1 or pagina > 100000:
            raise ValueError()
    except ValueError:
        raise ValueError("Página incorrecta.")
    if "visitante" not in session:
        session["visitante"] = secrets.token_urlsafe(24)
    filas, total = repo.listar_partidos(request.args.get("q", "")[:100], pagina, session["visitante"],
                                        favoritos=request.args.get("favoritos") == "1")
    return jsonify(items=filas, total=total, siguiente=pagina+1 if pagina*repo.POR_PAGINA < total else None)


@app.get("/rest/partidos/<int:id>")
def detalle(id):
    p = repo.obtener_partido(id, session.get("visitante", ""))
    if not p:
        abort(404)
    p["stripe"] = bool(os.environ.get("STRIPE_SECRET_KEY"))
    return jsonify(p)


@app.post("/rest/partidos/<int:id>/like")
def like(id):
    if not repo.obtener_partido(id):
        abort(404)
    if "visitante" not in session:
        session["visitante"] = secrets.token_urlsafe(24)
    return jsonify(repo.cambiar_like(id, session["visitante"]))


@app.route("/rest/partidos/<int:id>/comentarios", methods=["GET", "POST"])
def comentarios(id):
    if not repo.obtener_partido(id):
        abort(404)
    if request.method == "POST":
        d = request.get_json()
        if not isinstance(d, dict):
            raise ValueError("Datos incorrectos.")
        repo.comentar(id, texto(d.get("nombre"), "Nombre", 2, 50),
                      texto(d.get("texto"), "Comentario", 2, 500))
    return jsonify(repo.comentarios(id))


@app.post("/rest/partidos/<int:id>/reservas")
def reservar(id):
    d = request.get_json()
    if not isinstance(d, dict):
        raise ValueError("Datos incorrectos.")
    datos = {c: texto(d.get(c), c, 2, 80) for c in ("nombre", "apellidos", "email", "telefono")}
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", datos["email"]):
        raise ValueError("Email incorrecto.")
    if not re.fullmatch(r"[+]?[0-9 ()-]{6,25}", datos["telefono"]) or not 6 <= sum(
            c.isdigit() for c in datos["telefono"]) <= 15:
        raise ValueError("Teléfono incorrecto.")
    cantidad = d.get("cantidad", 1)
    if type(cantidad) is not int or not 1 <= cantidad <= 10:
        raise ValueError("La cantidad debe estar entre 1 y 10.")
    clave = os.environ.get("STRIPE_SECRET_KEY", "")
    if clave and not clave.startswith("sk_test_"):
        raise ValueError("Solo se admite Stripe en modo de prueba.")
    rid, total, centimos, partido = repo.crear_reserva(id, datos, cantidad, bool(clave))
    if not clave or total == 0:
        return jsonify(id=rid, total=total, simulacion=total > 0)

    # Stripe Checkout se abre en una página alojada por Stripe. La clave solo está en Flask.
    try:
        checkout = stripe.checkout.Session.create(
            api_key=clave, mode="payment", payment_method_types=["card"],
            customer_email=datos["email"], locale="es",
            line_items=[{
                "price_data": {"currency": "eur", "unit_amount": centimos,
                               "product_data": {"name": partido}},
                "quantity": cantidad
            }],
            success_url=url_for("resultado", _external=True) + "?sesion={CHECKOUT_SESSION_ID}",
            cancel_url=url_for("resultado", _external=True, cancelado=id),
            metadata={"reserva": str(rid)})
    except stripe.StripeError:
        repo.fallo_pago(rid)
        return jsonify(error="No se pudo iniciar Stripe. Revisa la clave de pruebas."), 502
    repo.vincular_pago(rid, checkout.id)
    return jsonify(url=checkout.url)


def procesar_pago(pago):
    # Se aplica tanto al regreso desde Checkout como al aviso firmado de Stripe.
    if pago.livemode or pago.currency != "eur" or pago.mode != "payment":
        return
    if pago.payment_status == "paid":
        repo.actualizar_pago(pago.id, pago.amount_total, "Confirmada (Stripe test)")
    elif pago.status == "expired":
        repo.actualizar_pago(pago.id, pago.amount_total, "Caducada")


@app.post("/rest/stripe-webhook")
def webhook():
    secreto = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not secreto:
        abort(503)
    try:
        evento = stripe.Webhook.construct_event(
            request.get_data(), request.headers.get("Stripe-Signature", ""), secreto)
    except (ValueError, stripe.SignatureVerificationError):
        abort(400)
    if evento.type in ("checkout.session.completed", "checkout.session.expired"):
        procesar_pago(evento.data.object)
    return jsonify(ok=True)


@app.get("/resultado")
def resultado():
    cancelado = request.args.get("cancelado", type=int)
    if cancelado:
        return render_template("resultado.html", cancelado=cancelado)
    sesion = request.args.get("sesion", "")
    estado = repo.estado_pago(sesion)
    if not estado:
        abort(404)
    clave = os.environ.get("STRIPE_SECRET_KEY", "")
    if estado == "Pendiente" and clave.startswith("sk_test_"):
        try:
            pago = stripe.checkout.Session.retrieve(sesion, api_key=clave)
            procesar_pago(pago)
            estado = repo.estado_pago(sesion)
        except stripe.StripeError:
            pass  # El aviso firmado todavía puede confirmar el pago.
    return render_template("resultado.html", estado=estado)


@app.get("/media/<path:nombre>")
def media(nombre):
    return send_from_directory(MEDIA, nombre)


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        comprobar_csrf()
        clave = os.environ.get("ADMIN_PASSWORD", "")
        if clave and hmac.compare_digest(clave.encode(), request.form.get("password", "").encode()):
            session.pop("csrf", None)
            session["admin"] = True
            return redirect(url_for("admin_partidos"))
        error = "Contraseña incorrecta o administración sin configurar."
    return render_template("login.html", error=error)


@app.post("/admin/salir")
def salir():
    comprobar_csrf()
    session.pop("admin", None)
    session.pop("csrf", None)
    return redirect(url_for("login"))


@app.get("/admin")
def admin_partidos():
    if not session.get("admin"):
        return redirect(url_for("login"))
    filas, total = repo.listar_partidos(limite=100000)
    return render_template("partidos.html", partidos=filas)


@app.route("/admin/partido/nuevo", methods=["GET", "POST"])
@app.route("/admin/partido/<int:id>/editar", methods=["GET", "POST"])
def editar(id=None):
    admin()
    p = repo.obtener_partido(id, para_editar=True) if id else {}
    if id and not p:
        abort(404)
    error = None
    if request.method == "POST":
        comprobar_csrf()
        p = request.form.to_dict()
        try:
            datos = validar_partido(request.form)
            datos["imagen"] = (repo.obtener_partido(id) or {}).get("imagen", "") if id else ""
            archivo = request.files.get("portada")
            if archivo and archivo.filename:
                try:
                    imagen = Image.open(io.BytesIO(archivo.read()))
                    if imagen.format not in ("JPEG", "PNG", "WEBP"):
                        raise ValueError("Formato de imagen incorrecto.")
                    imagen.thumbnail((1600, 1000))
                    MEDIA.mkdir(parents=True, exist_ok=True)
                    nombre = uuid.uuid4().hex + ".jpg"
                    imagen.convert("RGB").save(MEDIA / nombre, "JPEG", quality=85)
                    datos["imagen"] = nombre
                except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
                    raise ValueError("No se pudo leer la imagen.")
            repo.guardar_partido(datos, id)
            return redirect(url_for("admin_partidos"))
        except ValueError as exc:
            error = str(exc)
    return render_template("nuevo-partido.html", p=p, error=error, estados=sorted(ESTADOS))


@app.post("/admin/partido/<int:id>/borrar")
def borrar(id):
    admin()
    comprobar_csrf()
    try:
        repo.borrar_partido(id)
    except ValueError as exc:
        return render_template("mensaje.html", mensaje=str(exc)), 409
    return redirect(url_for("admin_partidos"))


@app.get("/admin/reservas")
@app.get("/admin/partido/<int:id>/reservas")
def reservas(id=None):
    admin()
    return render_template("reservas.html", reservas=repo.obtener_reservas(id))


@app.get("/", defaults={"ruta": ""})
@app.get("/<path:ruta>")
def cliente(ruta):
    if ruta.startswith(("rest/", "admin/")):
        abort(404)
    archivo = CLIENTE / ruta
    if ruta and archivo.is_file() and CLIENTE.resolve() in archivo.resolve().parents:
        return send_from_directory(CLIENTE, ruta)
    if not (CLIENTE / "index.html").exists():
        return "Compila el cliente con npm run build antes de iniciar Flask.", 503
    return send_from_directory(CLIENTE, "index.html")


if __name__ == "__main__":
    if not os.environ.get("ADMIN_PASSWORD"):
        os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(9)
        print("Clave temporal para /admin:", os.environ["ADMIN_PASSWORD"], flush=True)
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
