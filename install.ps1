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
    $package = 'toloka-mcp @ https://github.com/OTanTalum/toloka-mcp/archive/621a91041e9f888495d0c94f0bac1a5f88244d38.zip#sha256=be4a967c88affe133baa3a12a7e7d18718f8a6285389719859b698ed258678b1'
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
