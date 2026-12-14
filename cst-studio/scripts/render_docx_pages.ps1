param([string]$Docx, [string]$OutDir, [switch]$Clean)
# render_docx_pages.ps1 - see a .docx exactly as Word lays it out: every page -> PNG (page EMF from Word, drawn with System.Drawing).
# No LibreOffice/pdftoppm needed. Works on a COPY in OutDir, opens it read-only in a PRIVATE hidden Word instance, and stops only
# the Word process it started itself (Word windows it did not open are never touched).
# usage: powershell -NoProfile -ExecutionPolicy Bypass -File render_docx_pages.ps1 -Docx C:\path\report.docx -OutDir C:\tmp\pages [-Clean]
# OutDir should be a scratch folder. Existing page*.png there are deleted only with -Clean; without it the script refuses.
if (-not $Docx -or -not (Test-Path -LiteralPath $Docx -PathType Leaf)) { Write-Error "usage: -Docx <existing .docx> -OutDir <folder> [-Clean]"; exit 1 }
if (-not $OutDir) { Write-Error "usage: -Docx <existing .docx> -OutDir <folder> [-Clean]"; exit 1 }
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force $OutDir | Out-Null
$old = @(Get-ChildItem "$OutDir\page*.png" -ErrorAction SilentlyContinue)
if ($old.Count -gt 0) {
  if (-not $Clean) { Write-Error "$OutDir already holds $($old.Count) page*.png; pass -Clean to replace them or choose an empty folder"; exit 1 }
  $old | Remove-Item -Force -Confirm:$false
}
$copy = Join-Path $OutDir 'render_copy.docx'
Copy-Item $Docx $copy -Force
$before = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
$mine = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id } | Where-Object { $before -notcontains $_ })
try {
  $d = $w.Documents.Open($copy, $false, $true)
  $d.ActiveWindow.View.Type = 3
  $pages = $d.ActiveWindow.Panes.Item(1).Pages
  "pages: $($pages.Count)  inline shapes: $($d.InlineShapes.Count)"
  for ($i = 1; $i -le $pages.Count; $i++) {
    $bits = [byte[]]$pages.Item($i).EnhMetaFileBits
    $ms = New-Object System.IO.MemoryStream(,$bits)
    $mf = New-Object System.Drawing.Imaging.Metafile($ms)
    $W = 1240; $H = [int](1240 * 297 / 210)
    $bmp = New-Object System.Drawing.Bitmap($W, $H)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::White)
    $g.SmoothingMode = 'HighQuality'; $g.InterpolationMode = 'HighQualityBicubic'; $g.TextRenderingHint = 'AntiAliasGridFit'
    $g.DrawImage($mf, 0, 0, $W, $H)
    $bmp.Save(("$OutDir\page{0:D2}.png" -f $i), [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose(); $mf.Dispose(); $ms.Dispose()
  }
  $d.Close([ref]0)
} finally {
  # $w.Quit(0) fails in PowerShell 5.1 (needs [ref]); stop only the Word process this script started
  foreach ($id in $mine) { Stop-Process -Id $id -Force -Confirm:$false -ErrorAction SilentlyContinue }
}
