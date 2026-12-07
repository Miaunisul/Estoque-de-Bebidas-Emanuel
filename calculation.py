import math
import statistics
from datetime import date, timedelta

from database import get_db


def calcular_reposicao(saidas_diarias, prazo_dias):
    """Retorna (estoque de segurança, ponto de reposição), ou (None, None)."""
    if len(saidas_diarias) < 2:
        return None, None

    media = statistics.mean(saidas_diarias)
    desvio = statistics.stdev(saidas_diarias)
    estoque_seguranca = math.ceil(1.65 * desvio * math.sqrt(prazo_dias))
    ponto_reposicao = math.ceil(media * prazo_dias + estoque_seguranca)
    return estoque_seguranca, ponto_reposicao


def status_reposicao(saldo, ponto_reposicao):
    if ponto_reposicao is None:
        return "Histórico insuficiente"
    return "COMPRAR" if saldo <= ponto_reposicao else "OK"


def serie_saidas_fechadas(bebida_id, cadastrada_em, hoje=None):
    """Soma retiradas nos dias fechados da janela móvel de 90 dias."""
    hoje = hoje or date.today()
    inicio_janela = hoje - timedelta(days=89)
    inicio = max(inicio_janela, date.fromisoformat(cadastrada_em))
    if inicio > hoje:
        return []

    db = get_db()
    dias = db.execute(
        "SELECT data FROM fechamentos WHERE data BETWEEN ? AND ? ORDER BY data",
        (inicio.isoformat(), hoje.isoformat()),
    ).fetchall()
    totais = {
        row["data"]: row["total"]
        for row in db.execute(
            """
            SELECT data, SUM(quantidade) AS total
            FROM movimentacoes
            WHERE bebida_id = ? AND tipo = 'retirada' AND data BETWEEN ? AND ?
            GROUP BY data
            """,
            (bebida_id, inicio.isoformat(), hoje.isoformat()),
        ).fetchall()
    }
    return [totais.get(dia["data"], 0) for dia in dias]


def aplicar_reposicao(bebida, hoje=None):
    saidas = serie_saidas_fechadas(bebida["id"], bebida["cadastrada_em"], hoje)
    seguranca, ponto = calcular_reposicao(saidas, bebida["prazo_dias"])
    bebida.update(
        estoque_seguranca=seguranca,
        ponto_reposicao=ponto,
        status=status_reposicao(bebida["saldo"], ponto),
    )
    return bebida
