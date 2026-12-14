# Licence, VPN, network route and server connection

CST needs its licence server from **the machine that runs CST**, not from the machine you
type on. Most "CST hangs" and "the queue stopped" reports were licence losses.

## 1. Rules

- Check before every build or solve, and after any reboot, from that machine.
- Never automate, reconnect or sign in to the VPN, and never enter a password. A VPN that
  re-authenticates with a hardware key or phone approval needs the user's own action.
  Tell the user which machine lost the licence and what is waiting on it.
- Report a licence failure at once: a failed chain leaves the server idle until someone
  notices (6 h once).
- Warn the user when a long run will straddle a scheduled VPN re-authentication.
- Persistent network changes (VPN or route settings, power settings on a machine that
  carries a route, key expiry in a VPN admin console) are for the user or the network's
  administrator to run or approve.

## 2. Checks, cheapest first

| Check | Command | Tells you |
|---|---|---|
| Port reachable | PowerShell `$t=New-Object Net.Sockets.TcpClient; $a=$t.BeginConnect($h,<port>,$null,$null); $a.AsyncWaitHandle.WaitOne(4000) -and $t.Connected` | the route works (4 s timeout keeps a dead route from hanging) |
| Port, simpler | `Test-NetConnection <licence-server> -Port <port> -InformationLevel Quiet` | same, slower on failure |
| Vendor daemon up | `"<CST install>\License Manager\lmutil.exe" lmstat -a -c <port>@<licence-server>` | `license server UP`, `cstd: UP`, `Users of frontend: (Total of N licenses issued; ...)`; seats and tokens in use |
| VPN adapter | `Get-NetAdapter -Name "<vpn adapter prefix>*"` | the tunnel is up on that machine |
| Network drops overnight | `Get-WinEvent` on the `NetworkProfile/Operational` log | when the link went away |
| Route present | `Get-NetRoute` for the licence host prefix | the route to the licence host is installed |
| Routed path: route accepted | the VPN client's settings or status on the server | a client that ignores advertised routes never reaches the licence |
| Routed path: router online | the VPN client's peer status (online, last seen, routes) | the machine that advertises the route is alive |
| Relay or direct | the VPN client's own ping or status | a relayed path means slow transfers (about 0.25 MB/s) |

A reachable port is not proof: verify with `lmutil lmstat` that the vendor daemon answers.

## 3. What a loss does

| Moment | Symptom | Behaviour |
|---|---|---|
| CST start | `TimeoutError('Could not connect to a DE with pid N')` from `DesignEnvironment.new()` | CST sits behind a "Waiting for License" dialog; scripts should exit with a licence code (4) |
| During a solve | `Result\output.txt`: `Waiting for frontend license...`; solver CPU flat | API (`run_solver()`) and in-window solves pause and resume after reconnect (`...successfully retrieved`); Model.log reports a `Pause time` |
| During a batch solve (`-m -r`) | as above | pauses forever; never use batch mode for long solves |
| Frontend licence only | time stepping may continue | saving at the end needs the licence back |
| After a server restart | builds fail "licence unavailable ... Could not connect to a DE" | until the licence path is back on the server |

An overnight drop once cost about 6.7 h of solver time. For long solves, log a heartbeat
every 30 min: free RAM, licence reachability, and
`grep -a -c "Waiting for frontend license" <project>\Result\output.txt`.

## 4. Licence watcher

For a licence that is down while a run should continue once it is back:

1. Every 15 min test the licence port (4 s timeout); log the result and the VPN adapter
   status.
2. Proceed only after two successes 2 min apart (a single success was sometimes a blip).
3. Then start the job; give up after a stated limit and say so in the log.
4. After the user says the VPN is reconnected and asks you to check the run resumed: look
   for `...successfully retrieved` in `output.txt` and a growing solver CPU time.

## 5. "Cannot connect to license server"

lmutil (seen as `Cannot connect to license server (-15,10032)`) or CST reports that the
licence server cannot be reached:

1. Run the checks of section 2 **from the machine that failed**, cheapest first. If the
   workstation reaches the licence and the server does not, the server's path is broken.
2. Port not reachable: the VPN adapter is down (the user signs in again), the route is
   missing, or on a routed path the server's VPN client does not accept the route (a
   first set-up failed this way) or the router machine is offline.
3. Port reachable but `lmstat` does not show the vendor daemon up: report it for the
   licence server's administrator.
4. A routed path failed when the machine that advertises the route went to sleep or its
   VPN client stalled. The cure, run by the user or the network's administrator on that
   machine: keep its VPN client running unattended (as a service), restart that service,
   disable sleep on AC power (`powercfg /change standby-timeout-ac 0`), disable that
   machine's key expiry in the VPN admin console, then
   `Test-NetConnection <licence-server> -Port <port>`. Tell the user these steps; do not
   run them yourself.
5. A routed path exists but can be fragile: check it from the server with `lmutil lmstat`
   before a long queue.

## 6. SSH and session problems

| Symptom | Cause | Fix |
|---|---|---|
| SSH refused after a server restart | A Windows Update removed `sshd.exe` | Tell the user; OpenSSH must be reinstalled; updates are the server administrator's call |
| SSH times out | Server asleep, or wrong address for the network you are on | Try the other address (VPN / LAN) if it has two; ask the user to have it woken |
| CST launched over SSH hangs at `DesignEnvironment.new()` | Session 0 has no desktop for the Design Environment | `/IT` scheduled task in the logged-on RDP session of the SSH account |
| `/IT` task does nothing | That account's RDP session is logged off | Ask the user to have it logged on (do not log on yourself) |
| A second `Win32_Process Create` in the same SSH call returned 8 | One create per call (non-CST jobs only) | One call per process |

`cst.results` needs no Design Environment and works over plain SSH in session 0.
