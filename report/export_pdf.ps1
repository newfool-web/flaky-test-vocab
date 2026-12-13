# Convert the generated PPTX to PDF with Microsoft PowerPoint (Windows).
# Usage:  pwsh report/export_pdf.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$pptx = Join-Path $here "Flaky_Tests_EndTerm_G40.pptx"
$pdf  = Join-Path $here "Flaky_Tests_EndTerm_G40.pdf"
$app = New-Object -ComObject PowerPoint.Application
try {
    $deck = $app.Presentations.Open($pptx, $true, $false, $false)  # read-only, no window
    $deck.SaveAs($pdf, 32)                                          # 32 = ppSaveAsPDF
    $deck.Close()
    Write-Output "saved $pdf"
} finally {
    $app.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
