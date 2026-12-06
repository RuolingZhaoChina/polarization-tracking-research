# One explicitly authorized delegated-authentication and immutable-file test.
# No application permissions, device-code flow, token export or source deletion.
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$testRoot=$PSScriptRoot
$packageRoot=Split-Path -Parent $PSScriptRoot
$config=Get-Content -Raw -LiteralPath (Join-Path $packageRoot 'test_configuration.json') | ConvertFrom-Json
$module=Join-Path $packageRoot '.local/modules/Microsoft.Graph.Authentication/2.41.2/Microsoft.Graph.Authentication.psd1'
$script:sequence=0
function Save-Record([string]$Name,$Value){
 $path=Join-Path $testRoot $Name
 if(Test-Path -LiteralPath $path){throw "Refusing to overwrite test record: $Name"}
 $json=ConvertTo-Json -InputObject $Value -Depth 15
 $stream=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
 try{$bytes=[Text.Encoding]::UTF8.GetBytes($json);$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
}
function Event([string]$Phase,$Detail){
 $script:sequence++
 $name=('events/{0:D4}-{1}.json' -f $script:sequence,$Phase)
 $parent=Join-Path $testRoot 'events';if(-not(Test-Path -LiteralPath $parent)){[IO.Directory]::CreateDirectory($parent)|Out-Null}
 Save-Record $name ([ordered]@{phase=$Phase;utc=[DateTime]::UtcNow.ToString('o');detail=$Detail})
 Write-Host $Phase
}
function Assert-FreeSpace([long]$Incoming=0){
 foreach($driveLetter in @('C','D')){
  if(([IO.DriveInfo]::new($driveLetter+':\')).AvailableFreeSpace -lt (10001048576+$Incoming)){throw "10 GB storage guard: $driveLetter"}
 }
}
function Safe-Error([string]$Value){
 $v=[regex]::Replace($Value,'https?://\S+','[URL omitted]')
 $v=[regex]::Replace($v,'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+','[JWT omitted]')
 return $v
}
$previousWamOption=$null
$connected=$false;$stage='preflight';$source=$null;$client=$null
try{
 Assert-FreeSpace ([long]$config.artifact_bytes*2)
 if((Get-FileHash -LiteralPath $config.artifact_path -Algorithm SHA256).Hash -ine $config.artifact_sha256){throw 'Original artifact SHA-256 changed before test'}
 Import-Module $module -ErrorAction Stop
 $previousWamOption=(Get-MgGraphOption).DisableLoginByWAM
 Save-Record 'interactive_mode.json' @{mode='Default Microsoft interactive WAM broker on modern PowerShell';same_default_application=$true;previous_disable_wam=[bool]$previousWamOption;will_restore_option=$true;device_code_used=$false}
 Set-MgGraphOption -DisableLoginByWAM $false | Out-Null
 Event 'interactive_sign_in' ([ordered]@{requested_scope='Files.ReadWrite';host_version=[string]$PSVersionTable.PSVersion;tenant_id=$config.tenant_id;application='Microsoft Graph PowerShell default application; no ClientId supplied';account_selection='Standard interactive account picker; expected Northwestern tenant still enforced after sign-in';context_scope='Process';interactive_only=$true})
 Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;public static class GraphConsoleWindow{[DllImport("kernel32.dll")]public static extern IntPtr GetConsoleWindow();[DllImport("user32.dll")]public static extern bool IsWindowVisible(IntPtr h);}'
 $consoleHandle=[GraphConsoleWindow]::GetConsoleWindow()
 $visible=[GraphConsoleWindow]::IsWindowVisible($consoleHandle)
 Save-Record 'console_parent.json' @{handle=$consoleHandle.ToInt64();visible=$visible;session=[Diagnostics.Process]::GetCurrentProcess().SessionId;host='Explicit Windows Console Host';expected_tenant_after_signin=$config.tenant_id}
 if($consoleHandle -eq [IntPtr]::Zero -or -not $visible){throw 'Visible console parent unavailable; authentication not attempted'}
 $stage='interactive_authentication'
 Write-Host 'Sign in with your Northwestern account. Complete MFA yourself.'
 Write-Host 'If the page says Need admin approval, do not use an administrator account or request broader scopes.'
 Connect-MgGraph -Scopes @('Files.ReadWrite') -ContextScope Process -ClientTimeout 600 -NoWelcome -ErrorAction Stop
 $connected=$true
 $ctx=Get-MgContext
 if([string]$ctx.AuthType -ne 'Delegated'){throw 'Refusing non-delegated authentication'}
 if([string]$ctx.TenantId -ne [string]$config.tenant_id){throw 'Signed in to the wrong tenant; no file operation attempted'}
 if([string]$ctx.Account -notmatch '@(?:[a-z0-9-]+\.)*northwestern\.edu$'){throw 'Signed in to the wrong account; no file operation attempted'}
 $scopes=@($ctx.Scopes | ForEach-Object {$_ -replace '^https://graph.microsoft.com/',''})
 if($scopes -notcontains 'Files.ReadWrite'){throw 'Requested delegated Files.ReadWrite scope was not granted'}
 if(@($scopes | Where-Object {$_ -match '\.All$' -or $_ -eq '.default'}).Count -gt 0){throw 'Refusing broader all-directory/all-files permissions in this test context'}
 Save-Record 'authentication_result.json' ([ordered]@{status='AUTHENTICATED';auth_type=[string]$ctx.AuthType;account=[string]$ctx.Account;tenant_id=[string]$ctx.TenantId;application_name=[string]$ctx.AppName;actual_client_id=[string]$ctx.ClientId;scopes=$scopes;context_scope=[string]$ctx.ContextScope;module_version=[string](Get-Module Microsoft.Graph.Authentication).Version;token_exported=$false})
 Event 'authenticated' ([ordered]@{auth_type='Delegated';scope='Files.ReadWrite';client_id=[string]$ctx.ClientId})
 $stage='drive_and_folder_validation'
 $drive=Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/me/drive' -ErrorAction Stop
 if([string]$drive.driveType -ne 'business'){throw 'Expected Northwestern work/school OneDrive'}
 $parent=Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/me/drive/root:/FiO-Polarization-Research/Experiment-33' -ErrorAction Stop
 if(-not $parent.folder){throw 'Expected existing Experiment-33 folder'}
 $folderName='graph-transfer-validation-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
 $folderBody=@{name=$folderName;folder=@{};'@microsoft.graph.conflictBehavior'='fail'} | ConvertTo-Json -Depth 4
 $folder=Invoke-MgGraphRequest -Method POST -Uri ('https://graph.microsoft.com/v1.0/drives/'+$drive.id+'/items/'+$parent.id+'/children') -Body $folderBody -ContentType 'application/json' -ErrorAction Stop
 $remoteName=[IO.Path]::GetFileName($config.artifact_path)
 $sessionBody=@{item=@{name=$remoteName;'@microsoft.graph.conflictBehavior'='fail'}} | ConvertTo-Json -Depth 4
 $stage='create_resumable_upload_session'
 $session=Invoke-MgGraphRequest -Method POST -Uri ('https://graph.microsoft.com/v1.0/drives/'+$drive.id+'/items/'+$folder.id+':/'+[Uri]::EscapeDataString($remoteName)+':/createUploadSession') -Body $sessionBody -ContentType 'application/json' -ErrorAction Stop
 if(-not $session.uploadUrl){throw 'Upload session URL missing'}
 # Preauthenticated session URL remains in memory only. It is never printed.
 Add-Type -AssemblyName System.Net.Http
 $client=[Net.Http.HttpClient]::new();$client.Timeout=[TimeSpan]::FromMinutes(10)
 $source=[IO.File]::Open($config.artifact_path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 $total=[long]$source.Length;$offset=[long]0;$chunks=0;$chunkSize=5242880;$item=$null
 Event 'resumable_session_created' ([ordered]@{drive_id=$drive.id;remote_folder_id=$folder.id;remote_folder_name=$folderName;bytes=$total;chunk_bytes=$chunkSize;session_url_logged=$false})
 $stage='resumable_upload'
 while($offset -lt $total){
  Assert-FreeSpace
  $length=[int][Math]::Min([long]$chunkSize,$total-$offset);$buffer=New-Object byte[] $length
  $read=0;while($read -lt $length){$n=$source.Read($buffer,$read,$length-$read);if($n -le 0){throw 'Unexpected EOF in immutable source'};$read+=$n}
  $attempt=0
  while($true){
   $attempt++
   $request=[Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Put,[Uri]$session.uploadUrl)
   $request.Content=[Net.Http.ByteArrayContent]::new($buffer)
   $request.Content.Headers.ContentType=[Net.Http.Headers.MediaTypeHeaderValue]::new('application/octet-stream')
   $request.Content.Headers.ContentRange=[Net.Http.Headers.ContentRangeHeaderValue]::new($offset,($offset+$length-1),$total)
   $response=$null
   try{
    $response=$client.SendAsync($request).GetAwaiter().GetResult();$code=[int]$response.StatusCode
    $body=$response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    if($code -eq 429 -or $code -ge 500){
     if($attempt -ge 4){throw "Upload HTTP $code after bounded retries"}
     $delay=[Math]::Min(60,[Math]::Pow(2,$attempt))
     if($response.Headers.RetryAfter -and $response.Headers.RetryAfter.Delta){$delay=[Math]::Max($delay,$response.Headers.RetryAfter.Delta.TotalSeconds)}
     Event 'upload_backoff' @{http_status=$code;seconds=$delay;chunk=$chunks+1};Start-Sleep -Seconds ([int][Math]::Ceiling($delay));continue
    }
    if($code -notin @(200,201,202)){throw "Upload request failed with HTTP $code; all local copies retained"}
    $payload=$body | ConvertFrom-Json
    if($code -eq 202){
     $next=[string]@($payload.nextExpectedRanges)[0]
     if(-not $next -or [long]($next.Split('-')[0]) -ne $offset+$length){throw 'Unexpected server nextExpectedRanges; refusing to guess upload progress'}
    }else{$item=$payload}
    break
   }finally{if($response){$response.Dispose()};$request.Dispose()}
  }
  $offset+=$length;$chunks++
  Event 'upload_chunk_committed' ([ordered]@{chunk=$chunks;uploaded_bytes=$offset;total_bytes=$total;http_status=$code})
 }
 $source.Dispose();$source=$null
 if(-not $item.id -or [long]$item.size -ne $total){throw 'Final upload completion item ID or size missing'}
 Save-Record 'upload_completion.json' ([ordered]@{completed=$true;remote_item_id=$item.id;drive_id=$drive.id;folder_id=$folder.id;folder_name=$folderName;name=$item.name;size=[long]$item.size;etag=$item.eTag;chunks=$chunks;source_sha256=$config.artifact_sha256;local_original_retained=$true})
 $stage='independent_cloud_download'
 $readbackDir=Join-Path $testRoot '.local/readback';[IO.Directory]::CreateDirectory($readbackDir)|Out-Null
 $download=Join-Path $readbackDir $remoteName
 if(Test-Path -LiteralPath $download){throw 'Refusing to overwrite a retained readback'}
 # New API GET by committed remote item ID: no OneDrive sync-path readback.
 Invoke-MgGraphRequest -Method GET -Uri ('https://graph.microsoft.com/v1.0/drives/'+$drive.id+'/items/'+$item.id+'/content') -OutputFilePath $download -ErrorAction Stop
 $downloadHash=(Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash
 $originalHash=(Get-FileHash -LiteralPath $config.artifact_path -Algorithm SHA256).Hash
 if($downloadHash -ine $config.artifact_sha256 -or $originalHash -ine $config.artifact_sha256 -or (Get-Item -LiteralPath $download).Length -ne $total){throw 'Independent SHA-256/length verification failed; every local copy retained'}
 $remoteAfter=Invoke-MgGraphRequest -Method GET -Uri ('https://graph.microsoft.com/v1.0/drives/'+$drive.id+'/items/'+$item.id) -ErrorAction Stop
 if([string]$remoteAfter.eTag -ne [string]$item.eTag){throw 'Remote item version changed during verification'}
 Assert-FreeSpace
 Save-Record 'transfer_result.json' ([ordered]@{status='PASS';auth_type='Delegated';requested_scope='Files.ReadWrite';resumable_upload=$true;remote_item_id=$item.id;drive_id=$drive.id;remote_folder=$folderName;remote_filename=$remoteName;remote_size=$total;remote_etag=$item.eTag;chunks=$chunks;source_path=$config.artifact_path;source_sha256=$originalHash;independent_download_path=$download;independent_download_sha256=$downloadHash;hashes_identical=$true;all_local_copies_retained=$true;deletions_or_evictions=0;experiment_33_training_started=$false;protocol_modified=$false})
 Event 'PASS' @{remote_item_id=$item.id;sha256=$downloadHash;all_local_copies_retained=$true}
 Write-Host 'PASS: independent cloud SHA-256 matches the unchanged original. Training remains stopped.'
}catch{
 $failureRecord=$_
 $chain=@();$nested=$failureRecord.Exception
 while($null -ne $nested){
  $entry=[ordered]@{type=$nested.GetType().FullName;message=(Safe-Error $nested.Message)}
  foreach($field in @('ErrorCode','StatusCode','CorrelationId')){if($nested.PSObject.Properties.Name -contains $field){$entry[$field]=[string]$nested.$field}}
  $chain+=$entry;$nested=$nested.InnerException
 }
 Save-Record 'authentication_error_chain.json' @{stage=$stage;exceptions=$chain;fully_qualified_error_id=$failureRecord.FullyQualifiedErrorId;error_details=(Safe-Error ([string]$failureRecord.ErrorDetails.Message));tokens_recorded=$false}
 $safe=Safe-Error (($chain | ForEach-Object {$_.message}) -join ' | ')
 $codes=@([regex]::Matches($safe,'AADSTS\d+') | ForEach-Object {$_.Value} | Select-Object -Unique)
 $kind=if($stage -eq 'interactive_authentication' -and $safe -match '(?i)admin.{0,30}(approval|consent)|administrator.{0,40}(approval|consent)|AADSTS90094|AADSTS90093'){'ADMIN_APPROVAL_REQUIRED'}else{'STOPPED'}
 Save-Record 'failure.json' ([ordered]@{status=$kind;stage=$stage;exception_type=$failureRecord.Exception.GetType().FullName;message=$safe;aadsts_codes=$codes;requested_scope='Files.ReadWrite';requested_tenant=$config.tenant_id;default_microsoft_application=$true;client_id_overridden=$false;all_local_copies_retained=$true;experiment_33_training_started=$false;automatic_retry=$false})
 Write-Host $kind
 Write-Host $safe
 exit 1
}finally{
 if($source){$source.Dispose()};if($client){$client.Dispose()}
 if($connected){Disconnect-MgGraph -ErrorAction SilentlyContinue | Out-Null}
 if($null -ne $previousWamOption){Set-MgGraphOption -DisableLoginByWAM ([bool]$previousWamOption) | Out-Null}
}
