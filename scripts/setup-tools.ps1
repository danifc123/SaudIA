<#
.SYNOPSIS
    Instala as ferramentas globais de desenvolvimento do SaudIA (OpenSpec e UI UX Pro Max).

.DESCRIPTION
    Script idempotente: cada etapa só roda se a ferramenta ainda não estiver instalada.
    Guarda apenas a receita de instalação; nenhum arquivo de terceiros é versionado aqui.

.PARAMETER DryRun
    Mostra o que seria executado, sem instalar nada.

.EXAMPLE
    .\scripts\setup-tools.ps1 -DryRun
    .\scripts\setup-tools.ps1
#>
[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

#region Helpers

# Executa (ou apenas exibe, no DryRun) um comando externo. Falha se o exit code != 0.
function Invoke-Step {
    param([string]$Description, [string]$Command, [string[]]$Arguments)

    $line = "$Command $($Arguments -join ' ')"
    if ($DryRun) {
        Write-Host "[DRY-RUN] $Description -> $line" -ForegroundColor Yellow
        return
    }

    Write-Host "[RUN] $Description -> $line" -ForegroundColor Cyan
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao executar: $line (exit code $LASTEXITCODE)"
    }
}

# Retorna $true se o comando existe no PATH.
function Test-CommandAvailable {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

#endregion

#region Pré-requisitos

if (-not (Test-CommandAvailable 'npm')) {
    throw 'npm não encontrado. Instale o Node.js antes de continuar.'
}

#endregion

#region OpenSpec

if (Test-CommandAvailable 'openspec') {
    Write-Host '[OK] OpenSpec já instalado, nada a fazer.' -ForegroundColor Green
}
else {
    Invoke-Step 'Instalar OpenSpec' 'npm' @('install', '-g', '@fission-ai/openspec@latest')
}

#endregion

#region UI UX Pro Max

$uiUxSkillPath = Join-Path $HOME '.claude\skills\ui-ux-pro-max'

if (-not (Test-CommandAvailable 'uipro')) {
    Invoke-Step 'Instalar UI UX Pro Max CLI' 'npm' @('install', '-g', 'ui-ux-pro-max-cli')
}
else {
    Write-Host '[OK] uipro já instalado.' -ForegroundColor Green
}

if (Test-Path $uiUxSkillPath) {
    Write-Host '[OK] Skill ui-ux-pro-max já presente em ~/.claude/skills.' -ForegroundColor Green
}
else {
    Invoke-Step 'Instalar a skill globalmente' 'uipro' @('init', '--ai', 'claude', '--global')
}

#endregion

Write-Host 'Concluído.' -ForegroundColor Green
