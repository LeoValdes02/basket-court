from contextlib import closing
from datetime import datetime
from .conexion import conectar, normalizar

POR_PAGINA = 6

# Las dos consultas públicas incluyen el contador y el like de esta sesión.
CONSULTA = """
    SELECT p.*,
        (SELECT COUNT(*) FROM likes WHERE id_partido=p.id) AS likes,
        EXISTS(SELECT 1 FROM likes WHERE id_partido=p.id AND visitante=?) AS activo
    FROM partidos p
"""


def preparar(fila):
    partido = dict(fila)
    partido["activo"] = bool(partido.get("activo"))
    if partido["estado"] == "Programado" and partido["fecha"] <= datetime.now().strftime("%Y-%m-%d %H:%M"):
        partido["estado"] = "Reservas cerradas"
    return partido


def listar_partidos(busqueda="", pagina=1, visitante="", limite=POR_PAGINA, favoritos=False):
    with closing(conectar()) as con:
        filtro = """ WHERE (instr(normalizar(equipo_local), ?) OR instr(normalizar(equipo_visitante), ?)
                     OR instr(normalizar(ciudad), ?) OR instr(normalizar(pabellon), ?))"""
        params = (normalizar(busqueda.strip()),) * 4
        if favoritos:
            filtro += " AND p.id IN (SELECT id_partido FROM likes WHERE visitante=?)"
            params += (visitante,)
        total = con.execute("SELECT COUNT(*) FROM partidos p " + filtro, params).fetchone()[0]
        sql = CONSULTA + filtro + " ORDER BY fecha, id LIMIT ? OFFSET ?"
        filas = con.execute(sql, (visitante, *params, limite, (pagina-1)*limite))
        return [preparar(fila) for fila in filas], total


def obtener_partido(id, visitante="", para_editar=False):
    with closing(conectar()) as con:
        fila = con.execute(CONSULTA + " WHERE p.id=?", (visitante, id)).fetchone()
        if not fila:
            return None
        return dict(fila) if para_editar else preparar(fila)


def guardar_partido(datos, id=None):
    with closing(conectar()) as con, con:
        if id is None:
            sql = """INSERT INTO partidos (equipo_local, equipo_visitante, pabellon, ciudad, fecha,
                precio_entrada, puntos_local, puntos_visitante, estado, notas, imagen)
                VALUES (:equipo_local, :equipo_visitante, :pabellon, :ciudad, :fecha,
                :precio_entrada, :puntos_local, :puntos_visitante, :estado, :notas, :imagen)"""
            return con.execute(sql, datos).lastrowid
        sql = """UPDATE partidos SET equipo_local=:equipo_local, equipo_visitante=:equipo_visitante,
            pabellon=:pabellon, ciudad=:ciudad, fecha=:fecha, precio_entrada=:precio_entrada,
            puntos_local=:puntos_local, puntos_visitante=:puntos_visitante, estado=:estado,
            notas=:notas, imagen=:imagen WHERE id=:id"""
        con.execute(sql, {**datos, "id": id})
        return id


def borrar_partido(id):
    with closing(conectar()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        if con.execute("SELECT 1 FROM reservas WHERE id_partido=?", (id,)).fetchone():
            raise ValueError("El partido tiene reservas y no se puede borrar.")
        con.execute("DELETE FROM partidos WHERE id=?", (id,))


def crear_reserva(id, datos, cantidad, usar_stripe):
    with closing(conectar()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        partido = con.execute("SELECT * FROM partidos WHERE id=?", (id,)).fetchone()
        if not partido or preparar(partido)["estado"] != "Programado":
            raise ValueError("El partido no admite reservas.")
        # El precio procede de SQLite, nunca del formulario.
        centimos = round(partido["precio_entrada"] * 100)
        total = centimos * cantidad / 100
        estado = "Confirmada (simulación)"
        if total == 0:
            estado = "Confirmada (gratuita)"
        elif usar_stripe:
            estado = "Pendiente"
        cur = con.execute("""INSERT INTO reservas
            (id_partido,nombre,apellidos,email,telefono,cantidad,total,estado)
            VALUES (?,?,?,?,?,?,?,?)""",
            (id, datos["nombre"], datos["apellidos"], datos["email"], datos["telefono"], cantidad, total, estado))
        return cur.lastrowid, total, centimos, partido["equipo_local"] + " vs " + partido["equipo_visitante"]


def vincular_pago(id, session_id):
    with closing(conectar()) as con, con:
        con.execute("UPDATE reservas SET stripe_session=? WHERE id=?", (session_id, id))


def fallo_pago(id):
    with closing(conectar()) as con, con:
        con.execute("UPDATE reservas SET estado='Error de pago' WHERE id=? AND estado='Pendiente'", (id,))


def actualizar_pago(session_id, importe, estado):
    # Un segundo aviso del mismo pago no vuelve a confirmar la reserva.
    with closing(conectar()) as con, con:
        con.execute("""UPDATE reservas SET estado=? WHERE stripe_session=?
            AND estado='Pendiente' AND ROUND(total*100)=?""", (estado, session_id, importe))


def estado_pago(session_id):
    with closing(conectar()) as con:
        fila = con.execute("SELECT estado FROM reservas WHERE stripe_session=?", (session_id,)).fetchone()
        return fila["estado"] if fila else None


def obtener_reservas(id=None):
    with closing(conectar()) as con:
        sql = """SELECT r.*, p.equipo_local, p.equipo_visitante, p.fecha
                 FROM reservas r JOIN partidos p ON p.id=r.id_partido"""
        params = ()
        if id is not None:
            sql += " WHERE p.id=?"
            params = (id,)
        return [dict(f) for f in con.execute(sql+" ORDER BY r.id DESC", params)]


def cambiar_like(id, visitante):
    with closing(conectar()) as con, con:
        borrados = con.execute("DELETE FROM likes WHERE id_partido=? AND visitante=?", (id, visitante))
        activo = borrados.rowcount == 0
        if activo:
            con.execute("INSERT INTO likes VALUES (?,?)", (id, visitante))
        cantidad = con.execute("SELECT COUNT(*) FROM likes WHERE id_partido=?", (id,)).fetchone()[0]
        return {"activo": activo, "likes": cantidad}


def comentarios(id):
    with closing(conectar()) as con:
        return [dict(f) for f in con.execute(
            "SELECT id,nombre,texto,creado FROM comentarios WHERE id_partido=? ORDER BY id DESC", (id,))]


def comentar(id, nombre, texto):
    with closing(conectar()) as con, con:
        con.execute("INSERT INTO comentarios (id_partido,nombre,texto) VALUES (?,?,?)", (id,nombre,texto))
