# Exports each page of architecture.drawio to a PNG next to it, using headless Edge
# and the public diagrams.net viewer script (the diagram itself never leaves this machine).
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File architecture/export-png.ps1
$ErrorActionPreference = 'Stop'
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$src  = Join-Path $PSScriptRoot 'architecture.drawio'
$xml  = [IO.File]::ReadAllText($src, [Text.Encoding]::UTF8)   # plain string (Get-Content adds properties ConvertTo-Json would serialize)
$doc  = [xml]$xml
$names = @('01-overview', '02-order-to-riders', '03-delivery-to-customer', '04-failures-and-deploy')
$tmp = Join-Path $env:TEMP 'onward-drawio-export'
New-Item -ItemType Directory -Force $tmp | Out-Null

$i = 0
foreach ($d in $doc.mxfile.diagram) {
  $m = $d.mxGraphModel
  $w = [int]$m.pageWidth; $h = [int]$m.pageHeight
  $cfg = '{"page":' + $i + ',"border":10,"xml":' + ($xml | ConvertTo-Json -Compress) + '}'
  $attr = [System.Security.SecurityElement]::Escape($cfg)
  $html = @"
<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#fff}</style></head>
<body><div class="mxgraph" data-mxgraph="$attr"></div>
<script src="https://viewer.diagrams.net/js/viewer-static.min.js"></script></body></html>
"@
  $page = Join-Path $tmp "page$i.html"
  [IO.File]::WriteAllText($page, $html, (New-Object Text.UTF8Encoding $false))
  $png = Join-Path $PSScriptRoot ($names[$i] + '.png')
  if (Test-Path $png) { Remove-Item $png }
  $args = @('--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', "--user-data-dir=`"$tmp\profile`"",
            '--force-device-scale-factor=2', "--window-size=$w,$h", '--virtual-time-budget=15000',
            "--screenshot=`"$png`"", "`"file:///$($page -replace '\\','/')`"")
  Start-Process -FilePath $edge -ArgumentList $args -Wait -WindowStyle Hidden -RedirectStandardError (Join-Path $tmp 'edge.log')
  if (-not (Test-Path $png)) { throw "export failed for page $i" }
  "{0,-28} {1}x{2}" -f ($names[$i] + '.png'), $w, $h
  $i++
}
Remove-Item $tmp -Recurse -Force
