param([ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+$')][string]$ReleaseVersion)

# Build the Windows launcher and bundled local engine. Run from the project folder.
$ErrorActionPreference = 'Stop'
$projectFolder = $PSScriptRoot
$pythonExe = Join-Path $projectFolder '.venv\Scripts\python.exe'
$outputFolder = Join-Path $projectFolder 'release\graph-final'
$appFolder = Join-Path $outputFolder 'Dauch EAF Graph Viewer'
$pageFile = Join-Path $projectFolder 'viewer.html'
$cursorFile = Join-Path $projectFolder 'cursor_tools.js'
New-Item -ItemType Directory -Force -Path $appFolder | Out-Null
# PyInstaller replaces its onedir output on rebuilds, so write directly to the package's engine directory.
& $pythonExe -m PyInstaller --noconfirm --onedir --name engine --distpath $appFolder --workpath (Join-Path $projectFolder 'build\graph') --specpath (Join-Path $projectFolder 'build') --add-data "$pageFile;." --add-data "$cursorFile;." --collect-data plotly --exclude-module matplotlib --exclude-module scipy --exclude-module statsmodels --exclude-module IPython --exclude-module tkinter --exclude-module pymssql --exclude-module pyarrow --exclude-module nbformat (Join-Path $projectFolder 'graph_viewer.py')
if ($LASTEXITCODE -ne 0) { throw 'Engine build failed.' }
Rename-Item -LiteralPath (Join-Path $appFolder 'engine\engine.exe') -NewName 'EAFGraphEngine.exe'
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe "/out:$appFolder\Dauch EAF Graph Viewer.exe" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll (Join-Path $projectFolder 'EAFGraphViewer.cs')
if ($LASTEXITCODE -ne 0) { throw 'Launcher build failed.' }
Copy-Item -LiteralPath (Join-Path $projectFolder 'GRAPH VIEWER - START HERE.txt') -Destination (Join-Path $appFolder 'START HERE.txt') -Force
Copy-Item -LiteralPath (Join-Path $projectFolder 'Update-GraphViewer.ps1') -Destination $appFolder -Force
$versionFile = Join-Path $appFolder 'VERSION.txt'
if ($ReleaseVersion) {
    Set-Content -LiteralPath $versionFile -Value $ReleaseVersion -Encoding Ascii
} elseif (Test-Path -LiteralPath $versionFile) {
    Remove-Item -LiteralPath $versionFile
}
Write-Output "Built: $appFolder"
