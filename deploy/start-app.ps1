$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$data = Join-Path $env:LOCALAPPDATA 'SocialMediaApp'

try {
    $python = (Get-Content (Join-Path $data 'python-path.txt') -Raw).Trim()
    $secret = (Get-Content (Join-Path $data 'secret.dpapi') -Raw).Trim() | ConvertTo-SecureString
    $env:DJANGO_SECRET_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    $env:DJANGO_DEBUG = 'false'
    $env:DJANGO_SETTINGS_MODULE = 'SocialMediaApp.production'
    $env:SOCIALMEDIA_DATA_DIR = $data
    Set-Location $project

    & $python -m waitress --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto SocialMediaApp.wsgi:application
    if ($LASTEXITCODE -ne 0) { throw "Waitress exited with code $LASTEXITCODE." }
} catch {
    Add-Content -Path (Join-Path $data 'startup-errors.log') -Value "$(Get-Date -Format o) App startup failed: $_"
    throw
}
