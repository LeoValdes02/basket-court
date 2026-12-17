import os
import sqlite3
import unicodedata
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(os.environ.get("DATABASE_PATH", Path(__file__).parent / "partidos.db"))


def normalizar(texto):
    # Para que "malaga" también encuentre "Málaga".
    return "".join(letra for letra in unicodedata.normalize("NFD", texto.casefold())
                   if not unicodedata.combining(letra))


def conectar():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.create_function("normalizar", 1, normalizar)
    if con.execute("PRAGMA user_version").fetchone()[0] == 0:
        iniciar_bd(con)
    return con


def iniciar_bd(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS partidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipo_local TEXT NOT NULL, equipo_visitante TEXT NOT NULL,
            pabellon TEXT NOT NULL, ciudad TEXT NOT NULL, fecha TEXT NOT NULL,
            precio_entrada REAL NOT NULL DEFAULT 0 CHECK(precio_entrada >= 0),
            puntos_local INTEGER, puntos_visitante INTEGER,
            estado TEXT NOT NULL DEFAULT 'Programado', notas TEXT NOT NULL DEFAULT '',
            imagen TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL, apellidos TEXT NOT NULL,
            telefono TEXT NOT NULL, email TEXT NOT NULL,
            id_partido INTEGER NOT NULL REFERENCES partidos(id),
            cantidad INTEGER NOT NULL CHECK(cantidad BETWEEN 1 AND 10),
            total REAL NOT NULL, estado TEXT NOT NULL,
            stripe_session TEXT UNIQUE, creado TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS likes (
            id_partido INTEGER NOT NULL REFERENCES partidos(id) ON DELETE CASCADE,
            visitante TEXT NOT NULL, PRIMARY KEY(id_partido, visitante)
        );
        CREATE TABLE IF NOT EXISTS comentarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_partido INTEGER NOT NULL REFERENCES partidos(id) ON DELETE CASCADE,
            nombre TEXT NOT NULL, texto TEXT NOT NULL,
            creado TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    # Se marca la base como inicializada para no reinsertar ejemplos al borrarlos.
    con.execute("BEGIN IMMEDIATE")
    if con.execute("PRAGMA user_version").fetchone()[0] == 0:
        if os.environ.get("SEED_DEMO", "1") == "1" and not con.execute("SELECT id FROM partidos LIMIT 1").fetchone():
            insertar_ejemplos(con)
        con.execute("PRAGMA user_version = 1")
    con.commit()


def insertar_ejemplos(con):
    # Calendario ficticio a partir del primer arranque.
    ejemplos = [
        ("Real Madrid", "FC Barcelona", "Movistar Arena", "Madrid", "20:30", 35),
        ("Valencia Basket", "Baskonia", "Roig Arena", "Valencia", "18:00", 25),
        ("Joventut", "Unicaja", "Palau Olímpic", "Badalona", "19:15", 22),
        ("Unicaja", "Bàsquet Girona", "Martín Carpena", "Málaga", "20:45", 18.5),
        ("Bilbao Basket", "Gran Canaria", "Bilbao Arena", "Bilbao", "17:00", 15),
        ("UCAM Murcia", "Zaragoza", "Palacio de Deportes", "Murcia", "18:30", 12),
        ("Baskonia", "Real Madrid", "Buesa Arena", "Vitoria", "21:00", 29),
        ("FC Barcelona", "Joventut", "Palau Blaugrana", "Barcelona", "18:00", 27),
        ("Gran Canaria", "Tenerife", "Gran Canaria Arena", "Las Palmas", "19:00", 24),
        ("Bàsquet Girona", "Valencia Basket", "Fontajau", "Girona", "18:30", 0),
        ("Zaragoza", "Bilbao Basket", "Príncipe Felipe", "Zaragoza", "20:00", 16),
        ("Tenerife", "UCAM Murcia", "Santiago Martín", "La Laguna", "17:30", 19),
        ("Real Madrid", "Unicaja", "Movistar Arena", "Madrid", "19:15", 30),
        ("Baskonia", "Bilbao Basket", "Buesa Arena", "Vitoria", "20:30", 26),
        ("Valencia Basket", "Joventut", "Roig Arena", "Valencia", "12:30", 18),
        ("FC Barcelona", "Zaragoza", "Palau Blaugrana", "Barcelona", "18:00", 23),
        ("UCAM Murcia", "Gran Canaria", "Palacio de Deportes", "Murcia", "19:00", 15),
        ("Tenerife", "Bàsquet Girona", "Santiago Martín", "La Laguna", "18:30", 20),
    ]
    for i, (local, visitante, pabellon, ciudad, hora, precio) in enumerate(ejemplos):
        dia = date.today() + timedelta(days=2+i*2)
        estado = "Agotado" if i in (4, 14) else "Programado"
        con.execute("""INSERT INTO partidos
            (equipo_local,equipo_visitante,pabellon,ciudad,fecha,precio_entrada,estado,notas)
            VALUES (?,?,?,?,?,?,?,?)""",
            (local, visitante, pabellon, ciudad, f"{dia} {hora}", precio, estado,
             "Entrada general en grada. Las puertas se abren 45 minutos antes del partido."))
