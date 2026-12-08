<#
  Export formálnej prezentácie: PPTX -> PDF a PPTX -> PNG (jednotlivé snímky).

  PDF je výstup pre odovzdanie, PNG snímky slúžia na vizuálnu kontrolu rozloženia
  (text nepretečie, graf a bočný panel sa neprekrývajú). Oboje ide cez
  inštalovanú aplikáciu PowerPoint – jediná cesta, ktorá drží fonty a tabuľky
  rovnako ako PowerPoint samotný.

  Spustenie:
      powershell -ExecutionPolicy Bypass -File src/export_formal_pdf.ps1
      powershell -ExecutionPolicy Bypass -File src/export_formal_pdf.ps1 -Mode png
      powershell -ExecutionPolicy Bypass -File src/export_formal_pdf.ps1 -Mode all -SlideWidthPx 1400

  -Mode png   : len PNG (rýchlejšie, bez PDF)
  -Mode pdf   : len PDF (výchozie)
  -Mode all   : PDF aj PNG

  PNG sa ukladajú do presentations/formal/_render/ a sú v .gitignore
  (pozri *_render/) – sú to kontrolné výstupy, nie zdroj.
#>

[CmdletBinding()]
param(
    [ValidateSet('pdf', 'png', 'all')] [string] $Mode = 'pdf',
    [string] $Pptx = '',
    [int] $SlideWidthPx = 1600
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Pptx) { $Pptx = Join-Path $root 'presentations\formal\VMM_obhajoba_formalna.pptx' }
$dir = Split-Path -Parent $Pptx
$base = [IO.Path]::GetFileNameWithoutExtension($Pptx)
$pdf = Join-Path $dir ($base + '.pdf')
$render = Join-Path $dir '_render'

if (-not (Test-Path $Pptx)) { throw "chýba $Pptx – spusti src/build_presentation_formal.py" }

Write-Host "Otváram PowerPoint: $Pptx"
$app = New-Object -ComObject PowerPoint.Application
try {
    # Open(FileName, ReadOnly, Untitled, WithWindow)
    $pres = $app.Presentations.Open($Pptx, $true, $false, $false)

    if ($Mode -eq 'pdf' -or $Mode -eq 'all') {
        if (Test-Path $pdf) { Remove-Item $pdf -Force }
        $pres.SaveAs($pdf, 32)          # 32 = ppSaveAsPDF
        Write-Host "PDF uložené: $pdf"
    }

    if ($Mode -eq 'png' -or $Mode -eq 'all') {
        if (Test-Path $render) { Remove-Item $render -Recurse -Force }
        New-Item -ItemType Directory -Path $render | Out-Null
        $w0 = [double]$pres.PageSetup.SlideWidth      # body (pointy), nie EMU
        $h0 = [double]$pres.PageSetup.SlideHeight
        if ($w0 -le 0) { throw "PowerPoint nevrátil rozmery snímky" }
        $h = [int]($SlideWidthPx * $h0 / $w0)
        $i = 1
        foreach ($slide in $pres.Slides) {
            $out = Join-Path $render ('slide_{0:d2}.png' -f $i)
            $slide.Export($out, 'PNG', $SlideWidthPx, $h)
            $i++
        }
        Write-Host "PNG snímkou: $($i - 1) -> $render ($SlideWidthPx x $h px)"
    }

    $slides = $pres.Slides.Count
    $pres.Close()
    Write-Host "snímek v prezentácii: $slides"
}
finally {
    $app.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
