# export_pdf.ps1 - tlaci interaktivnu obhajobu do PDF (offline, headless Edge/Chrome).
# Pouzitie:  powershell -ExecutionPolicy Bypass -File .\export_pdf.ps1
# Vystup:    VMM_interaktivna_obhajoba.pdf (1 snimka = 1 strana, A4 na sirku, odpovede odhalene)
# POZOR: subor je zamerne cisto ASCII – Windows PowerShell 5.1 ne-cita UTF-8 bez BOM spolahlavo.

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$html = Join-Path $here "VMM_interaktivna_obhajoba.html"
$pdf  = Join-Path $here "VMM_interaktivna_obhajoba.pdf"

if (-not (Test-Path $html)) { throw "Chyba $html - spust najprv python build_interactive.py" }
if (Test-Path $pdf) { Remove-Item $pdf -Force }

# najdi skutocny browser
$candidates = @(
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Google\Chrome\Application\chrome.exe",
    "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
)
$browser = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $browser) { throw "Nenasiel som Edge ani Chrome (skusal som: $($candidates -join '; '))" }
Write-Host "Pouzivam browser: $browser"

# file:// URL s ?print=1 - vetva CSS/JS odhalia vsetky odpovede aj pred tlacou
$url = ([System.Uri]$html).AbsoluteUri + "?print=1"
Write-Host "Tlacim: $url"

$switches = @(
    "--headless",
    "--disable-gpu",
    "--no-pdf-header-footer",
    "--virtual-time-budget=15000",
    "--run-all-compositor-stages-before-draw",
    "--force-color-profile=srgb",
    "--print-to-pdf=$pdf",
    $url
)
$p = Start-Process -FilePath $browser -ArgumentList $switches -Wait -PassThru
Write-Host "Browser vratil navratovy kod $($p.ExitCode)"

if (-not (Test-Path $pdf)) { throw "PDF nevzniklo - skus druhy browser alebo bez ?print=1" }
$size = (Get-Item $pdf).Length
Write-Host ("PDF: {0} ({1:N0} bajtov)" -f $pdf, $size)
