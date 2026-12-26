$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$os=Get-CimInstance Win32_OperatingSystem
$ram=[math]::Round($os.TotalVisibleMemorySize/1024)
$system=$os.Caption -replace '^Microsoft ',''
$cpuname=((Get-CimInstance Win32_Processor -EA 0|select -First 1).Name -replace '\(R\)|\(TM\)','' -replace '\s+',' ').Trim()
$gpuname=((Get-CimInstance Win32_VideoController -EA 0|?{$_.Name -and $_.Name -notmatch 'Virtual|Idd|AskLink|Oray|GameViewer|Parsec|ToDesk|Basic'}|sort AdapterRAM -Desc|select -First 1).Name -replace '\(R\)|\(TM\)','' -replace '\s+',' ').Trim()
$gpu=Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Video\*\0000' -ErrorAction SilentlyContinue | Where-Object {$_.DriverDesc -like '*Radeon*'} | Select-Object -First 1
$vram=$gpu.'HardwareInformation.qwMemorySize'
$physical=@(Get-NetAdapter -Physical -ErrorAction SilentlyContinue | ForEach-Object {$_.InterfaceGuid.ToString().Trim('{}')})
$thermal=$false
if($gpu -and (Test-Path C:\Windows\System32\atiadlxx.dll)){
 try{
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class RadeonTemp {
 const string Dll=@"C:\Windows\System32\atiadlxx.dll";
 struct Temp {public int size,value;}
 delegate IntPtr Alloc(int n);
 static Alloc alloc = Marshal.AllocHGlobal;
 [DllImport(Dll)] static extern int ADL_Main_Control_Create(Alloc a,int connected);
 [DllImport(Dll)] static extern int ADL_Overdrive5_Temperature_Get(int adapter,int sensor,ref Temp size);
 static bool ready = ADL_Main_Control_Create(alloc,1)==0;
 public static int? Read(){
   if(!ready)return null;
   Temp t=new Temp();t.size=8;
   if(ADL_Overdrive5_Temperature_Get(0,0,ref t)==0 && t.value>0 && t.value<150000)return t.value/1000;
   return null;
 }
}
'@
 $thermal=$true
 }catch{}
}
$prev=@{}
function pct([double]$v){[math]::Round([math]::Min(100.0,[math]::Max(0.0,$v)),1)}
function ReadStats {
 $next=@{}
 $cores=@()
 $disks=@{}
 foreach($c in (Get-CimInstance Win32_PerfRawData_PerfOS_Processor | Sort-Object Name)){
  $k=$c.Name
  $next[$k]=$c
  $p=$prev[$k]
  if($p -and $k -ne '_Total'){
   $cores+=pct (100-100*([double]$c.PercentProcessorTime-$p.PercentProcessorTime)/([double]$c.Timestamp_Sys100NS-$p.Timestamp_Sys100NS))
  }
 }
 $free=(Get-CimInstance Win32_PerfRawData_PerfOS_Memory).AvailableMBytes
 foreach($d in (Get-CimInstance Win32_PerfRawData_PerfDisk_PhysicalDisk)){
  if($d.Name -match ' ([A-Z]):'){
   $k=$Matches[1]
   $next[$k]=$d
   $p=$prev[$k]
   if($p){
    $dt=([double]$d.Timestamp_Sys100NS-$p.Timestamp_Sys100NS)
    $busy=pct (100-100*([double]$d.PercentIdleTime-$p.PercentIdleTime)/$dt)
    $disks[$k]=@($busy,[math]::Round(($d.DiskReadBytesPersec-$p.DiskReadBytesPersec)*1e7/$dt/1MB,2),[math]::Round(($d.DiskWriteBytesPersec-$p.DiskWriteBytesPersec)*1e7/$dt/1MB,2))
   }
  }
 }
 $load=$null
 $used=$null
 try{
  $a=Get-CimInstance Win32_PerfRawData_GPUPerformanceCounters_GPUAdapterMemory | Sort-Object DedicatedUsage -Descending | Select-Object -First 1
  if($a){
   $used=[math]::Round($a.DedicatedUsage/1MB)
   # Sum process times per engine, then select the busiest engine.
   $engines=@{}
   foreach($e in (Get-CimInstance Win32_PerfRawData_GPUPerformanceCounters_GPUEngine)){
    if($e.Name -like ('*'+$a.Name+'_eng_*_engtype_*')){
     $k=$e.Name
     $next[$k]=$e
     $p=$prev[$k]
     if($p -and $e.Timestamp_Sys100NS -gt $p.Timestamp_Sys100NS -and $e.RunningTime -ge $p.RunningTime){
      $id=$k.Split('_')[-3]
      $engines[$id]+=100*([double]$e.RunningTime-$p.RunningTime)/([double]$e.Timestamp_Sys100NS-$p.Timestamp_Sys100NS)
     }
    }
   }
   if($engines.Count){$load=pct (($engines.Values|Measure-Object -Maximum).Maximum)}
  }
 }catch{}
 $rx=$tx=$null
 foreach($n in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()){
  $key=$n.Id.Trim('{}')
  if($n.OperationalStatus -ne 'Up' -or $key -notin $physical){continue}
  try{
   $stat=$n.GetIPStatistics()
   $now=[diagnostics.stopwatch]::GetTimestamp()
   $next[$key]=@($now,$stat.BytesReceived,$stat.BytesSent)
   $old=$prev[$key]
   if($old){
    $sec=($now-$old[0])/[diagnostics.stopwatch]::Frequency
    if($sec -gt 0 -and $stat.BytesReceived -ge $old[1] -and $stat.BytesSent -ge $old[2]){
     $rx+=[math]::Round(($stat.BytesReceived-$old[1])/$sec)
     $tx+=[math]::Round(($stat.BytesSent-$old[2])/$sec)
    }
   }
  }catch{}
 }
 $efree=$null
 try{$efree=[math]::Round(([IO.DriveInfo]::new('E')).AvailableFreeSpace/1GB,1)}catch{}
 $script:prev=$next
 if($cores.Count){
  $cpu=[math]::Round(($cores|Measure-Object -Average).Average,1)
  $temp=$null
  if($thermal){try{$temp=[RadeonTemp]::Read()}catch{$script:thermal=$false}}
  [pscustomobject]@{system=$system;cpuname=$cpuname;gpuname=$gpuname;temp=$temp;cpu=$cpu;cores=$cores;gpu=$load;rx=$rx;tx=$tx;vused=$used;vtotal=($vram/1MB);used=($ram-$free);total=$ram;disk=$disks;efree=$efree} | ConvertTo-Json -Depth 5 -Compress
 }
}
ReadStats
Start-Sleep -Milliseconds 900
for($i=0;$i -lt 1800;$i++){ReadStats; Start-Sleep -Milliseconds 1800}
