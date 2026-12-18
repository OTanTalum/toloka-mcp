& {
    $ErrorActionPreference = 'Stop'
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'Install uv from https://docs.astral.sh/uv/ and restart PowerShell.'
        }
        winget install --id astral-sh.uv -e
        if ($LASTEXITCODE -ne 0) { throw 'WinGet could not install uv.' }
        $env:Path = "$env:LOCALAPPDATA\Microsoft\WinGet\Links;$env:Path"
    }
    $package = 'toloka-mcp @ https://github.com/OTanTalum/toloka-mcp/archive/0840506eca906e2d402c6a075b7cf13c813748b7.zip#sha256=70b0feb835fc0d4fbbabc5012a135d91ce90a5056c4839a5a13f4ed8f24ba42f'
    uv tool install --python 3.12 --reinstall-package toloka-mcp $package
    if ($LASTEXITCODE -ne 0) { throw 'Package installation failed.' }
    $bin = uv tool dir --bin
    if ($LASTEXITCODE -ne 0) { throw 'Cannot find uv tool directory.' }
    uv tool update-shell
    $env:Path = "$bin;$env:Path"
    $exe = Join-Path $bin 'toloka.exe'
    Write-Host "Next launch: $exe"
    & $exe setup
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Setup incomplete. Run toloka setup to retry.' }
}
