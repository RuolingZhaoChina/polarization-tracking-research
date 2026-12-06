param(
 [Parameter(Mandatory=$true)][string]$CachePath,
 [Parameter(Mandatory=$true)][string]$ReportPath
)
$ErrorActionPreference='Stop'
$inventory=Join-Path $PSScriptRoot 'SHA256_MANIFEST.csv'
$expectedManifestHash='ABB61B44912E38160190F0C46021AAC8CC75F5EB4657EA9171F693E53B49EBD3'
if((Get-FileHash -LiteralPath $inventory -Algorithm SHA256).Hash -ne $expectedManifestHash){throw 'Manifest hash mismatch'}
if(Test-Path -LiteralPath $ReportPath){throw 'Refusing to overwrite an existing verification report'}
$root=(Resolve-Path -LiteralPath $CachePath).Path
$directory=Get-Item -LiteralPath $root
if(-not $directory.PSIsContainer -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Regular cache directory required'}
$rows=@(Import-Csv -LiteralPath $inventory)
if($rows.Count -ne 333){throw 'Expected 333 manifest entries'}
$failures=New-Object System.Collections.Generic.List[object]
$verified=0
[long]$bytes=0
foreach($row in $rows){
 if([IO.Path]::GetFileName($row.relative_path) -ne $row.relative_path){throw 'Unsafe manifest filename'}
 $p=Join-Path $root $row.relative_path
 if(-not (Test-Path -LiteralPath $p -PathType Leaf)){$failures.Add(@{file=$row.relative_path;error='missing'});continue}
 $f=Get-Item -LiteralPath $p
 if(($f.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $f.Length -ne [long]$row.bytes){$failures.Add(@{file=$row.relative_path;error='size or file type mismatch'});continue}
 $hash=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash
 if($hash -ne $row.sha256){$failures.Add(@{file=$row.relative_path;error='SHA256 mismatch';actual=$hash});continue}
 $verified++;$bytes+=$f.Length
}
$extras=@(Get-ChildItem -LiteralPath $root -Force|Where-Object {$_.Name -notin $rows.relative_path}|Select-Object -ExpandProperty Name)
$result=[ordered]@{passed=($verified -eq 333 -and $failures.Count -eq 0 -and $extras.Count -eq 0);cache_path=$root;verified_files=$verified;verified_bytes=$bytes;failures=@($failures.ToArray());unexpected_entries=$extras;time=(Get-Date -Format o);files_deleted=$false}
$result|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $ReportPath -Encoding UTF8
$result|ConvertTo-Json -Depth 6
if(-not $result.passed){throw 'Restoration verification failed; keep training paused and preserve all files'}
