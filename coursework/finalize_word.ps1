param([string]$DocumentPath = (Join-Path $PSScriptRoot 'Курсовая_работа_Тема_38_ВолгГТУ_2026.docx'))
$ErrorActionPreference = 'Stop'
$DocumentPath = (Resolve-Path -LiteralPath $DocumentPath).Path
$pdfPath = [System.IO.Path]::ChangeExtension($DocumentPath, '.pdf')
$reviewFolder = if ([IO.Path]::GetFileNameWithoutExtension($DocumentPath).EndsWith('_FINAL')) { '_review_final' } else { '_review' }
$reviewPath = Join-Path $PSScriptRoot $reviewFolder
$wordWorkingFile = Join-Path ([System.IO.Path]::GetTempPath()) ('codex_coursework_' + [guid]::NewGuid().ToString('N') + '.docx')
Copy-Item -LiteralPath $DocumentPath -Destination $wordWorkingFile
$wordForCoursework = New-Object -ComObject Word.Application
$wordForCoursework.Visible = $false
$wordForCoursework.DisplayAlerts = 0
$courseworkDocument = $null
try {
    $courseworkDocument = $wordForCoursework.Documents.Open($wordWorkingFile, $false, $false, $false)
    if ($courseworkDocument.ReadOnly) { throw 'Generated working document opened read-only' }
    $courseworkDocument.Content.LanguageID = 1049
    for ($pass = 0; $pass -lt 3; $pass++) {
        $courseworkDocument.Repaginate()
        $null = $courseworkDocument.Fields.Update()
        foreach ($toc in $courseworkDocument.TablesOfContents) { $toc.Update() }
    }
    foreach ($section in $courseworkDocument.Sections) {
        foreach ($footer in $section.Footers) { $null = $footer.Range.Fields.Update() }
    }
    $tocWidth = $courseworkDocument.PageSetup.PageWidth - $courseworkDocument.PageSetup.LeftMargin - $courseworkDocument.PageSetup.RightMargin
    foreach ($tocLevel in @(1, 2)) {
        $tocStyle = $courseworkDocument.Styles.Item((-19 - $tocLevel))
        $tocStyle.Font.Name = 'Times New Roman'
        $tocStyle.Font.Size = 12
        $tocStyle.ParagraphFormat.Alignment = 0
        $tocStyle.ParagraphFormat.FirstLineIndent = 0
        $tocStyle.ParagraphFormat.LeftIndent = (($tocLevel - 1) * 12)
        $tocStyle.ParagraphFormat.RightIndent = 14
        $tocStyle.ParagraphFormat.LineSpacingRule = 0
        $tocStyle.ParagraphFormat.SpaceAfter = 0
        $tocStyle.ParagraphFormat.TabStops.ClearAll()
        $null = $tocStyle.ParagraphFormat.TabStops.Add($tocWidth, 2, 1)
    }
    foreach ($toc in $courseworkDocument.TablesOfContents) {
        $toc.Range.Font.Name = 'Times New Roman'
        $toc.Range.Font.Size = 12
        $toc.Range.ParagraphFormat.Alignment = 0
        $toc.Range.ParagraphFormat.FirstLineIndent = 0
        $toc.Range.ParagraphFormat.RightIndent = 14
        $toc.Range.ParagraphFormat.LineSpacingRule = 0
        $toc.Range.ParagraphFormat.SpaceAfter = 0
        $toc.Range.ParagraphFormat.TabStops.ClearAll()
        $null = $toc.Range.ParagraphFormat.TabStops.Add($tocWidth, 2, 1)
    }
    for ($pass = 0; $pass -lt 2; $pass++) {
        $courseworkDocument.Repaginate()
        foreach ($toc in $courseworkDocument.TablesOfContents) { $toc.UpdatePageNumbers() }
    }
    $courseworkDocument.Repaginate()
    $courseworkDocument.Save()
    $courseworkDocument.ExportAsFixedFormat($pdfPath, 17)
    $headings = @()
    $tocEnd = $courseworkDocument.TablesOfContents.Item(1).Range.End
    foreach ($paragraph in $courseworkDocument.Paragraphs) {
        if ($paragraph.OutlineLevel -le 2 -and $paragraph.Range.Start -gt $tocEnd) {
            $headings += [ordered]@{
                level = [int]$paragraph.OutlineLevel
                number = [string]$paragraph.Range.ListFormat.ListString
                title = $paragraph.Range.Text.Trim()
                page = [int]$paragraph.Range.Information(3)
            }
        }
    }
    $spellings = @()
    $spellingCount = [int]$courseworkDocument.SpellingErrors.Count
    $statistics = [ordered]@{
        word_version = $wordForCoursework.Version
        pages = [int]$courseworkDocument.ComputeStatistics(2)
        words = [int]$courseworkDocument.ComputeStatistics(0)
        toc_count = [int]$courseworkDocument.TablesOfContents.Count
        tables = [int]$courseworkDocument.Tables.Count
        inline_images = [int]$courseworkDocument.InlineShapes.Count
        equations = [int]$courseworkDocument.OMaths.Count
        fields = [int]$courseworkDocument.Fields.Count
        spelling_items = @($spellings | Sort-Object -Unique)
        spelling_flags = $spellingCount
        spelling_sample_limit = 0
        grammar_flags = [int]$courseworkDocument.GrammaticalErrors.Count
        headings = $headings
        toc_text = $courseworkDocument.TablesOfContents.Item(1).Range.Text
        page_setup = [ordered]@{
            width_pt = $courseworkDocument.PageSetup.PageWidth
            height_pt = $courseworkDocument.PageSetup.PageHeight
            left_pt = $courseworkDocument.PageSetup.LeftMargin
            right_pt = $courseworkDocument.PageSetup.RightMargin
            top_pt = $courseworkDocument.PageSetup.TopMargin
            bottom_pt = $courseworkDocument.PageSetup.BottomMargin
        }
    }
    $statistics | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $reviewPath 'word_statistics.json') -Encoding utf8
    Write-Output "Pages: $($statistics.pages); headings: $($headings.Count); tables: $($statistics.tables); images: $($statistics.inline_images); equations: $($statistics.equations)"
    Write-Output $pdfPath
} finally {
    if ($null -ne $courseworkDocument) { $courseworkDocument.Close(0) }
    $wordForCoursework.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($wordForCoursework) | Out-Null
}
Copy-Item -LiteralPath $wordWorkingFile -Destination $DocumentPath -Force
