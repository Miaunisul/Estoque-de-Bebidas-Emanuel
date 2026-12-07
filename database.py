import sqlite3

from flask import current_app, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS bebidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL COLLATE NOCASE UNIQUE,
    saldo_inicial INTEGER NOT NULL CHECK (saldo_inicial >= 0),
    prazo_dias INTEGER NOT NULL CHECK (prazo_dias > 0),
    cadastrada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS movimentacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bebida_id INTEGER NOT NULL REFERENCES bebidas(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'retirada')),
    data TEXT NOT NULL,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    criada_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_movimentacoes_data_bebida
    ON movimentacoes(data, bebida_id, tipo);

CREATE TABLE IF NOT EXISTS fechamentos (
    data TEXT PRIMARY KEY,
    fechado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 10000")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)


def listar_bebidas():
    rows = get_db().execute(
        """
        SELECT b.id, b.nome, b.saldo_inicial, b.prazo_dias, b.cadastrada_em,
               b.saldo_inicial + COALESCE(SUM(
                   CASE WHEN m.tipo = 'entrada' THEN m.quantidade
                        ELSE -m.quantidade END
               ), 0) AS saldo
        FROM bebidas AS b
        LEFT JOIN movimentacoes AS m ON m.bebida_id = b.id
        GROUP BY b.id
        ORDER BY b.nome COLLATE NOCASE
        """
    ).fetchall()
    return [dict(row) for row in rows]


def obter_bebida(bebida_id):
    return get_db().execute(
        "SELECT id, nome, saldo_inicial, prazo_dias, cadastrada_em FROM bebidas WHERE id = ?",
        (bebida_id,),
    ).fetchone()


def saldo_atual(bebida_id):
    row = get_db().execute(
        """
        SELECT b.saldo_inicial + COALESCE(SUM(
            CASE WHEN m.tipo = 'entrada' THEN m.quantidade ELSE -m.quantidade END
        ), 0) AS saldo
        FROM bebidas AS b
        LEFT JOIN movimentacoes AS m ON m.bebida_id = b.id
        WHERE b.id = ?
        GROUP BY b.id
        """,
        (bebida_id,),
    ).fetchone()
    return None if row is None else row["saldo"]


def listar_movimentacoes():
    rows = get_db().execute(
        """
        SELECT m.id, m.bebida_id, b.nome AS bebida, m.tipo, m.data,
               m.quantidade, m.criada_em
        FROM movimentacoes AS m
        JOIN bebidas AS b ON b.id = m.bebida_id
        ORDER BY m.data DESC, m.id DESC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def dia_fechado(data):
    return get_db().execute(
        "SELECT 1 FROM fechamentos WHERE data = ?", (data,)
    ).fetchone() is not None
