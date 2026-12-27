# Lance Quantum Nexus V3 (developpement) sur le port 8772, sans toucher a la V2 (8771).
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$v2=Join-Path (Split-Path $PSScriptRoot -Parent) 'quantum-nexus-v2'
if(!(Test-Path 'node_modules\three\build\three.module.js')){
  if(!(Test-Path (Join-Path $v2 'node_modules\three'))){throw 'node_modules introuvable : lancer npm install dans ce dossier'}
  Copy-Item (Join-Path $v2 'node_modules') -Destination $PSScriptRoot -Recurse -Force
}
$env:NEXUS_PORT='8772'
$url='http://127.0.0.1:8772/'
function Ready {try {return ((Invoke-WebRequest -UseBasicParsing ($url+'api/health') -TimeoutSec 2).StatusCode -eq 200)} catch {return $false}}
if(!(Ready)){
  if(Get-NetTCPConnection -LocalPort 8772 -State Listen -ErrorAction SilentlyContinue){throw 'Port 8772 deja occupe'}
  $py=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
  if(!(Test-Path $py)){$py='python'}
  Start-Process -FilePath $py -ArgumentList 'backend\server.py' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardError 'v3-error.log' -RedirectStandardOutput 'v3-output.log'
  for($i=0;$i -lt 40 -and !(Ready);$i++){Start-Sleep -Seconds 1}
}
if(!(Ready)){throw 'Quantum Nexus V3 ne repond pas : lire v3-error.log'}
Start-Process ($url+'cockpit')
