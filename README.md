# Estoque de bebidas

Aplicativo local para acompanhar o estoque do almoxarifado e estimar a reposição com base nas retiradas para a lanchonete.

## Como usar no Windows

Extraia `dist\EstoqueDeBebidas-Windows.zip` e dê dois cliques em `Estoque de Bebidas\Estoque de Bebidas.exe`. O sistema abre no navegador padrão em `http://127.0.0.1:5000`. Mantenha a janela do sistema aberta enquanto usa o app; fechar só a aba do navegador não encerra o servidor. Pressione `Ctrl+C` nessa janela para encerrar.

Os dados da versão distribuída ficam em `%LOCALAPPDATA%\EstoqueDeBebidas\estoque.sqlite3` e continuam no mesmo lugar quando a pasta do programa é atualizada ou movida. No modo de desenvolvimento, o banco fica em `instance/estoque.sqlite3`.

Para levar um banco existente a outro computador, encerre os dois apps antes da cópia. Copie o arquivo SQLite do computador de origem para o novo computador. Se o destino já tiver um banco, faça uma cópia de segurança dele antes de substituí-lo. Coloque o banco recebido em `%LOCALAPPDATA%\EstoqueDeBebidas\estoque.sqlite3` no destino.

Para atualizar a versão, encerre o sistema, faça uma cópia de segurança do banco e extraia o novo ZIP para a pasta do programa. O banco permanece em `%LOCALAPPDATA%` e não é substituído ao atualizar ou mover a pasta do programa.

## Como gerar o ZIP

No Windows, crie o ambiente de build e instale as dependências:

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

Gere a pasta onedir e o ZIP com:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1
```

O arquivo final fica em `dist\EstoqueDeBebidas-Windows.zip`. O ZIP contém a pasta completa do programa e o executável. Não inclui o banco local.

Para validar o ZIP extraído no Windows, rode:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\validate_packaged_exe.ps1
```

Esse teste usa um banco temporário, tira o Python do `PATH` do executável e confere inicialização, CSS, cadastro, lançamentos, persistência após mover a pasta e mensagens de erro.

## Desenvolvimento e testes

Abra o terminal na pasta do projeto. Na primeira vez, crie o ambiente virtual e instale as dependências:

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para iniciar o sistema, rode:

```cmd
.\.venv\Scripts\python.exe app.py
```

Abra [http://127.0.0.1:5000](http://127.0.0.1:5000) no navegador e deixe o terminal aberto enquanto usa o app. Pressione `Ctrl+C` para encerrar.

Os dados ficam em `instance/estoque.sqlite3`. Para fazer backup, encerre o app e copie esse arquivo.

## Reposição

O cálculo usa as retiradas diárias dos últimos 90 dias corridos, incluindo hoje na data local do computador. Entram na amostra apenas os dias fechados desde o cadastro da bebida; um dia fechado sem retiradas vale zero. Dias abertos ficam fora do cálculo, embora suas movimentações já alterem o saldo.

Com menos de dois dias fechados, o histórico é insuficiente. Com amostra suficiente, o estoque de segurança usa `ceil(1,65 × stdev(saídas) × √prazo)` e o ponto de reposição usa `ceil(mean(saídas) × prazo + estoque de segurança)`. O desvio-padrão é amostral. O fator 1,65 corresponde a um nível de serviço aproximado sob as hipóteses do modelo, não a uma garantia.

## Testes

Rode:

```cmd
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
