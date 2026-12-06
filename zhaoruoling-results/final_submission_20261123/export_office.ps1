$ErrorActionPreference='Stop'
$base=Split-Path -Parent $MyInvocation.MyCommand.Path
if(Get-Process -Name WINWORD,POWERPNT -ErrorAction SilentlyContinue){throw 'An Office application is already active; do not interfere with its documents.'}
$results=@();$word=$null;$presentation=$null;$power=$null
try {
 $word=New-Object -ComObject Word.Application
 $word.Visible=$false;$word.DisplayAlerts=0;$word.AutomationSecurity=3
 foreach($file in Get-ChildItem -LiteralPath $base -Filter '*.docx' -File|Sort-Object Name){
  $document=$null
  try {
   $document=$word.Documents.Open($file.FullName,$false,$false,$false)
   $document.Fields.Update()|Out-Null
   $document.Repaginate()
   $pages=$document.ComputeStatistics(2)
   $pdf=Join-Path $base ($file.BaseName+'.pdf')
   if(Test-Path -LiteralPath $pdf){throw ('PDF already exists: '+$pdf)}
   $document.ExportAsFixedFormat($pdf,17)
   $document.Save()
   $results+=@{file=$file.Name;pdf=[IO.Path]::GetFileName($pdf);pages=$pages;office='Microsoft Word';application_version=$word.Version}
   Write-Output ('Exported '+$file.Name+' ('+$pages+' pages)')
  } finally {if($document){$document.Close(0);[Runtime.InteropServices.Marshal]::FinalReleaseComObject($document)|Out-Null}}
 }
} finally {if($word){if($word.Documents.Count -eq 0){$word.Quit()};[Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)|Out-Null}}
try {
 $power=New-Object -ComObject PowerPoint.Application
 $deck=Join-Path $base '02_Professor_Presentation.pptx'
 $presentation=$power.Presentations.Open($deck,$true,$false,$false)
 $pdf=Join-Path $base '02_Professor_Presentation.pdf'
 if(Test-Path -LiteralPath $pdf){throw 'Presentation PDF already exists'}
 $presentation.ExportAsFixedFormat($pdf,2)
 $preview=Join-Path $base 'review/slide_previews'
 New-Item -ItemType Directory -Path $preview|Out-Null
 $overflow=@()
 for($i=1;$i -le $presentation.Slides.Count;$i++){
  $slide=$presentation.Slides.Item($i)
  $slide.Export((Join-Path $preview ('slide_'+$i.ToString('00')+'.png')),'PNG',1600,900)
  foreach($shape in $slide.Shapes){
   if($shape.HasTextFrame -eq -1 -and $shape.TextFrame2.HasText -eq -1){
    $actual=$shape.TextFrame2.TextRange.BoundHeight
    $available=$shape.Height-$shape.TextFrame2.MarginTop-$shape.TextFrame2.MarginBottom
    if($actual -gt $available+2){$overflow+=@{slide=$i;shape=$shape.Name;text=$shape.TextFrame2.TextRange.Text;bound_height_points=$actual;available_height_points=$available}}
   }
  }
 }
 $results+=@{file='02_Professor_Presentation.pptx';pdf='02_Professor_Presentation.pdf';slides=$presentation.Slides.Count;office='Microsoft PowerPoint';application_version=$power.Version}
 @{exports=$results;text_overflows=$overflow}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath (Join-Path $base 'review/OFFICE_EXPORT_REVIEW.json') -Encoding UTF8
 Write-Output ('Presentation exported; text-overflow findings: '+$overflow.Count)
} finally {
 if($presentation){$presentation.Close();[Runtime.InteropServices.Marshal]::FinalReleaseComObject($presentation)|Out-Null}
 if($power){if($power.Presentations.Count -eq 0){$power.Quit()};[Runtime.InteropServices.Marshal]::FinalReleaseComObject($power)|Out-Null}
}
