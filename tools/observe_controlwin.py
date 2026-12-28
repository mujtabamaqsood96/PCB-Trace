"""Read-only trace for the local Control Win conveyor test. Never writes registers."""
import csv
import subprocess
import time
from pathlib import Path
from pyModbusTCP.client import ModbusClient

bench = Path(__file__).resolve().parents[1]/'docs'/'compatibility'/'ControlWin'
verify = """
$svc=Get-CimInstance Win32_Service -Filter "Name='CODESYS Control Win V3 - x64'"
$port=@(Get-NetTCPConnection -LocalPort 502 -State Listen -ErrorAction SilentlyContinue)
if($svc.State -ne 'Running' -or $port.Count -ne 1 -or
   $port[0].LocalAddress -notin '127.0.0.1','0.0.0.0' -or $port[0].OwningProcess -ne $svc.ProcessId) {
    throw 'Expected the local Control Win service to own TCP 502 exclusively.'
}
if ($port[0].LocalAddress -eq '0.0.0.0') {
    $profiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
    if (!$profiles.Count -or ($profiles | Where-Object { !$_.Enabled -or $_.DefaultInboundAction -ne 'Block' })) {
        throw 'Check local firewall protections before testing a wildcard listener.'
    }
}
Write-Output $svc.ProcessId
"""

def run():
    pid = subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive',
                                   '-Command',verify],text=True).strip()
    plc = ModbusClient(host='127.0.0.1',port=502,unit_id=1,timeout=1)
    path = bench / time.strftime('controlwin-%Y%m%d-%H%M%S.csv')
    print('Local runtime PID',pid,'trace',path,flush=True)
    start = time.monotonic()
    prev = None
    done = None
    try:
        with path.open('x',newline='') as f:
            out = csv.writer(f)
            out.writerow(['elapsed_s','sensor_word','command_word','stops','releases','exits','fault'])
            while time.monotonic()-start < 150:
                a = plc.read_holding_registers(0,1)
                b = plc.read_input_registers(0,5)
                if not a or not b:
                    raise RuntimeError((plc.last_error_as_txt,plc.last_except_as_txt))
                t = round(time.monotonic()-start,4)
                out.writerow([t]+a+b)
                if a+b != prev:
                    print(t,a,b,flush=True)
                    f.flush()
                    prev = a+b
                if b[4] or b[3]>10:
                    raise RuntimeError('Fault or extra exit reported')
                if b == [0,10,10,10,0]:
                    if done is None:
                        done=t
                    if t-done>=1:
                        print('Terminal counters observed. Check both directions in the trace.')
                        return
                else:
                    done=None
                time.sleep(.025)
            raise TimeoutError('No complete run observed')
    finally:
        plc.close()

if __name__ == '__main__':
    run()
