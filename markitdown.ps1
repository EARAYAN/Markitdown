<#
MarkItDown commands for Windows PowerShell and PowerShell 7.

  .\markitdown.ps1 Markdown "C:\Users\me\Desktop\report.pdf"
  .\markitdown.ps1 Shrink   "C:\Users\me\Desktop\report.pdf"
  .\markitdown.ps1 Shrink   "C:\Users\me\Desktop\report.pdf" -Target 50
  .\markitdown.ps1 Shrink   "C:\Users\me\Desktop\report.pdf" -Lossless
  .\markitdown.ps1 Find pdf
  .\markitdown.ps1 Find pdf -Csv

Put this folder on your PATH, or add a function to your PowerShell profile:
  function markitdown { & "C:\Users\me\Desktop\MarkItDown\markitdown.ps1" @args }
Then you can type:  markitdown Find pdf
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Command,

    [Parameter(Position = 1)]
    [string]$Path,

    [double]$Target = 100,
    [switch]$Lossless,
    [switch]$Csv
)

$ErrorActionPreference = 'Stop'
$cli = Join-Path $PSScriptRoot 'markitdown_cli.py'

$python = $null
foreach ($candidate in @('python', 'py')) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) { $python = $candidate; break }
}
if (-not $python) {
    Write-Error 'Python 3 was not found. Install it from python.org and tick "Add Python to PATH".'
    exit 1
}

switch ($Command.ToLower()) {
    'markdown' {
        if (-not $Path) { throw 'Usage: markitdown.ps1 Markdown "path\to\file"' }
        & $python $cli markdown $Path
    }
    'shrink' {
        if (-not $Path) { throw 'Usage: markitdown.ps1 Shrink "path\to\file.pdf"' }
        $arguments = @('shrink', $Path, '--target', $Target)
        if ($Lossless) { $arguments += '--lossless' }
        & $python $cli @arguments
    }
    'find' {
        $arguments = @('find')
        if ($Csv) { $arguments += '--csv' }
        & $python $cli @arguments
    }
    default {
        throw "Unknown command '$Command'. Use Markdown, Shrink or Find."
    }
}
