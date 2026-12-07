import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app
from calculation import calcular_reposicao, serie_saidas_fechadas, status_reposicao
from database import get_db


class CalculoReposicaoTests(unittest.TestCase):
    def test_exemplo_de_reserva_e_ponto(self):
        seguranca, ponto = calcular_reposicao([7, 7, 10, 13, 13], 4)
        self.assertEqual(seguranca, 10)
        self.assertEqual(ponto, 50)
        self.assertEqual(status_reposicao(50, ponto), "COMPRAR")
        self.assertEqual(status_reposicao(51, ponto), "OK")

    def test_menos_de_dois_dias_fechados_nao_calcula(self):
        self.assertEqual(calcular_reposicao([4], 3), (None, None))

    def test_zero_fechado_entra_e_dia_aberto_fica_fora(self):
        with tempfile.TemporaryDirectory() as pasta:
            app = create_app(
                {"TESTING": True, "DATABASE": str(Path(pasta) / "teste.sqlite3")}
            )
            client = app.test_client()
            client.post(
                "/bebidas",
                data={"nome": "Água", "saldo_inicial": "20", "prazo_dias": "1"},
            )
            hoje = date.today()
            data_cadastro = (hoje - timedelta(days=4)).isoformat()
            with app.app_context():
                db = get_db()
                bebida_id = db.execute("SELECT id FROM bebidas").fetchone()["id"]
                db.execute(
                    "UPDATE bebidas SET cadastrada_em = ? WHERE id = ?",
                    (data_cadastro, bebida_id),
                )
                db.commit()

            dia_com_saida = (hoje - timedelta(days=2)).isoformat()
            dia_zero = (hoje - timedelta(days=1)).isoformat()
            dia_aberto = hoje.isoformat()
            client.post(
                "/movimentacoes",
                data={
                    "bebida_id": str(bebida_id),
                    "tipo": "retirada",
                    "data": dia_com_saida,
                    "quantidade": "7",
                },
            )
            client.post(
                "/movimentacoes",
                data={
                    "bebida_id": str(bebida_id),
                    "tipo": "retirada",
                    "data": dia_aberto,
                    "quantidade": "99",
                },
            )
            for data in (dia_com_saida, dia_zero):
                client.post("/dias/fechar", data={"data": data})

            with app.app_context():
                self.assertEqual(
                    serie_saidas_fechadas(bebida_id, data_cadastro, hoje),
                    [7, 0],
                )


class FluxoEstoqueTests(unittest.TestCase):
    def test_fluxo_completo_e_persistencia_apos_reiniciar_app(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho_banco = str(Path(pasta) / "estoque.sqlite3")
            config = {"TESTING": True, "DATABASE": caminho_banco}
            app = create_app(config)
            client = app.test_client()

            client.post(
                "/bebidas",
                data={"nome": "Refrigerante cola", "saldo_inicial": "0", "prazo_dias": "4"},
            )
            with app.app_context():
                db = get_db()
                bebida_id = db.execute("SELECT id FROM bebidas").fetchone()["id"]

            ontem = (date.today() - timedelta(days=1)).isoformat()
            hoje = date.today().isoformat()
            with app.app_context():
                db = get_db()
                db.execute(
                    "UPDATE bebidas SET cadastrada_em = ? WHERE id = ?", (ontem, bebida_id)
                )
                db.commit()
            comum = {"bebida_id": str(bebida_id), "data": ontem}
            client.post("/movimentacoes", data={**comum, "tipo": "entrada", "quantidade": "60"})
            client.post("/movimentacoes", data={**comum, "tipo": "retirada", "quantidade": "7"})
            saldo_negativo = client.post(
                "/movimentacoes",
                data={**comum, "tipo": "retirada", "quantidade": "54"},
                follow_redirects=True,
            )
            self.assertIn("deixaria o saldo negativo", saldo_negativo.get_data(as_text=True))
            client.post("/dias/fechar", data={"data": ontem})
            client.post("/dias/fechar", data={"data": ontem})
            client.post("/dias/fechar", data={"data": hoje})

            bloqueada = client.post(
                "/movimentacoes",
                data={"bebida_id": str(bebida_id), "tipo": "retirada", "data": hoje, "quantidade": "1"},
                follow_redirects=True,
            )
            self.assertIn("Reabra o dia", bloqueada.get_data(as_text=True))
            client.post("/dias/reabrir", data={"data": hoje})
            client.post(
                "/movimentacoes",
                data={"bebida_id": str(bebida_id), "tipo": "entrada", "data": hoje, "quantidade": "1"},
            )
            client.post("/dias/fechar", data={"data": hoje})

            tela = client.get("/")
            html = tela.get_data(as_text=True)
            self.assertIn("54", html)
            self.assertIn("17", html)
            self.assertIn("31", html)
            self.assertIn("OK", html)

            app_reiniciado = create_app(config)
            tela_apos_reiniciar = app_reiniciado.test_client().get("/").get_data(as_text=True)
            self.assertIn("Refrigerante cola", tela_apos_reiniciar)
            self.assertIn("54", tela_apos_reiniciar)
            self.assertIn("31", tela_apos_reiniciar)


if __name__ == "__main__":
    unittest.main()
