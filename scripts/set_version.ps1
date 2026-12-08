param(
    [Parameter(Mandatory=$true)]
    [string]$Version
)

$ErrorActionPreference = 'Stop'

if ($Version -notmatch '^\d+(\.\d+){1,3}$') {
    Write-Host "Invalid version '$Version'. Use digits and dots, for example 1.8.21." -ForegroundColor Red
    exit 1
}

$path = Join-Path $PSScriptRoot '..\version.py'
if (!(Test-Path -LiteralPath $path)) {
    Write-Host "version.py was not found: $path" -ForegroundColor Red
    exit 1
}

$content = Get-Content -LiteralPath $path -Raw
$match = [regex]::Match($content, '(?m)^APP_VERSION\s*=\s*"(?<version>[^"]+)"')
if (!$match.Success) {
    Write-Host 'APP_VERSION was not found in version.py.' -ForegroundColor Red
    exit 1
}

try {
    $oldVersion = [version]$match.Groups['version'].Value
    $newVersion = [version]$Version
} catch {
    Write-Host 'The current or new version has an invalid format.' -ForegroundColor Red
    exit 1
}

if ($newVersion -le $oldVersion) {
    Write-Host "The new version ($Version) must be greater than the current version ($($match.Groups['version'].Value))." -ForegroundColor Red
    exit 1
}

$replacement = 'APP_VERSION = "' + $Version + '"'
$content = [regex]::Replace($content, '(?m)^APP_VERSION\s*=\s*"[^"]+"', $replacement, 1)
Set-Content -LiteralPath $path -Value $content -Encoding utf8
Write-Host "Application version updated: $($match.Groups['version'].Value) -> $Version" -ForegroundColor Green
exit 0
