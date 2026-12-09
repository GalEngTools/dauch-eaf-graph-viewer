param(
    [string]$InstallDir = $PSScriptRoot,
    [int]$LauncherId,
    [int]$EngineId,
    [switch]$Apply,
    [string]$PreviousVersion
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$title = 'Dauch EAF Graph Viewer Update'
$exe = 'Dauch EAF Graph Viewer.exe'
$zipName = 'Dauch_EAF_Graph_Viewer_Windows.zip'
$repo = 'GalEngTools/dauch-eaf-graph-viewer'

function Get-Version([string]$Text) {
    if ($Text.Trim() -notmatch '^v?([0-9]+\.[0-9]+\.[0-9]+)$') {
        throw 'Expected a stable release version such as 1.2.0.'
    }
    return [version]$Matches[1]
}


function Get-Sha256([string]$Path) {
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try {
            return [BitConverter]::ToString($sha256.ComputeHash($stream)).Replace('-', '')
        } finally {
            $stream.Dispose()
        }
    } finally {
        $sha256.Dispose()
    }
}
if ($Apply) {
    # The staged folder and backup are on the same volume as the installation.
    $parent = Split-Path -Parent $InstallDir
    Set-Location -LiteralPath $parent
    $backup = Join-Path $parent ('Dauch EAF Graph Viewer backup ' + [guid]::NewGuid().ToString('N'))
    $staged = Join-Path $PSScriptRoot 'Dauch EAF Graph Viewer'
    $lock = $null
    $moved = $false
    $installed = $false
    try {
        foreach ($idToWait in @($LauncherId, $EngineId)) {
            if ($idToWait -gt 0) {
                $process = Get-Process -Id $idToWait -ErrorAction SilentlyContinue
                if ($process -and !$process.WaitForExit(30000)) {
                    throw 'Close the viewer and try the update again.'
                }
            }
        }
        $lock = [IO.File]::Open("$InstallDir.update-lock", 'OpenOrCreate', 'ReadWrite', 'None')
        if ((Get-Version (Get-Content -LiteralPath (Join-Path $InstallDir 'VERSION.txt') -Raw)) -ne (Get-Version $PreviousVersion)) {
            throw 'The installed version changed while the update was being prepared.'
        }
        [IO.Directory]::Move($InstallDir, $backup)
        $moved = $true
        [IO.Directory]::Move($staged, $InstallDir)
        $installed = $true
        Start-Process -FilePath (Join-Path $InstallDir $exe) -WorkingDirectory $parent
    } catch {
        $detail = $_.Exception.Message
        try {
            if ($installed) { [IO.Directory]::Move($InstallDir, $staged) }
            if ($moved) { [IO.Directory]::Move($backup, $InstallDir) }
        } catch {
            $detail += "`nThe previous app is in: $backup"
        }
        [void][Windows.Forms.MessageBox]::Show($detail, $title)
    } finally {
        if ($lock) { $lock.Dispose() }
        Remove-Item -LiteralPath $PSScriptRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    exit
}

$stage = $null
$handedOff = $false
try {
    $InstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
    $current = Get-Version (Get-Content -LiteralPath (Join-Path $InstallDir 'VERSION.txt') -Raw)
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    try {
        $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases/latest" -TimeoutSec 20
    } catch {
        if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 404) {
            # Private releases are available through the user's signed-in browser.
            Start-Process "https://github.com/$repo/releases/latest"
            exit
        }
        throw
    }
    $next = Get-Version $release.tag_name
    if ($next -le $current) {
        [void][Windows.Forms.MessageBox]::Show("Version $current is up to date.", $title)
        exit
    }
    $asset = $release.assets | Where-Object name -eq $zipName | Select-Object -First 1
    $checksum = $release.assets | Where-Object name -eq 'SHA256SUMS.txt' | Select-Object -First 1
    $releaseUrl = "https://github.com/$repo/releases/download/$($release.tag_name)"
    if ($asset.browser_download_url -cne "$releaseUrl/$zipName" -or
        $checksum.browser_download_url -cne "$releaseUrl/SHA256SUMS.txt") {
        throw 'The latest release does not have a Windows ZIP and checksum.'
    }
    $answer = [Windows.Forms.MessageBox]::Show(
        "Install version $next and restart? Save any views you want to keep before updating. You will need to reopen your recordings.",
        $title, [Windows.Forms.MessageBoxButtons]::OKCancel)
    if ($answer -ne [Windows.Forms.DialogResult]::OK) { exit }

    $stage = Join-Path (Split-Path -Parent $InstallDir) ('.eaf-update-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    $zip = Join-Path $stage $zipName
    $manifest = Join-Path $stage 'SHA256SUMS.txt'
    Invoke-WebRequest -UseBasicParsing -Uri $checksum.browser_download_url -TimeoutSec 30 -OutFile $manifest
    $pattern = '^([0-9a-fA-F]{64})\s+\*?' + [regex]::Escape($zipName) + '$'
    $expected = @(Get-Content -LiteralPath $manifest | ForEach-Object {
        if ($_.Trim() -match $pattern) { $Matches[1] }
    })
    if ($expected.Count -ne 1) { throw 'The Windows ZIP checksum is missing or ambiguous.' }
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -TimeoutSec 180 -OutFile $zip
    if ((Get-Sha256 $zip) -ine $expected[0]) {
        throw 'The downloaded ZIP did not match the release checksum.'
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $stage)
    $staged = Join-Path $stage 'Dauch EAF Graph Viewer'
    foreach ($file in @($exe, 'engine\EAFGraphEngine.exe', 'Update-GraphViewer.ps1', 'VERSION.txt')) {
        if (!(Test-Path -LiteralPath (Join-Path $staged $file) -PathType Leaf)) {
            throw "The update ZIP is missing $file."
        }
    }
    if ((Get-Version (Get-Content -LiteralPath (Join-Path $staged 'VERSION.txt') -Raw)) -ne $next) {
        throw 'The ZIP version does not match the GitHub release tag.'
    }
    $worker = Join-Path $stage 'Apply-Update.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $worker
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$worker`" -Apply -InstallDir `"$InstallDir`" -LauncherId $LauncherId -EngineId $EngineId -PreviousVersion $current"
    Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList $arguments -WindowStyle Hidden -WorkingDirectory $stage
    $handedOff = $true
    exit 10
} catch {
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, $title)
    exit 1
} finally {
    if ($stage -and !$handedOff) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
}
