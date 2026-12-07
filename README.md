# Estoque de bebidas

Aplicativo local para acompanhar o estoque do almoxarifado e estimar a reposição com base nas retiradas para a lanchonete.

## Rodar no Windows

Instale o Python 3.9 ou mais recente. No PowerShell, na pasta do projeto, crie um ambiente e instale o Flask:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Abra <http://127.0.0.1:5000> no navegador. Para encerrar, volte ao terminal e pressione `Ctrl+C`.

O banco SQLite é criado automaticamente em `instance/estoque.sqlite3` na primeira execução. O app calcula o saldo inicial mais as entradas menos as retiradas.

## Reposição

O cálculo usa as retiradas diárias dos últimos 90 dias corridos, incluindo hoje na data local do computador. Entram na amostra apenas os dias fechados desde o cadastro da bebida; um dia fechado sem retiradas vale zero. Dias abertos ficam fora do cálculo, embora suas movimentações já alterem o saldo.

Com menos de dois dias fechados, o histórico é insuficiente. Com amostra suficiente, o estoque de segurança usa `ceil(1,65 × stdev(saídas) × √prazo)` e o ponto de reposição usa `ceil(mean(saídas) × prazo + estoque de segurança)`. O desvio-padrão é amostral. O fator 1,65 corresponde a um nível de serviço aproximado sob as hipóteses do modelo, não a uma garantia.

## Backup

Encerre o app com `Ctrl+C` antes de fazer o backup. Copie `instance/estoque.sqlite3` para outro local e mantenha a cópia em segurança. Não copie o banco enquanto o app estiver em execução.

## Testes

Com o ambiente virtual ativo, rode:

```powershell
python -m unittest discover -s tests -v
```
