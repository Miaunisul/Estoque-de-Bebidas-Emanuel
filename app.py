from flask import Flask, render_template


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="estoque-local",
        DATABASE="instance/estoque.sqlite3",
    )
    if test_config:
        app.config.update(test_config)

    @app.get("/")
    def reposicao():
        return render_template("reposicao.html", bebidas=[])

    @app.get("/movimentacoes")
    def movimentacoes():
        return render_template("pagina.html", titulo="Movimentações")

    @app.get("/bebidas")
    def bebidas():
        return render_template("pagina.html", titulo="Bebidas")

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
