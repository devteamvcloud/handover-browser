# Troubleshooting

Every entry here is a failure that actually happened, with the cause and the fix. None of them are
theoretical.

| Symptom | Cause and fix |
|---|---|
| `YAML::Tiny found illegal characters in plain scalar` and the unit dies instantly | A trailing `#` comment after a YAML value. KasmVNC parses `kasmvnc.yaml` with YAML::Tiny, which allows comments on their own line only. Move the remark up a line. |
| The desktop unit starts, then loops with "you need a KasmVNC user with write permissions" | The user file is not at `$HOME/.kasmpasswd` for the unit's user. That path is the only one vncserver reads: `server.advanced.kasm_password_file` and `-KasmPasswordFile` are both ignored in this build. |
| `vncpasswd` exits 0 but the login is refused | It ran against a file that did not exist, so it created one containing `user:w` — permission, no hash. Create the file first (`install -m 600 /dev/null "$file"`), then run `vncpasswd`, then check a hash is really there. |
| HTTPS never comes up although the certificate files exist | The key is `root:ssl-cert 640` and systemd applies only the primary group. Add `SupplementaryGroups=ssl-cert` to the unit. |
| `handover-status` reports `Xvnc: 0` while the desktop is running | This build names the server binary `/usr/bin/Xvnc`; some builds install `Xkasmvnc`. Match on what is actually there. |
| A Proxmox container's firewall file has no effect | The rules only apply when the interface carries the flag: `pct set <id> --net0 ...,firewall=1`. Also confirm `enable: 1` in `cluster.fw` and that `pve-firewall status` says running. |
| KasmVNC will not start; the journal floods with prompts about a user | `vncserver` looks for its user in `kasm_password_file`. If that path does not hold a user, it prompts on a tty that does not exist and floods the log. Put the user in the file that `server.advanced.kasm_password_file` names — same path in both places. |
| `vncserver` stops with "you need a KasmVNC user with write permissions" | Same root cause as above. Create the entry with `vncpasswd -u <user> -w <file>` and point the config at it. |
| CDP accepts the connection from the agent host and then answers nothing | Chrome 159+ binds DevTools to `[::1]` only. Relaying to `TCP:127.0.0.1:9222` looks open and behaves dead. Use `TCP6:[::1]:9222`. |
| Chrome window is blank; the log says it cannot create a data directory | The profile directory does not exist or is not owned by the browser user and vanished at boot. Keep it on disk, and let the unit's `ExecStartPre=+/bin/install -d -o browser ...` create it. |
| An `ExecStartPre` that installs a directory silently does nothing | Without the leading `+` systemd runs it as the unit's `User=`, which cannot create root-owned paths or chown. The `+` means "run as root". |
| A unit loops on restart, `Permission denied` on its log file | The log path is not writable by the unit's user. Put logs somewhere that user owns. |
| Clipboard does nothing in either direction | In order of likelihood: the clipboard permission was never granted for the site; the page is not HTTPS (so there is no `navigator.clipboard`); you did not click into the remote screen before pasting; one of the DLP settings is disabled. |
| Clipboard works from Me → guest but not back | `server_to_client.enabled` off, or the client is Firefox (panel only, no seamless sync). |
| `xclip` reads stale text | A previous `xclip` is still owning the selection. Write with `xclip -loops 1`, or kill the old process. |
| After recreating the guest, every door is dead | On Proxmox, `pct destroy` deletes `/etc/pve/firewall/<ctid>.fw`. Reinstall the file and `pve-firewall restart`. |
| Editing the per-guest firewall file errors on permissions | `/etc/pve` is pmxcfs. Write the whole file with a redirect rather than `install -m`, then restart the firewall. |
| The guest can still reach the LAN despite a LAN DROP rule | A catch-all `ACCEPT` sits above it. Rules are first match; move the DROPs up. |
| The certificate warning appears every time | The certificate's SAN does not match the address in the URL. Regenerate with `HOST_ADDR` set to exactly what you type in the browser. |
| The agent's health check says the human door is open | The firewall is admitting the agent host to `8443`. That is the alarm condition the check exists for — narrow the rule to your workstation. |
