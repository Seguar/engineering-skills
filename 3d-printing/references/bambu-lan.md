# Bambu printers on the LAN: upload, start, status

Read this when you upload a sliced file, start or verify a print, or read a printer's
state. Everything here works over the local network without a Bambu cloud login. Checked
on an X1C and an H2C with current firmware and Home Assistant's Bambu Lab integration
(the community `ha-bambulab`, domain `bambu_lab`).

## What talks to what

| Job | Channel | Credentials |
|---|---|---|
| Upload, list, delete files | Implicit FTPS, port 990 | user `bblp`, password = the printer's LAN access code |
| Start a print | The printer's MQTT link, here through Home Assistant's `bambu_lab.print_project_file` | HA long-lived access token |
| State, trays, plate, HMS | Home Assistant entities fed by the same MQTT link | HA token |
| Camera | HA camera entity of the printer | HA token |

The LAN access code is on the printer's screen (network settings). If the printer is
already set up in Home Assistant, the integration holds it too: open the entry's options
flow over the REST API, read the defaults, and abort the flow, so nothing is saved.

```text
POST   /api/config/config_entries/options/flow           {"handler": "<entry id>"}
POST   /api/config/config_entries/options/flow/<flow id> {"printer_mode": "lan"}
       -> data_schema fields "host" and "access_code" carry the current values
DELETE /api/config/config_entries/options/flow/<flow id>
```

Cache what you read in a file with mode 0600 under `~/.config/<tool>/`, never in a repo,
and delete the cache when a code changes. The token itself lives where the machine's
setup keeps it (an environment variable or a config file the printers' project map
names); never print it or write it into a skill.

## Developer LAN mode decides who may start

| Printer setting | Upload over FTPS | Start over LAN |
|---|---|---|
| LAN mode, Developer LAN mode **off** | works | refused: the firmware rejects unsigned LAN print commands; start on the touchscreen: Files, then the uploaded file |
| Developer LAN mode **on** | works | works, through HA or MQTT |

Turning Developer LAN mode on disconnects Bambu Handy and the cloud. That is the printer
owner's decision; never change it from a session. HA shows the state as
`binary_sensor.<prefix>_developer_lan_mode`.

## Upload (FTPS)

The printer needs implicit TLS from the first byte, a self-signed certificate, the data
channel reusing the control channel's TLS session, and a clean TLS close. Stock `ftplib`
does none of the first three by default; the fourth gives `426 Failure reading network
stream` when it is missing.

```python
import ftplib, ssl

class ImplicitFTP_TLS(ftplib.FTP_TLS):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw); self._sock = None
    @property
    def sock(self): return self._sock
    @sock.setter
    def sock(self, v):                       # wrap the control socket at connect time
        if v is not None and not isinstance(v, ssl.SSLSocket):
            v = self.context.wrap_socket(v)
        self._sock = v
    def ntransfercmd(self, cmd, rest=None):  # data channel reuses the TLS session
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host,
                                            session=self.sock.session)
        return conn, size

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
ftp = ImplicitFTP_TLS(context=ctx, timeout=120)
ftp.connect(host, 990); ftp.login("bblp", access_code); ftp.prot_p()
with open(local, "rb") as f:
    conn = ftp.transfercmd(f"STOR {remote}")
    try:
        while (buf := f.read(65536)):
            conn.sendall(buf)
    finally:
        conn.settimeout(15)
        try: conn.unwrap()                   # TLS close_notify, or the printer answers 426
        except (OSError, ssl.SSLError): pass
        conn.close()
    ftp.voidresp()
assert ftp.size(remote) == os.path.getsize(local)   # verify the upload
ftp.quit()
```

| Rule | Why |
|---|---|
| Remote name ends in `.gcode.3mf`, only `A-Za-z0-9._()+-` | The printer's file list and the start command take it as is |
| Upload to the root (`/`) | The start command's `filepath` is relative to it; the touchscreen lists it under Files |
| Check `SIZE` after the upload | A dropped data channel can leave a short file that still lists |
| `NLST /` lists the stored jobs; `DELE` removes one | Housekeeping on a full card |

## Start through Home Assistant

Only on an explicit ask for this print (SKILL.md, house rules). Before the call:

1. `sensor.<prefix>_print_status` is not `running`, `prepare`, `pause`, `slicing`,
   `init`, `offline` or `unavailable`. Refuse otherwise.
2. Remote start is possible (Developer LAN mode on, or the printer map says so).
3. Someone at the printer has confirmed the plate is clear, the right plate is in and the
   filament is loaded. The HA camera helps, it does not replace that.

```text
POST /api/template  {"template": "{{ device_id('sensor.<prefix>_print_status') }}"}
POST /api/services/bambu_lab/print_project_file
{"device_id": "<id>", "filepath": "<remote>.gcode.3mf", "plate": 1,
 "timelapse": true, "bed_leveling": true, "flow_cali": true,
 "vibration_cali": false, "layer_inspect": true,
 "use_ams": true, "ams_mapping": "<tray index>"}
```

`ams_mapping` is the MQTT tray index, not the HA tray number:

| Source | Index |
|---|---|
| AMS `n` tray `m` (HA counts both from 1) | `(n - 1) * 4 + (m - 1)` |
| AMS HT (HA reports it as AMS 128 and up) | the AMS id itself (`128`) |
| External spool / second external spool | `254` / `255`, with `use_ams: false` |

## Verify the start

Poll every few seconds for up to about 90 s:

| `print_status` | Meaning |
|---|---|
| `prepare`, `slicing`, `running` | started; `current_stage` moves on (`waiting_for_heatbed_temperature`, `auto_bed_leveling` ...) |
| `failed` | read `sensor.<prefix>_hms` and the printer screen; report, do not retry blindly |
| unchanged after 90 s | the command did not land; check the screen and Developer LAN mode |

Then confirm `sensor.<prefix>_task_name` (and `print_weight`) match the file you sent.
A `running` with stage `idle` in the first seconds is normal; check again after 30 s.

## Status entities (Bambu Lab integration)

`<prefix>` is the printer's device slug in HA; the printers' project map names it.

| Entity | Use |
|---|---|
| `sensor.<prefix>_print_status` | prepare, running, pause, failed, offline ... (the job state) |
| `sensor.<prefix>_current_stage` | what the printer is doing right now |
| `sensor.<prefix>_print_progress`, `_current_layer` | progress |
| `sensor.<prefix>_task_name`, `_print_weight` | which job runs |
| `sensor.<prefix>_print_bed_type` | plate type in the printer (`textured_plate` ...; `unknown` after a restart) |
| `sensor.<prefix>_nozzle_size`, `_nozzle_type` | for the machine preset |
| `sensor.<prefix>_ams_<n>_tray_<m>` | state = filament name; attributes `type`, `color`, `filament_id`, `remain`, `empty`, `active` |
| `sensor.<prefix>_externalspool_external_spool`, `..._externalspool2_external_spool` | external spools |
| `sensor.<prefix>_ams_<n>_connected_nozzle` | multi-hotend: which hotend this AMS feeds |
| `sensor.<prefix>_ams_<n>_status` | `pushing_new_filament` and similar during feeds |
| `sensor.<prefix>_hms` | last HMS error code (sticky, see traps) |
| `binary_sensor.<prefix>_developer_lan_mode` | whether a LAN start can work |
| `button.<prefix>_stop_printing` | stop; only on the user's word |

Read them all at once with `GET /api/states` and filter on the prefix; it is one call.

## A status line worth printing

`<printer>  <print_status> / <current_stage>  progress <n>%  plate <bed type>  nozzle
<size> <type>  dev-LAN <on|off>`, then one line per loaded tray: id, name, type, colour,
remaining %, and the hotend it feeds. Skip empty trays.
