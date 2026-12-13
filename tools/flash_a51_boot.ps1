<#
.SYNOPSIS
  Flash a boot.img to the A51 BOOT partition via TWRP/ADB, with backup.
  Writes ONLY the boot partition (sda12). Never touches efs/param/uh/vbmeta.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\flash_a51_boot.ps1 -Image .\boot.img
#>
param(
    [Parameter(Mandatory = $true)][string]$Image,
    [string]$Backup = ".\boot.stock.backup.img"
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path $Image)) { throw "Image not found: $Image" }
$size = (Get-Item $Image).Length
Write-Host "Image: $Image ($size bytes)"

$dev = (adb shell getprop ro.product.device).Trim()
if ($dev -ne 'a51') { throw "Unexpected device '$dev' (expected a51) - aborting" }
Write-Host "Device OK: $dev"

if (-not (Test-Path $Backup)) {
    Write-Host "Backing up stock BOOT -> $Backup"
    adb shell "dd if=/dev/block/by-name/boot of=/sdcard/boot.stock.backup.img"
    adb pull /sdcard/boot.stock.backup.img $Backup
    Write-Host "Backup saved: $((Get-Item $Backup).Length) bytes"
} else {
    Write-Host "Backup exists, keeping: $Backup"
}

Write-Host "Pushing image..."
adb push $Image /sdcard/boot.img

Write-Host "Writing to BOOT and reading back (first 64 bytes)... "
adb shell "dd if=/sdcard/boot.img of=/dev/block/by-name/boot bs=1048576"
adb shell "dd if=/dev/block/by-name/boot of=/sdcard/boot.readback.img bs=64 count=1"
adb pull /sdcard/boot.readback.img .\boot.readback.hdr | Out-Null
$hdr = [System.IO.File]::ReadAllBytes((Resolve-Path .\boot.readback.hdr))
$magic = [System.Text.Encoding]::ASCII.GetString($hdr[0..7])
Write-Host "Readback magic: $magic"
if ($magic -ne 'ANDROID!') { throw "Readback magic mismatch - DO NOT reboot normally; restore backup first!" }

Write-Host "Verifying full readback hash..."
adb shell "dd if=/dev/block/by-name/boot of=/sdcard/boot.verify.img"
adb pull /sdcard/boot.verify.img .\boot.verify.img | Out-Null
$h1 = (Get-FileHash $Image -Algorithm SHA256).Hash
$h2 = (Get-FileHash .\boot.verify.img -Algorithm SHA256).Hash
Write-Host "image:  $h1"
Write-Host "device: $h2"
if ($h1 -ne $h2) { throw "Hash mismatch! Restore backup: adb shell dd if=/sdcard/boot.stock.backup.img of=/dev/block/by-name/boot" }

Write-Host "OK - hash matches. Reboot with: adb reboot"
