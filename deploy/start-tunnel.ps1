$ErrorActionPreference = 'Stop'
$data = Join-Path $env:LOCALAPPDATA 'SocialMediaApp'
$cloudflared = (Get-Content (Join-Path $data 'cloudflared-path.txt') -Raw).Trim()
$config = Join-Path $PSScriptRoot 'cloudflared.yml'
$credentials = Join-Path $env:USERPROFILE '.cloudflared\73017270-0304-48fc-bda7-852ff4b32642.json'

try {
    & $cloudflared tunnel --config $config --no-autoupdate --logfile (Join-Path $data 'tunnel.log') run --credentials-file $credentials 73017270-0304-48fc-bda7-852ff4b32642
    if ($LASTEXITCODE -ne 0) { throw "Cloudflared exited with code $LASTEXITCODE." }
} catch {
    Add-Content -Path (Join-Path $data 'startup-errors.log') -Value "$(Get-Date -Format o) Tunnel startup failed: $_"
    throw
}
