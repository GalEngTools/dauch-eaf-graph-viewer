param(
    [Parameter(Mandatory)]
    [ValidatePattern('\A(?:0|[1-9][0-9]{0,9})\.(?:0|[1-9][0-9]{0,9})\.(?:0|[1-9][0-9]{0,9})\z')]
    [string]$ReleaseVersion
)

$ErrorActionPreference = 'Stop'
if (-not [Version]::TryParse($ReleaseVersion, [ref]$null)) {
    throw 'Version components must fit in a Windows version number.'
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Create .venv and install requirements-graph.txt before building.'
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $generatedOnly = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('eaf-release-tests-' + [Guid]::NewGuid()))
    $previousFixtureFolder = $env:EAF_RPH_DIR
    try {
        $env:EAF_RPH_DIR = $generatedOnly.FullName
        & $python -m unittest test_viewer -v
        if ($LASTEXITCODE -ne 0) { throw 'Python tests failed.' }
    } finally {
        $env:EAF_RPH_DIR = $previousFixtureFolder
        Remove-Item -LiteralPath $generatedOnly.FullName
    }
    node test_cursor_tools.cjs
    if ($LASTEXITCODE -ne 0) { throw 'Node cursor tests failed.' }

    .\build_graph_viewer.ps1 -ReleaseVersion $ReleaseVersion
    & $python package_graph_viewer.py
    if ($LASTEXITCODE -ne 0) { throw 'Windows and source packaging failed.' }
    & $python verify_windows_release.py $ReleaseVersion
    if ($LASTEXITCODE -ne 0) { throw 'Packaged engine smoke check failed.' }

    $files = 'Dauch_EAF_Graph_Viewer_Windows.zip', 'Dauch_EAF_Graph_Viewer_Source.zip'
    $checksums = foreach ($file in $files) {
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() + '  ' + $file
    }
    Set-Content -LiteralPath SHA256SUMS.txt -Value $checksums -Encoding Ascii
} finally {
    Pop-Location
}
