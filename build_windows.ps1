$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path $PSScriptRoot).Path
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$DistRoot = Join-Path $ProjectRoot "dist"
$BuildRoot = Join-Path $ProjectRoot "build\pyinstaller"
$Templates = Join-Path $ProjectRoot "templates"
$StaticFiles = Join-Path $ProjectRoot "static"
$AppDirectory = Join-Path $DistRoot "Estoque de Bebidas"
$ZipPath = Join-Path $DistRoot "EstoqueDeBebidas-Windows.zip"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Ambiente virtual não encontrado. Crie .venv e instale requirements-build.txt primeiro."
}

New-Item -ItemType Directory -Path $DistRoot -Force | Out-Null
$ResolvedDist = (Resolve-Path -LiteralPath $DistRoot).Path.TrimEnd('\') + '\'
$ResolvedApp = [System.IO.Path]::GetFullPath($AppDirectory)
if (-not $ResolvedApp.StartsWith($ResolvedDist, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "A pasta de saída do executável está fora de dist."
}
if (Test-Path -LiteralPath $ResolvedApp) {
    Remove-Item -LiteralPath $ResolvedApp -Recurse -Force
}

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --console `
    --name "Estoque de Bebidas" `
    --distpath $DistRoot `
    --workpath $BuildRoot `
    --specpath $BuildRoot `
    --add-data "$Templates;templates" `
    --add-data "$StaticFiles;static" `
    launcher.py
if ($LASTEXITCODE -ne 0) {
    throw "O PyInstaller terminou com erro."
}

$Executable = Join-Path $AppDirectory "Estoque de Bebidas.exe"
if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
    throw "O executável não foi gerado no caminho esperado: $Executable"
}

$IncludedDatabase = Get-ChildItem -LiteralPath $AppDirectory -Recurse -File |
    Where-Object { $_.Name -eq "estoque.sqlite3" -or $_.Name -like "estoque.sqlite3-*" }
if ($IncludedDatabase) {
    throw "O pacote contém um banco local. Remova-o antes de distribuir."
}

if (Test-Path -LiteralPath $ZipPath -PathType Leaf) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory(
    $AppDirectory,
    $ZipPath,
    [System.IO.Compression.CompressionLevel]::Optimal,
    $true
)
$Zip = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
try {
    $Entries = @($Zip.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
    foreach ($RequiredEntry in @(
        "Estoque de Bebidas/Estoque de Bebidas.exe",
        "Estoque de Bebidas/_internal/templates/base.html",
        "Estoque de Bebidas/_internal/static/style.css"
    )) {
        if ($Entries -notcontains $RequiredEntry) {
            throw "O ZIP não contém o arquivo necessário: $RequiredEntry"
        }
    }
    if ($Entries | Where-Object { $_ -match '(^|/)estoque\.sqlite3($|-)' }) {
        throw "O ZIP contém um banco local."
    }
}
finally {
    $Zip.Dispose()
}

Write-Host "ZIP criado em: $ZipPath"
