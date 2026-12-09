$ErrorActionPreference = 'Stop'
$app = $env:EAF_PACKAGE_ROOT
$env:LOCALAPPDATA = (New-Item -ItemType Directory -Force outputs/clean-acceptance/launcher-profile).FullName
$launcher = Start-Process -FilePath (Join-Path $app 'Dauch EAF Graph Viewer.exe') -WorkingDirectory $app -WindowStyle Hidden -PassThru
$engine = $null
try {
  $deadline = (Get-Date).AddSeconds(45)
  do {
    $engine = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($launcher.Id)" |
      Where-Object ExecutablePath -eq $env:EAF_HISTORY_ENGINE
    if ($engine) {
      $listener = Get-NetTCPConnection -State Listen -OwningProcess $engine.ProcessId -ErrorAction SilentlyContinue |
        Where-Object LocalAddress -eq '127.0.0.1'
      if ($listener) { break }
    }
    if ($launcher.HasExited) { throw 'Launcher exited before the engine listened' }
    Start-Sleep -Milliseconds 500
  } until ((Get-Date) -ge $deadline)
  if (!$listener) { throw 'Bundled engine did not start from the Windows launcher' }
  'PASS: the official package launcher started the matching engine.'
} finally {
  if (!$launcher.HasExited) {
    if (!$launcher.CloseMainWindow() -or !$launcher.WaitForExit(4000)) {
      if ($engine) { Stop-Process -Id $engine.ProcessId -ErrorAction SilentlyContinue }
      Stop-Process -InputObject $launcher -ErrorAction SilentlyContinue
    }
  }
}
