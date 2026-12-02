param(
    [string]$PastaBI = (Join-Path $PSScriptRoot '../exports/bi'),
    [string]$Saida = (Join-Path $PSScriptRoot '../exports/ranking-b3.html')
)

$ErrorActionPreference = 'Stop'
$cultura = [Globalization.CultureInfo]::GetCultureInfo('pt-BR')
$setores = @{
    bens_industriais = 'Bens industriais'
    energia = 'Energia'
    financeiro = 'Financeiro'
    mineracao = 'Mineração'
    petroleo = 'Petróleo'
    telecom = 'Telecom'
}
$setorPorTicker = @{}
Import-Csv (Join-Path $PastaBI 'dim_ativo.csv') -Delimiter ';' -Encoding UTF8 |
    ForEach-Object { $setorPorTicker[$_.ticker] = $_.setor }

$scores = @(Import-Csv (Join-Path $PastaBI 'f_score.csv') -Delimiter ';' -Encoding UTF8)
if ($scores.Count -eq 0) {
    throw 'f_score.csv não tem snapshots. Execute exportar_bi.py.'
}
$ultimaData = ($scores.data_snapshot | Sort-Object -Descending | Select-Object -First 1)

function Convert-Nota([string]$Valor) {
    if ($Valor -eq '') { return $null }
    $nota = [double]::Parse($Valor, [Globalization.NumberStyles]::Float, $cultura)
    if ([double]::IsNaN($nota) -or [double]::IsInfinity($nota)) { return $null }
    return $nota
}

$ativos = @(
    foreach ($linha in $scores) {
        if ($linha.data_snapshot -ne $ultimaData) { continue }
        $setor = $setorPorTicker[$linha.ticker]
        $nomeSetor = 'Setor não informado'
        if ($setor) {
            $nomeSetor = $cultura.TextInfo.ToTitleCase($setor.Replace('_', ' '))
            if ($setores.ContainsKey($setor)) { $nomeSetor = $setores[$setor] }
        }

        @{
            ticker = $linha.ticker
            setor = $nomeSetor
            fundamentalista = Convert-Nota $linha.score_fundamentalista
            reversao = Convert-Nota $linha.score_reversao
            usados = Convert-Nota $linha.indicadores_usados
            aplicaveis = Convert-Nota $linha.indicadores_aplicaveis
        }
    }
)

$snapshot = @{
    data = [datetime]::ParseExact($ultimaData, 'yyyy-MM-dd', $cultura).ToString('dd/MM/yyyy', $cultura)
    ativos = $ativos
}
$json = (ConvertTo-Json -InputObject $snapshot -Depth 4 -Compress).Replace('<', '\u003c')
$modelo = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'ranking.html') -Raw -Encoding UTF8
$caminho = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Saida)
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($caminho))
[IO.File]::WriteAllText($caminho, $modelo.Replace('/* SNAPSHOT */', $json))
Write-Output $caminho
