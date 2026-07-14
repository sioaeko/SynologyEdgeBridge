<div align="center">

<img src="packaging/icons/icon-128.png" width="96" alt="SmartThings Edge Bridge icon">

# SmartThings Edge Bridge

**+ LG ThinQ manual AEB** · Synology DSM 7 package

A **LAN-only companion server** for SmartThings Edge drivers and LG ThinQ Bridge,
installed on your NAS as a single package.

[한국어](README.md) · **English**

[![Synology DSM](https://img.shields.io/badge/Synology%20DSM-7.0%2B-0381fe?style=flat-square)](#-requirements)
[![SPK](https://img.shields.io/badge/SPK-noarch-6e7480?style=flat-square)](#-installation)
[![Python](https://img.shields.io/badge/Python-3.9%20stdlib%20only-3776AB?style=flat-square&logo=python&logoColor=white)](#-requirements)
[![Version](https://img.shields.io/badge/version-1.1.0--105-00a862?style=flat-square)](dist/)
[![License](https://img.shields.io/badge/license-Apache--2.0-8957e5?style=flat-square)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="output/playwright/dashboard-desktop-dark.en.png">
  <img src="output/playwright/dashboard-desktop.en.png" width="860" alt="SmartThings Edge Bridge status dashboard">
</picture>

<sub>One UI-style status dashboard — the screenshot follows your GitHub theme (light/dark).</sub>

</div>

---

Instead of copying Python files to a shared folder and registering a boot command in Task Scheduler, run SmartThings Edge Bridge with a single install from DSM Package Center.

> [!IMPORTANT]
> This package is a **companion server for compatible SmartThings Edge drivers**. Installing the package alone does not create SmartThings devices. The **LAN callback registration count in the GUI is not the number of ThinQ appliances — 0 is normal**.

## ✨ Features

|  | Feature |
| --- | --- |
| 📦 | Install, start, stop, and restart from DSM Package Center |
| 🔄 | Auto-start after NAS reboot, auto-restart on failure |
| 💾 | Registrations and settings preserved in the package's persistent area |
| 🐍 | Pure Python standard library — no external pip installs |
| 🖥️ | Read-only GUI for status, request counts, LAN callback registrations, and event history (One UI-style expandable app bar, manual light/dark mode) |
| 🌐 | Dashboard in 4 languages — 한국어 · English · 日本語 · 中文 (auto-detected from the browser, manual switch) |
| 🔒 | LAN access restrictions, SSRF protection, separate PAT injection targets, request size/time limits |
| 🏠 | Minimal AndroidEdgeBridge (AEB) HTTP compatibility path for LG ThinQ Bridge manual addressing |

## 🖥️ Dashboard preview

The dashboard follows Samsung's One UI design language. The upper **viewing area** holds only the centered title and status; as you scroll, the expanded app bar **condenses** and the action buttons return to the top. Use the globe button to switch languages (한국어·English·日本語·中文) and the moon/sun button to toggle light/dark mode — both choices are saved in the browser.

| Light mode | Dark mode |
| :---: | :---: |
| ![Dashboard in light mode](output/playwright/dashboard-desktop.en.png) | ![Dashboard in dark mode](output/playwright/dashboard-desktop-dark.en.png) |

<div align="center">

![One UI app bar condensing on scroll](output/playwright/dashboard-condensed.en.png)

<sub>On scroll, the title and the language/theme/refresh buttons appear in the top app bar, One UI style.</sub>

<br><br>

<img src="output/playwright/dashboard-mobile.en.png" width="290" alt="Mobile light mode">&nbsp;&nbsp;
<img src="output/playwright/dashboard-mobile-dark.en.png" width="290" alt="Mobile dark mode">

<sub>The same layout is responsive on mobile (390px).</sub>

</div>

## 📋 Requirements

- Synology DSM 7 build `40761` or later
- The **Python 3.9** package must be available in Package Center for your NAS model
- The SmartThings Hub and the NAS must be on the same local network
- A static LAN IP for the NAS, or a DHCP reservation on your router

Container Manager is not required. The package is a `noarch` SPK with no per-CPU binaries.

## 📦 Installation

1. Install `Python 3.9` from DSM **Package Center** first.
2. Open **Package Center → Manual Install**.
3. Select [`dist/smartthingsedgebridge-1.1.0-105-noarch.spk`](dist/smartthingsedgebridge-1.1.0-105-noarch.spk).
4. Acknowledge the unsigned third-party package warning and install.
5. After installation, open it from the DSM main menu or the **Open** button in Package Center.

The DSM shortcut opens HTTP `8088` directly, so use it from a DSM session on the NAS's LAN IP or over VPN. QuickConnect does not authenticate or proxy this port. If it does not open, use the address below directly.

The web GUI address is:

```text
http://<NAS_LAN_IP>:8088
```

In the ThinQ Bridge **AEB address field, enter the address without a scheme**:

```text
<NAS_LAN_IP>:8088
```

For example, if your NAS IP is `192.168.0.20`, enter `192.168.0.20:8088`. Do not enter `http://192.168.0.20:8088`. The status API is `GET /api/admin/status`; the AEB-compatible ping is `GET|POST /api/ping`.

> [!NOTE]
> The provided SPK is automatically validated for archive structure and executable permissions, but installation on real Synology NAS models has not been finally confirmed yet. For install issues, check `/var/log/packages/smartthingsedgebridge.log` and `/var/log/synopkg.log`.

## 🏠 LG ThinQ Bridge setup

You can configure the **ThinQ manual AEB path even without knowing the SmartThings Station's IP.** The default `AEB_Client_Networks = private` allows Station/Hub requests from the same private LAN.

1. Join the [LG ThinQ Bridge channel](https://bestow-regional.api.smartthings.com/invite/o3jVXddYOa2V) and install the driver on the target Station/Hub.
2. Add a device in the SmartThings app to create an **LG ThinQ Bridge** device.
3. In the device settings, **turn Auto-discover off.** This SPK does not advertise mDNS discovery, so the manual address method is required.
4. Enter only `NAS_IP:8088` as the AEB/Bridge address. Do not add `http://` or a trailing `/`.
5. Enter the **LG ThinQ PAT** issued from the [LG ThinQ PAT page](https://connect-pat.lgthinq.com/login) into the driver settings.
6. Select your region (e.g. `KR`). **Turn off the Realtime Push/Beta toggles** that require AndroidEdgeBridge's MQTT and use polling. Setting names may vary slightly by driver version.
7. Save, wait a moment, and confirm that **AEB Ping** and **AEB forwards** counters increase in the GUI. If forward failures/blocks increase, check the event history and `AEB_Allowed_Hosts`.

### ⚠️ Don't confuse the two PATs

| | LG ThinQ PAT | SmartThings PAT |
| --- | --- | --- |
| Where to enter | ThinQ Bridge **device settings** | `SmartThings_Bearer_Token` in the NAS package config file |
| Purpose | LG appliance list, status, and control | Only used when forwarding to `api.smartthings.com` |
| Required | **Required** for ThinQ integration | **Optional** — does not replace the LG ThinQ PAT |

The **LAN callback registrations** list in the GUI only shows persistent registrations from separate LAN Trigger-style drivers that use `/api/register`. LG ThinQ Bridge is ping/forward-based, so this list can stay at 0 even while ThinQ appliances work normally.

## 🧩 Generic EdgeBridge driver setup

The steps below apply to Todd Austin-style drivers that use register/Hub callback features, not the ThinQ manual AEB.

1. Reserve the Hub IP via DHCP, set `Hub_Client_Networks = <HUB_IP>/32` in the config file, and restart the package. With the default `loopback`, legacy `/api/register` and Hub callback requests are blocked with `403` for security. **If you only use the ThinQ manual AEB, you don't need this value.**
2. Enroll in the compatible Edge driver channels and install the driver on the target SmartThings Hub.
   - [Todd Austin's shared projects channel](https://bestow-regional.api.smartthings.com/invite/d429RZv8m9lo)
   - [Test/EdgeBridge Monitor channel](https://bestow-regional.api.smartthings.com/invite/Q1jP7BqnNNlL)
3. In the SmartThings app, run **Add device → Scan nearby** to create the driver device.
4. In the created device's settings, enter the unique name, LAN device/app IP, and Bridge Address the driver requires. The Bridge Address is `<NAS_LAN_IP>:8088`.
5. Where possible, also pin the IPs of IoT devices/servers that send messages — not just the NAS and Hub — with DHCP reservations.
6. Verify operation in the DSM GUI. Drivers that receive LAN device messages through the Hub (LAN Trigger/Motion/Presence) populate the **LAN callback registrations** list. Drivers that only use forward/ping (Web Requestor, Online Status Monitor, EdgeBridge Monitor) legitimately leave the list empty — check the **Summary** metrics and **History** instead.

Each driver differs slightly in settings and device creation, so also consult the upstream repository's guide.

See [toddaustin07/edgebridge](https://github.com/toddaustin07/edgebridge) for the original project and interface documentation. This implementation was verified against upstream commit `dc46d197ffdfa590d7691420a6b67e9cd4a4a6ae`, embedded version `1.2318101200`.

## 🔒 Network security you must apply

> [!WARNING]
> **Do not port-forward TCP 8088 to the internet on your router.** This bridge is a LAN service. If you need remote access, connect to your home network over VPN.

Apply at least one of the DSM firewall or an explicit `Allowed_Client_Networks` allowlist so that only these sources can reach TCP 8088:

- The SmartThings Hub's static IP
- IPs of IoT devices/servers that send messages to the bridge
- The admin PC/phone IPs that view the status GUI

In DSM, go to **Control Panel → Security → Firewall → Edit Rules**, create a rule for SmartThings Edge Bridge or custom TCP `8088`, and place the allow rules for the IPs above ahead of the general deny rule. If the Hub and NAS are on different VLANs, allow not only `Hub → NAS:8088` but also the Edge driver's dynamic TCP ports for `NAS → Hub` in the VLAN firewall.

The default configuration also enforces:

- `/api/forward` requests to private, loopback, and link-local destinations are denied
- External URL redirects are re-validated on every hop (up to 3), connections are pinned to the validated IP, and if the origin changes, body-bearing requests are blocked and non-safelisted headers (Authorization/Cookie/X-API-Key, etc.) are stripped
- The actual connection is pinned to the IP used for the DNS check
- The PAT is attached only to the exact `https://api.smartthings.com` host
- Only loopback clients may use the PAT by default
- The `hubaddr` of a registration request must match the IP that actually sent it
- PATs, Authorization, full URL queries, and bodies are never written to the event log

The GUI and status API are read-only views directly reachable by LAN clients allowed in the settings; DSM login itself is not used as authentication. IPs and Edge IDs are partially masked in the UI/API.

## ⚙️ Configuration

The config file persists across upgrades:

```text
/var/packages/smartthingsedgebridge/var/edgebridge.cfg
```

Temporarily enable SSH in DSM **Control Panel → Terminal & SNMP**, connect, and edit as the package user to preserve file ownership. Disable SSH afterwards and restart the service from Package Center.

```sh
sudo -u smartthingsedgebridge vi /var/packages/smartthingsedgebridge/var/edgebridge.cfg
sudo chmod 600 /var/packages/smartthingsedgebridge/var/edgebridge.cfg
```

Key settings:

```ini
[config]
Server_IP =
Server_Port = 8088

# Only set when needed
SmartThings_Bearer_Token =

# LG ThinQ Bridge manual-address compatibility. Same-private-LAN requests allowed by default.
AEB_Enabled = yes
AEB_Client_Networks = private
AEB_Allowed_Hosts = *.lgthinq.com,lgthinq.com

# Static Hub IP for register and non-ThinQ generic forward. Needed only when using those features.
Hub_Client_Networks = 192.168.1.25/32

# Static Hub IP allowed to use PAT auto-injection. Keep loopback if the PAT is unused.
Token_Client_Networks = 192.168.1.25/32

# "private" or a CIDR list of Hub/IoT/admin devices
Allowed_Client_Networks = 192.168.1.25/32,192.168.1.40/32,192.168.1.50/32

forwarding_timeout = 5
hub_timeout = 5
Max_Registrations = 512
Max_Registrations_Per_Device = 16
Allow_Private_Forward_Targets = no
Dashboard_Enabled = yes
```

The DSM main menu shortcut and the package port rule use the default port `8088`. If you change `Server_Port`, open the new address manually and add the DSM firewall rule yourself.

`SmartThings_Bearer_Token` is optional and is **not the LG ThinQ PAT.** When needed, create one at the [SmartThings PAT page](https://account.smartthings.com/tokens) with only the minimum scopes, following the [official authorization guide](https://developer.smartthings.com/docs/getting-started/authorization-and-permissions); then update both the token in the config file and `Token_Client_Networks=<Hub_IP>/32`, and restart the package. New PATs expire after 24 hours, so for continued use you must rotate the token and restart each time. A long-lived Service Integration is an alternative that requires separate auth-code development — it is not a drop-in token replacement for this package. "Set" in the GUI only means a string exists; it is not a validity check. If you see `401` or forward failures, check expiry first.

## 🔌 Compatible API and AEB scope

```text
GET|POST /api/ping
GET|POST|PUT|DELETE /api/forward?url=<HTTP(S) URL>
POST|DELETE /api/register?devaddr=<device IP>&hubaddr=<Hub IP:port>&edgeid=<UUID>
```

The ThinQ manual AEB compatibility scope is the minimal HTTP surface observed from LG ThinQ Bridge: ping and LG API forwards. By default only `*.lgthinq.com` and `lgthinq.com` HTTPS destinations are allowed. See [LG ThinQ AEB Relay](https://github.com/efirlus/lgthinq-aeb-relay) for the implementation basis and observed call flows.

This SPK does not include `_edgebridge._tcp` **mDNS discovery** or AEB's **MQTT Realtime Push**. Turn off the ThinQ driver's Auto-discover and Realtime Push and use manual address + polling. If you need broader AEB compatibility — discovery, MQTT, redirect/callback — use the [official AndroidEdgeBridge](https://aeb.dothesmartthings.com/) or [WooBooung's edgebridge-aeb Docker](https://github.com/WooBooung/edgebridge) for Synology Container Manager.

While preserving the original's normal wire behavior, the following safety changes apply:

- `/api/ping` returns AEB-compatible status JSON for exact-path GET/POST
- `hubaddr` must match the registration request's actual peer IP
- Private forwarding targets are blocked by default
- Redirects are followed safely up to 3 hops with per-hop re-validation and DNS pinning
- Generic Todd-compatible requests return a body only on HTTP 200; ThinQ AEB requests pass the LG API status/body through unchanged
- Request/response sizes, concurrent workers, and socket/outbound timeouts are bounded
- A corrupted `.registrations` file is quarantined with a timestamped name instead of being deleted

## 🗂️ Data and logs

| Path | Purpose |
| --- | --- |
| `/var/packages/smartthingsedgebridge/var/edgebridge.cfg` | Config file (persists across upgrades) |
| `/var/packages/smartthingsedgebridge/var/.registrations` | Persistent LAN callback registrations (Todd-compatible JSONL, atomic replace) |
| `/var/packages/smartthingsedgebridge/var/edgebridge.log` | Application log |
| `/var/packages/smartthingsedgebridge/var/launcher.log` | Launcher log |

Application logs rotate at 2 MiB per file with 3 backups.

## 🛠️ Building from source

Windows PowerShell:

```powershell
./tools/build.ps1
```

Linux/macOS:

```sh
./tools/build.sh
```

Output:

```text
dist/smartthingsedgebridge-1.1.0-105-noarch.spk
dist/SHA256SUMS
```

The builder validates required files, executable permissions, and JSON configs in both the outer SPK and `package.tgz`. For official public distribution builds, using the [Synology pkgscripts-ng](https://github.com/SynologyOpenSource/pkgscripts-ng) toolkit matching the target DSM version is recommended. The current artifacts are unsigned, so the third-party package warning during manual install is expected.

## ✅ Tests

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
node --check src/edgebridge/static/app.js
python tools/build_spk.py --root . --version 1.1.0-105
```

Current automated tests cover AEB GET/POST ping, LG HTTPS GET/POST/PUT/DELETE forwards without a Station IP, LG host allowlist/HTTP/suffix-confusion/redirect blocking, error status/body preservation, register/delete/restart persistence, PAT exact-host and client restrictions, hub delivery, body/absolute deadlines, and cross-origin secret stripping with body blocking.

## 📜 License and attribution

- Project license: [Apache License 2.0](LICENSE)
- Upstream attribution: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- Original EdgeBridge: Copyright 2021–2023 Todd Austin, Apache-2.0

---

<div align="center">

<img src="packaging/icons/icon-32.png" width="24" alt="">

<sub>**SmartThings Edge Bridge for Synology DSM** · based on [toddaustin07/edgebridge](https://github.com/toddaustin07/edgebridge)</sub>

</div>
