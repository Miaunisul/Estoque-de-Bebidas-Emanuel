$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ArchivePath = Join-Path $ProjectRoot "dist\EstoqueDeBebidas-Windows.zip"
$ValidationRoot = Join-Path $env:TEMP ("EstoqueBebidas-validacao-" + [guid]::NewGuid().ToString("N"))
$OriginalLocalAppData = $env:LOCALAPPDATA
$OriginalPath = $env:PATH
$OriginalBrowser = $env:BROWSER
$OriginalEstoquePort = $env:ESTOQUE_PORT
$RunningApps = [System.Collections.Generic.List[object]]::new()

function Iniciar-AppEmpacotado($CaminhoExe, $Nome, $DiretorioTrabalho) {
    $Saida = Join-Path $ValidationRoot "$Nome.out.txt"
    $Erro = Join-Path $ValidationRoot "$Nome.err.txt"
    $Processo = Start-Process `
        -FilePath $CaminhoExe `
        -WorkingDirectory $DiretorioTrabalho `
        -WindowStyle Hidden `
        -RedirectStandardOutput $Saida `
        -RedirectStandardError $Erro `
        -PassThru
    $Item = [PSCustomObject]@{ Process = $Processo; Saida = $Saida; Erro = $Erro }
    $RunningApps.Add($Item)
    return $Item
}

function Texto-Saida($App) {
    $Partes = @()
    if (Test-Path -LiteralPath $App.Saida) { $Partes += Get-Content -LiteralPath $App.Saida -Raw }
    if (Test-Path -LiteralPath $App.Erro) { $Partes += Get-Content -LiteralPath $App.Erro -Raw }
    return $Partes -join "`n"
}

function Aguardar-Servidor($App, $Url) {
    $Limite = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $Limite) {
        if ($App.Process.HasExited) {
            throw "O executável encerrou durante a inicialização. $(Texto-Saida $App)"
        }
        try {
            $Resposta = Invoke-WebRequest -Uri $Url -TimeoutSec 1 -UseBasicParsing
            if ($Resposta.StatusCode -eq 200) { return $Resposta }
        } catch {
            Start-Sleep -Milliseconds 250
        }
    }
    throw "O executável não respondeu em $Url. $(Texto-Saida $App)"
}

function Aguardar-AberturaNavegador($App, $Url) {
    $Limite = (Get-Date).AddSeconds(10)
    while ((Get-Date) -lt $Limite) {
        $Saida = Texto-Saida $App
        $Confirmacoes = [regex]::Matches(
            $Saida,
            [regex]::Escape("Navegador aberto em $Url")
        ).Count
        $UrlsEncaminhadas = [regex]::Matches(
            $Saida,
            '(?m)^' + [regex]::Escape($Url) + '\s*$'
        ).Count
        if ($Confirmacoes -eq 1 -and $UrlsEncaminhadas -eq 1) { return }
        if ($Saida.Contains("Não foi possível abrir o navegador")) {
            throw "O Windows não abriu o navegador padrão. $Saida"
        }
        Start-Sleep -Milliseconds 200
    }
    throw "O executável não confirmou a abertura do navegador. $(Texto-Saida $App)"
}

function Enviar-Formulario($Uri, $Valores) {
    $Request = [System.Net.HttpWebRequest]::Create($Uri)
    $Request.Method = "POST"
    $Request.AllowAutoRedirect = $false
    $Request.ContentType = "application/x-www-form-urlencoded"
    $Campos = foreach ($Chave in $Valores.Keys) {
        "{0}={1}" -f [System.Net.WebUtility]::UrlEncode([string]$Chave),
            [System.Net.WebUtility]::UrlEncode([string]$Valores[$Chave])
    }
    $Bytes = [System.Text.Encoding]::UTF8.GetBytes($Campos -join "&")
    $Request.ContentLength = $Bytes.Length
    $Stream = $Request.GetRequestStream()
    try { $Stream.Write($Bytes, 0, $Bytes.Length) }
    finally { $Stream.Dispose() }
    $Response = $Request.GetResponse()
    try { return [int]$Response.StatusCode }
    finally { $Response.Close() }
}

function Encerrar-App($App) {
    if (-not $App.Process.HasExited) {
        Stop-Process -Id $App.Process.Id -Force
        $App.Process.WaitForExit()
    }
}

function Obter-DonoDaPorta($Porta) {
    $Netstat = Join-Path $env:SystemRoot "System32\netstat.exe"
    foreach ($Linha in (& $Netstat -ano -p tcp)) {
        if ($Linha -match '^\s*TCP\s+(?:127\.0\.0\.1|0\.0\.0\.0|\[::\]|::):([0-9]+)\s+\S+\s+LISTENING\s+(\d+)\s*$') {
            if ([int]$Matches[1] -ne $Porta) { continue }
            return [int]$Matches[2]
        }
    }
    return $null
}

function Obter-PortaLivre {
    $ListenerTemporario = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $ListenerTemporario.Start()
    try { return [int]$ListenerTemporario.LocalEndpoint.Port }
    finally { $ListenerTemporario.Stop() }
}

try {
    if (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf)) {
        throw "ZIP não encontrado. Gere-o com build_windows.ps1 primeiro."
    }

    New-Item -ItemType Directory -Path $ValidationRoot -Force | Out-Null
    $ExtractRoot = Join-Path $ValidationRoot "extraido"
    $LocalAppDataTeste = Join-Path $ValidationRoot "LocalAppData"
    New-Item -ItemType Directory -Path $ExtractRoot, $LocalAppDataTeste -Force | Out-Null
    Expand-Archive -LiteralPath $ArchivePath -DestinationPath $ExtractRoot

    $PastaPrograma = Join-Path $ExtractRoot "Estoque de Bebidas"
    $CaminhoExe = Join-Path $PastaPrograma "Estoque de Bebidas.exe"
    if (-not (Test-Path -LiteralPath $CaminhoExe -PathType Leaf)) {
        throw "O ZIP extraído não contém Estoque de Bebidas.exe."
    }

    $PortaTeste = Obter-PortaLivre
    $UrlBase = "http://127.0.0.1:$PortaTeste"
    $UrlApp = "$UrlBase/"
    $ListenerExistente = Obter-DonoDaPorta $PortaTeste
    if ($ListenerExistente) {
        throw "A porta de teste $PortaTeste já está em uso; nenhum lançamento foi enviado."
    }

    $env:LOCALAPPDATA = $LocalAppDataTeste
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:BROWSER = "cmd.exe /c echo %s"
    $env:ESTOQUE_PORT = [string]$PortaTeste
    if (Get-Command python -ErrorAction SilentlyContinue) {
        throw "O teste deveria rodar sem Python no PATH."
    }

    $PrimeiraExecucao = Iniciar-AppEmpacotado $CaminhoExe "primeira-execucao" $PastaPrograma
    $Pagina = Aguardar-Servidor $PrimeiraExecucao $UrlApp
    $PidServidor = Obter-DonoDaPorta $PortaTeste
    if ($PidServidor -ne $PrimeiraExecucao.Process.Id) {
        throw "A porta $PortaTeste respondeu a outro processo (PID $PidServidor); nenhum lançamento foi enviado."
    }
    $SaidaInicial = Texto-Saida $PrimeiraExecucao
    $CaminhoBancoEsperado = Join-Path $LocalAppDataTeste "EstoqueDeBebidas\estoque.sqlite3"
    if ($SaidaInicial -notmatch [regex]::Escape("Banco de dados: $CaminhoBancoEsperado")) {
        $BancosNoPrograma = Get-ChildItem -LiteralPath $PastaPrograma -Recurse -File -Filter "estoque.sqlite3" |
            ForEach-Object { $_.FullName }
        throw "O executável não selecionou o banco temporário esperado: $CaminhoBancoEsperado. Banco criado no programa: $($BancosNoPrograma -join ', '). Saída: $SaidaInicial"
    }
    $Css = Invoke-WebRequest -Uri "$UrlBase/static/style.css" -TimeoutSec 5 -UseBasicParsing
    if ($Css.StatusCode -ne 200 -or $Css.Content -notmatch "#2f639a") {
        throw "O CSS não foi servido pelo executável extraído."
    }
    Aguardar-AberturaNavegador $PrimeiraExecucao $UrlApp

    $Hoje = Get-Date -Format "yyyy-MM-dd"
    $NomeBebidaTeste = "Bebida teste " + [guid]::NewGuid().ToString("N")
    $StatusCadastro = Enviar-Formulario "$UrlBase/bebidas" @{
        nome = $NomeBebidaTeste
        saldo_inicial = "10"
        prazo_dias = "4"
    }
    if ($StatusCadastro -ne 302) { throw "O cadastro de bebida não foi aceito pelo servidor." }
    $BebidaCadastrada = [regex]::Match(
        (Invoke-WebRequest -Uri "$UrlBase/bebidas" -UseBasicParsing).Content,
        'name="prazo_dias" type="number" min="1" step="1" value="4"'
    )
    if (-not $BebidaCadastrada.Success) { throw "A bebida de teste não foi cadastrada." }
    $HtmlMovimentacoes = (Invoke-WebRequest -Uri "$UrlBase/movimentacoes" -UseBasicParsing).Content
    $SeletorBebida = [regex]::Match(
        $HtmlMovimentacoes,
        'option value="([0-9]+)"\s*>' + [regex]::Escape($NomeBebidaTeste)
    )
    if (-not $SeletorBebida.Success) { throw "A bebida não aparece no formulário de movimentação." }
    $IdBebidaNumerico = $SeletorBebida.Groups[1].Value

    foreach ($Lancamento in @(
        @{ tipo = "entrada"; quantidade = "5" },
        @{ tipo = "retirada"; quantidade = "3" }
    )) {
        $StatusMovimentacao = Enviar-Formulario "$UrlBase/movimentacoes" @{
            bebida_id = $IdBebidaNumerico
            tipo = $Lancamento.tipo
            data = $Hoje
            quantidade = $Lancamento.quantidade
        }
        if ($StatusMovimentacao -ne 302) { throw "Uma movimentação de teste não foi aceita." }
    }

    $Pagina = Invoke-WebRequest -Uri $UrlApp -UseBasicParsing
    $SaldoEsperado = [regex]::Escape($NomeBebidaTeste) + '</td>\s*<td class="numeric">12</td>'
    if ($Pagina.Content -notmatch $SaldoEsperado) {
        $HistoricoDiagnostico = Invoke-WebRequest -Uri "$UrlBase/movimentacoes" -UseBasicParsing
        throw "O saldo 12 após a entrada e a retirada não apareceu. Histórico: $($HistoricoDiagnostico.Content) Reposição: $($Pagina.Content)"
    }
    $BancoTeste = Join-Path $LocalAppDataTeste "EstoqueDeBebidas\estoque.sqlite3"
    if (-not (Test-Path -LiteralPath $BancoTeste -PathType Leaf)) {
        throw "O banco da versão empacotada não foi criado em LOCALAPPDATA."
    }
    if (Test-Path -LiteralPath (Join-Path $PastaPrograma "instance\estoque.sqlite3")) {
        throw "O executável criou um banco dentro da pasta do programa."
    }

    Encerrar-App $PrimeiraExecucao
    $PastaMovida = Join-Path $ValidationRoot "programa-movido"
    New-Item -ItemType Directory -Path $PastaMovida | Out-Null
    Move-Item -LiteralPath $PastaPrograma -Destination $PastaMovida
    $PastaProgramaMovida = Join-Path $PastaMovida "Estoque de Bebidas"
    $ExeMovido = Join-Path $PastaProgramaMovida "Estoque de Bebidas.exe"

    $ExecucaoMovida = Iniciar-AppEmpacotado $ExeMovido "execucao-movida" $PastaProgramaMovida
    Aguardar-Servidor $ExecucaoMovida $UrlApp | Out-Null
    $PidServidorMovido = Obter-DonoDaPorta $PortaTeste
    if ($PidServidorMovido -ne $ExecucaoMovida.Process.Id) {
        throw "A inicialização após mover a pasta foi atendida por outro processo."
    }
    Aguardar-AberturaNavegador $ExecucaoMovida $UrlApp
    $PaginaMovida = Invoke-WebRequest -Uri $UrlApp -UseBasicParsing
    if ($PaginaMovida.Content -notmatch $SaldoEsperado) {
        throw "Os dados não persistiram após fechar e mover a pasta do programa."
    }
    $CssMovido = Invoke-WebRequest -Uri "$UrlBase/static/style.css" -UseBasicParsing
    if ($CssMovido.StatusCode -ne 200 -or $CssMovido.Content -notmatch "#2f639a") {
        throw "O CSS não foi carregado após mover a pasta do programa."
    }
    Encerrar-App $ExecucaoMovida

    $PortaConflito = Obter-PortaLivre
    $ListenerConflito = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback,
        $PortaConflito
    )
    $ListenerConflito.Start()
    $env:ESTOQUE_PORT = [string]$PortaConflito
    try {
        $PortaOcupada = Iniciar-AppEmpacotado $ExeMovido "porta-ocupada" $PastaProgramaMovida
        Start-Sleep -Seconds 3
        $MensagemPorta = Texto-Saida $PortaOcupada
        if ($MensagemPorta -notmatch "A porta $PortaConflito já está em uso") {
            throw "O executável não explicou que a porta $PortaConflito está ocupada. $MensagemPorta"
        }
        if ($MensagemPorta -match "Navegador aberto") {
            throw "O navegador foi aberto apesar de o servidor não iniciar."
        }
        Encerrar-App $PortaOcupada
    }
    finally {
        $ListenerConflito.Stop()
    }

    $CaminhoLocalBloqueado = Join-Path $ValidationRoot "LOCALAPPDATA-como-arquivo"
    Set-Content -LiteralPath $CaminhoLocalBloqueado -Value "bloqueio"
    $env:LOCALAPPDATA = $CaminhoLocalBloqueado
    $env:ESTOQUE_PORT = [string]$PortaTeste
    $ErroBanco = Iniciar-AppEmpacotado $ExeMovido "erro-banco" $PastaProgramaMovida
    Start-Sleep -Seconds 3
    $MensagemBanco = Texto-Saida $ErroBanco
    if ($MensagemBanco -notmatch "Não foi possível abrir ou inicializar o banco de dados") {
        throw "O executável não explicou a falha ao abrir o banco. $MensagemBanco"
    }
    Encerrar-App $ErroBanco

    Write-Host "OK: executável extraído e iniciado sem Python no PATH."
    Write-Host "OK: navegador, CSS, cadastro, entrada, retirada e saldo conferidos."
    Write-Host "OK: dados persistiram após reiniciar e mover a pasta do programa."
    Write-Host "OK: erro de porta ocupada e falha do banco exibiram mensagens claras."
}
finally {
    foreach ($App in $RunningApps) { Encerrar-App $App }
    $env:LOCALAPPDATA = $OriginalLocalAppData
    $env:PATH = $OriginalPath
    if ($null -eq $OriginalEstoquePort) {
        Remove-Item Env:ESTOQUE_PORT -ErrorAction SilentlyContinue
    } else {
        $env:ESTOQUE_PORT = $OriginalEstoquePort
    }
    if ($null -eq $OriginalBrowser) {
        Remove-Item Env:BROWSER -ErrorAction SilentlyContinue
    } else {
        $env:BROWSER = $OriginalBrowser
    }
    if (Test-Path -LiteralPath $ValidationRoot) {
        $TempRoot = (Resolve-Path $env:TEMP).Path.TrimEnd('\') + '\'
        $ResolvedValidation = [System.IO.Path]::GetFullPath($ValidationRoot)
        if (-not $ResolvedValidation.StartsWith($TempRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "A pasta de validação está fora de TEMP; não será removida."
        }
        Remove-Item -LiteralPath $ResolvedValidation -Recurse -Force
    }
}
