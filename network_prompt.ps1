# Truly Recoil - native Windows Yes/No network access prompt (built-in WinForms).
# Exit code 0 = Yes (enable LAN access), anything else (No / closed dialog) = No.
Add-Type -AssemblyName System.Windows.Forms

$message = @"
Allow other devices on your local network to access Truly?

YES - Phone, tablet, or another PC on the same Wi-Fi/LAN can open the Truly web interface using the network address of this PC. Localhost access on this PC still works. Use only on a trusted network; add --token (and HTTPS) for protection.

NO - Only this PC can access Truly (localhost only). Recommended if you do not need phone/tablet control.

If another device cannot connect after choosing YES, allow Python or port 8000 through Windows Firewall.
"@

$result = [System.Windows.Forms.MessageBox]::Show(
    $message,
    'Truly Recoil - Network Access',
    [System.Windows.Forms.MessageBoxButtons]::YesNo,
    [System.Windows.Forms.MessageBoxIcon]::Question,
    [System.Windows.Forms.MessageBoxDefaultButton]::Button2
)

if ($result -eq [System.Windows.Forms.DialogResult]::Yes) { exit 0 }
exit 1
