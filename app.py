import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

from calculation import aplicar_reposicao
from database import (
    dia_fechado,
    get_db,
    init_db,
    listar_bebidas,
    listar_movimentacoes,
    obter_bebida,
    saldo_atual,
)


def create_app(test_config=None):
    raiz_recursos = diretorio_recursos()
    app = Flask(
        __name__,
        template_folder=str(raiz_recursos / "templates"),
        static_folder=str(raiz_recursos / "static"),
    )
    app.config.from_mapping(
        SECRET_KEY="estoque-local",
        DATABASE=caminho_banco_padrao(app.instance_path),
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    init_db(app)

    @app.get("/")
    def reposicao():
        bebidas = [aplicar_reposicao(bebida) for bebida in listar_bebidas()]
        return render_template("reposicao.html", bebidas=bebidas)

    @app.get("/movimentacoes")
    def movimentacoes():
        if "data" in request.args:
            data_referencia = data_form(request.args.get("data")) or date.today().isoformat()
        else:
            data_referencia = date.today().isoformat()
        return render_template(
            "movimentacoes.html",
            bebidas=listar_bebidas(),
            movimentacoes=listar_movimentacoes(),
            data_referencia=data_referencia,
            data_fechada=dia_fechado(data_referencia),
        )

    @app.post("/movimentacoes")
    def registrar_movimentacao():
        bebida_id = inteiro_form("bebida_id", minimo=1, rotulo="Bebida")
        tipo = request.form.get("tipo", "").strip()
        data_movimento = data_form(request.form.get("data", ""))
        quantidade = inteiro_form("quantidade", minimo=1, rotulo="Quantidade")
        if tipo not in {"entrada", "retirada"}:
            flash("Selecione entrada ou retirada.", "erro")
        if (
            bebida_id is not None
            and quantidade is not None
            and data_movimento is not None
            and tipo in {"entrada", "retirada"}
        ):
            db = get_db()
            try:
                db.execute("BEGIN IMMEDIATE")
                if db.execute(
                    "SELECT 1 FROM fechamentos WHERE data = ?", (data_movimento,)
                ).fetchone():
                    db.rollback()
                    flash("Reabra o dia antes de corrigir seus lançamentos.", "erro")
                elif obter_bebida(bebida_id) is None:
                    db.rollback()
                    flash("Bebida não encontrada.", "erro")
                elif tipo == "retirada" and saldo_atual(bebida_id) < quantidade:
                    db.rollback()
                    flash("A retirada deixaria o saldo negativo.", "erro")
                else:
                    db.execute(
                        "INSERT INTO movimentacoes (bebida_id, tipo, data, quantidade) VALUES (?, ?, ?, ?)",
                        (bebida_id, tipo, data_movimento, quantidade),
                    )
                    db.commit()
                    flash("Movimentação registrada.", "sucesso")
            except sqlite3.Error:
                db.rollback()
                raise
        return redirect(url_for("movimentacoes", data=data_movimento or date.today().isoformat()))

    @app.post("/dias/fechar")
    def fechar_dia():
        data_fechamento = data_form(request.form.get("data", ""))
        if data_fechamento is None:
            return redirect(url_for("movimentacoes", data=date.today().isoformat()))
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR IGNORE INTO fechamentos (data) VALUES (?)", (data_fechamento,))
        db.commit()
        flash("Dia fechado.", "sucesso")
        return redirect(url_for("movimentacoes", data=data_fechamento))

    @app.post("/dias/reabrir")
    def reabrir_dia():
        data_fechamento = data_form(request.form.get("data", ""))
        if data_fechamento is None:
            return redirect(url_for("movimentacoes", data=date.today().isoformat()))
        db = get_db()
        db.execute("BEGIN IMMEDIATE")
        removido = db.execute(
            "DELETE FROM fechamentos WHERE data = ?", (data_fechamento,)
        ).rowcount
        db.commit()
        flash("Dia reaberto." if removido else "Esse dia já estava aberto.", "sucesso")
        return redirect(url_for("movimentacoes", data=data_fechamento))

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


def caminho_banco_padrao(instance_path, executavel=None, local_app_data=None):
    if executavel is None:
        executavel = getattr(sys, "frozen", False)
    if executavel:
        if local_app_data is None:
            local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            raise RuntimeError("A variável LOCALAPPDATA não está definida.")
        return str(Path(local_app_data) / "EstoqueDeBebidas" / "estoque.sqlite3")
    return str(Path(instance_path) / "estoque.sqlite3")


def diretorio_recursos(executavel=None, diretorio_empacotado=None):
    if executavel is None:
        executavel = getattr(sys, "frozen", False)
    if executavel:
        if diretorio_empacotado is None:
            diretorio_empacotado = getattr(sys, "_MEIPASS", None)
        if diretorio_empacotado is None:
            raise RuntimeError("A pasta de arquivos do aplicativo não foi encontrada.")
        return Path(diretorio_empacotado)
    return Path(__file__).resolve().parent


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


def data_form(valor):
    try:
        data = date.fromisoformat(valor)
        if data.isoformat() != valor:
            raise ValueError
        return data.isoformat()
    except (TypeError, ValueError):
        flash("Informe uma data válida.", "erro")
        return None


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
