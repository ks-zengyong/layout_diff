# export_ms_pdf.ps1 — 使用 Microsoft Word COM 自动化无头导出 PDF
#
# 用法: powershell -File export_ms_pdf.ps1 -InputPath "C:\test\sample.docx" -OutputPath "C:\test\baseline_ms.pdf"
#
# 前置条件: Microsoft Word 2019+ 已安装

param(
    [Parameter(Mandatory=$true)]
    [string]$InputPath,

    [Parameter(Mandatory=$true)]
    [string]$OutputPath
)

# 确保路径为绝对路径
$InputPath = (Resolve-Path $InputPath).Path
$OutputDir = Split-Path $OutputPath -Parent
if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false

try {
    $doc = $word.Documents.Open($InputPath)
    # 17 = wdExportFormatPDF
    $doc.ExportAsFixedFormat($OutputPath, 17, $false)
    $doc.Close()
    Write-Host "Baseline PDF saved to: $OutputPath"
} catch {
    Write-Error "Export failed: $_"
    throw
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
