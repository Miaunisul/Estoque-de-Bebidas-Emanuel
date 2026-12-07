# Estoque de Bebidas

Mini sistema em Python para controlar as bebidas do almoxarifado e indicar quando pedir reposição. O cálculo usa o histórico de retiradas para a lanchonete, então funciona sem acesso aos dados de vendas.

## Funcionalidades previstas

- Cadastrar bebidas com saldo inicial e prazo de entrega do fornecedor.
- Registrar entradas e retiradas para atualizar o saldo.
- Fechar o dia para confirmar os registros. Dias conferidos sem retiradas entram como zero. Dias ainda sem conferência ficam fora do cálculo.
- Acompanhar pedidos pendentes da lanchonete. O saldo só diminui quando a retirada acontece.
- Exibir o estoque de segurança, o ponto de reposição e o status de cada bebida.

## Como funciona o cálculo

O sistema usa as saídas diárias dos últimos 90 dias e precisa de pelo menos dois dias conferidos por bebida para calcular:

- **Estoque de segurança** = 1,65 × desvio-padrão das saídas diárias × √prazo de entrega.
- **Ponto de reposição** = média das saídas diárias × prazo de entrega + estoque de segurança.

O prazo é informado em dias corridos, e os dois resultados são arredondados para cima. Quando o saldo atual chega ao ponto de reposição ou fica abaixo dele, o sistema exibe **COMPRAR**.

## Tecnologias previstas

- **Python** para os cálculos e as regras de estoque.
- **Streamlit** para a interface.
- **SQLite** para guardar os registros localmente.

## Status

Projeto em planejamento.
