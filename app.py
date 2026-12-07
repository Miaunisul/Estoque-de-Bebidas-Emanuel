import os
import sqlite3
from datetime import date

from flask import Flask, flash, redirect, render_template, request, url_for

from database import get_db, init_db, listar_bebidas, obter_bebida


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="estoque-local",
        DATABASE=os.path.join(app.instance_path, "estoque.sqlite3"),
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    init_db(app)

    @app.get("/")
    def reposicao():
        bebidas = listar_bebidas()
        for bebida in bebidas:
            bebida.update(
                estoque_seguranca=None,
                ponto_reposicao=None,
                status="Histórico insuficiente",
            )
        return render_template("reposicao.html", bebidas=bebidas)

    @app.get("/movimentacoes")
    def movimentacoes():
        return render_template("pagina.html", titulo="Movimentações")

    @app.get("/bebidas")
    def bebidas():
        return render_template("bebidas.html", bebidas=listar_bebidas())

    @app.post("/bebidas")
    def cadastrar_bebida():
        nome = request.form.get("nome", "").strip()
        saldo_inicial = inteiro_form("saldo_inicial", minimo=0, rotulo="Saldo inicial")
        prazo_dias = inteiro_form("prazo_dias", minimo=1, rotulo="Prazo de entrega")
        if not nome or len(nome) > 100:
            flash("Informe um nome de até 100 caracteres.", "erro")
        elif saldo_inicial is not None and prazo_dias is not None:
            db = get_db()
            try:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "INSERT INTO bebidas (nome, saldo_inicial, prazo_dias, cadastrada_em) VALUES (?, ?, ?, ?)",
                    (nome, saldo_inicial, prazo_dias, date.today().isoformat()),
                )
                db.commit()
                flash("Bebida cadastrada.", "sucesso")
            except sqlite3.IntegrityError as erro:
                db.rollback()
                if "UNIQUE constraint failed" in str(erro):
                    flash("Já existe uma bebida com esse nome.", "erro")
                else:
                    raise
        return redirect(url_for("bebidas"))

    @app.post("/bebidas/<int:bebida_id>/prazo")
    def atualizar_prazo(bebida_id):
        prazo_dias = inteiro_form("prazo_dias", minimo=1, rotulo="Prazo de entrega")
        bebida = obter_bebida(bebida_id)
        if bebida is None:
            flash("Bebida não encontrada.", "erro")
        elif prazo_dias is not None:
            db = get_db()
            db.execute(
                "UPDATE bebidas SET prazo_dias = ? WHERE id = ?", (prazo_dias, bebida_id)
            )
            db.commit()
            flash("Prazo atualizado.", "sucesso")
        return redirect(url_for("bebidas"))

    @app.context_processor
    def utilitarios_template():
        return {"hoje": date.today().isoformat()}

    return app


def inteiro_form(campo, minimo, rotulo):
    valor = request.form.get(campo, "").strip()
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        flash(f"{rotulo}: informe um número inteiro.", "erro")
        return None
    if numero < minimo:
        flash(f"{rotulo}: o valor mínimo é {minimo}.", "erro")
        return None
    return numero


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
