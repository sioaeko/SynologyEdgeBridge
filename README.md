<div align="center">

<img src="packaging/icons/icon-128.png" width="96" alt="SmartThings Edge Bridge 아이콘">

# SmartThings Edge Bridge

**+ LG ThinQ 수동 AEB** · Synology DSM 7 패키지

SmartThings Edge 드라이버와 LG ThinQ Bridge를 위한 **LAN 전용 companion server**를
NAS에 패키지 하나로 설치합니다.

**한국어** · [English](README.en.md)

[![Synology DSM](https://img.shields.io/badge/Synology%20DSM-7.0%2B-0381fe?style=flat-square)](#-준비-사항)
[![SPK](https://img.shields.io/badge/SPK-noarch-6e7480?style=flat-square)](#-설치)
[![Python](https://img.shields.io/badge/Python-3.9%20stdlib%20only-3776AB?style=flat-square&logo=python&logoColor=white)](#-준비-사항)
[![Version](https://img.shields.io/badge/version-1.1.0--105-00a862?style=flat-square)](dist/)
[![License](https://img.shields.io/badge/license-Apache--2.0-8957e5?style=flat-square)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="output/playwright/dashboard-desktop-dark.png">
  <img src="output/playwright/dashboard-desktop.png" width="860" alt="SmartThings Edge Bridge 상태 대시보드">
</picture>

<sub>One UI 스타일 상태 대시보드 — 보고 있는 GitHub 테마에 따라 라이트/다크 스크린샷이 바뀝니다.</sub>

</div>

---

수동으로 Python 파일을 복사하고 부팅 스케줄러에 명령을 등록하는 대신, DSM 패키지 센터에서 한 번의 설치로 SmartThings Edge Bridge를 운영합니다.

> [!IMPORTANT]
> 이 패키지는 **호환 SmartThings Edge Driver의 companion server**입니다. 패키지만 설치한다고 SmartThings 기기가 생기지는 않습니다. GUI의 **LAN 콜백 등록 수는 ThinQ 기기 수가 아니며 0대여도 정상**입니다.

## ✨ 특징

|  | 기능 |
| --- | --- |
| 📦 | DSM 패키지 센터에서 설치·시작·중지·재시작 |
| 🔄 | NAS 재부팅 후 자동 시작, 실패 시 자동 재시작 |
| 💾 | 등록 정보와 설정을 패키지 영구 영역에 보존 |
| 🐍 | 외부 pip 설치가 필요 없는 Python 표준 라이브러리 구현 |
| 🖥️ | 상태·요청 수·LAN 콜백 등록·이벤트 기록을 보는 읽기 전용 GUI (One UI 스타일 확장형 앱바, 라이트/다크 모드 수동 전환) |
| 🌐 | 대시보드 4개 언어 지원 — 한국어 · English · 日本語 · 中文 (브라우저 언어 자동 감지 + 수동 전환) |
| 🔒 | LAN 접근 제한, SSRF 차단, PAT 주입 대상 IP 분리, 요청 크기·시간 제한 |
| 🏠 | LG ThinQ Bridge가 주소를 직접 지정할 때 사용하는 최소 AndroidEdgeBridge(AEB) HTTP 호환 경로 |

## 🖥️ 대시보드 미리보기

삼성 One UI 디자인 언어를 따릅니다. 위쪽 **보는 영역**에는 가운데 정렬된 제목과 상태만 두고, 스크롤하면 넓은 앱바가 **좁은 형태로 줄어들며** 액션 버튼이 상단으로 돌아옵니다. 지구본 버튼으로 언어(한국어·English·日本語·中文)를, 달/해 버튼으로 라이트·다크 모드를 전환할 수 있고 선택은 브라우저에 저장됩니다.

| 라이트 모드 | 다크 모드 |
| :---: | :---: |
| ![라이트 모드 대시보드](output/playwright/dashboard-desktop.png) | ![다크 모드 대시보드](output/playwright/dashboard-desktop-dark.png) |

<div align="center">

![스크롤 시 좁아지는 One UI 앱바](output/playwright/dashboard-condensed.png)

<sub>스크롤하면 제목과 언어·테마·새로고침 버튼이 One UI 방식으로 상단 앱바에 나타납니다.</sub>

<br><br>

<img src="output/playwright/dashboard-mobile.png" width="290" alt="모바일 라이트 모드">&nbsp;&nbsp;
<img src="output/playwright/dashboard-mobile-dark.png" width="290" alt="모바일 다크 모드">

<sub>모바일(390px)에서도 같은 레이아웃이 반응형으로 동작합니다.</sub>

</div>

## 📋 준비 사항

- Synology DSM 7 계열 빌드 `40761` 이상
- 해당 NAS 모델의 Synology 패키지 센터에서 **Python 3.9** 패키지를 제공할 것
- SmartThings Hub와 NAS가 같은 로컬 네트워크에 있을 것
- NAS의 고정 LAN IP 또는 공유기의 DHCP 예약

Container Manager는 필요하지 않습니다. 패키지는 CPU별 바이너리를 포함하지 않는 `noarch` SPK입니다.

## 📦 설치

1. DSM **패키지 센터**에서 `Python 3.9`를 먼저 설치합니다.
2. **패키지 센터 → 수동 설치**를 누릅니다.
3. [`dist/smartthingsedgebridge-1.1.0-105-noarch.spk`](dist/smartthingsedgebridge-1.1.0-105-noarch.spk)를 선택합니다.
4. 서명되지 않은 제3자 패키지 경고를 확인하고 설치합니다.
5. 설치 후 DSM 메인 메뉴 또는 패키지 센터의 **열기**를 누릅니다.

DSM 바로가기는 HTTP `8088`을 직접 열기 때문에 NAS의 LAN IP로 접속한 DSM 세션이나 VPN 환경에서 사용해야 합니다. QuickConnect가 이 포트를 대신 인증·프록시하지는 않습니다. 열리지 않으면 아래 주소를 직접 사용하세요.

웹 GUI 주소는 다음과 같습니다.

```text
http://<NAS_LAN_IP>:8088
```

ThinQ Bridge의 **AEB 주소 설정란에는 스킴 없이** 다음처럼 입력합니다.

```text
<NAS_LAN_IP>:8088
```

예를 들어 NAS IP가 `192.168.0.20`이면 `192.168.0.20:8088`입니다. `http://192.168.0.20:8088`을 입력하지 마세요. 상태 확인 API는 `GET /api/admin/status`, AEB 호환 ping은 `GET|POST /api/ping`입니다.

> [!NOTE]
> 제공 SPK는 아카이브 구조와 실행 권한을 자동 검증했지만 실제 Synology NAS 모델에서의 설치는 아직 최종 확인 전입니다. 설치 로그 문제가 있으면 `/var/log/packages/smartthingsedgebridge.log`와 `/var/log/synopkg.log`를 확인하세요.

## 🏠 LG ThinQ Bridge 설정

SmartThings Station의 IP를 몰라도 **ThinQ 수동 AEB 방식은 설정할 수 있습니다.** 기본 `AEB_Client_Networks = private`는 같은 사설 LAN의 Station/Hub 요청을 허용합니다.

1. [LG ThinQ Bridge 채널](https://bestow-regional.api.smartthings.com/invite/o3jVXddYOa2V)에 참여해 대상 Station/Hub에 드라이버를 설치합니다.
2. SmartThings 앱에서 기기 추가를 실행해 **LG ThinQ Bridge** 장치를 만듭니다.
3. 장치 설정에서 **Auto-discover(자동 찾기)를 끕니다.** 이 SPK는 mDNS 자동 발견을 광고하지 않으므로 수동 주소 방식을 사용해야 합니다.
4. AEB/Bridge 주소에는 `NAS_IP:8088`만 입력합니다. `http://` 또는 뒤쪽 `/`를 붙이지 않습니다.
5. [LG ThinQ PAT 발급 페이지](https://connect-pat.lgthinq.com/login)에서 발급한 **LG ThinQ PAT**를 드라이버 설정에 입력합니다.
6. Region은 `KR`로 선택합니다. AndroidEdgeBridge의 MQTT가 필요한 **Realtime Push/Beta 토글은 끄고** polling 방식으로 사용합니다. 드라이버 버전에 따라 설정 이름은 조금 다를 수 있습니다.
7. 저장한 뒤 잠시 기다리고 GUI의 **AEB Ping**과 **AEB 외부 전달** 수치가 증가하는지 확인합니다. 외부 전달의 실패/차단이 증가하면 이벤트 기록과 `AEB_Allowed_Hosts`를 확인합니다.

### ⚠️ PAT 두 종류를 혼동하지 마세요

| 구분 | LG ThinQ PAT | SmartThings PAT |
| --- | --- | --- |
| 입력 위치 | ThinQ Bridge **장치 설정** | NAS 패키지 설정 파일의 `SmartThings_Bearer_Token` |
| 용도 | LG 기기 목록·상태·제어 | `api.smartthings.com`으로 전달할 때만 사용 |
| 필수 여부 | ThinQ 연동에 **필요** | **선택 사항**, LG ThinQ PAT를 대신하지 않음 |

GUI의 **LAN 콜백 등록**은 `/api/register`를 쓰는 별도 LAN Trigger 계열 드라이버의 영속 등록만 보여줍니다. LG ThinQ Bridge는 ping/forward 요청형이므로 ThinQ 가전이 정상 등록되어도 이 목록은 0대일 수 있습니다.

## 🧩 일반 EdgeBridge Driver 설정

아래 절차는 ThinQ 수동 AEB가 아니라 Todd Austin 계열의 register/Hub callback 기능을 쓰는 Driver에 해당합니다.

1. Hub IP를 DHCP 예약으로 고정한 뒤 설정 파일에 `Hub_Client_Networks = <HUB_IP>/32`를 넣고 패키지를 재시작합니다. 기본값 `loopback`에서는 기존 `/api/register`와 Hub callback 계열 요청이 보안을 위해 `403`으로 차단됩니다. **ThinQ 수동 AEB만 사용한다면 이 값을 알 필요가 없습니다.**
2. 필요한 호환 Edge Driver 채널에 등록하고 대상 SmartThings Hub에 Driver를 설치합니다.
   - [Todd Austin 공유 프로젝트 채널](https://bestow-regional.api.smartthings.com/invite/d429RZv8m9lo)
   - [테스트/EdgeBridge Monitor 채널](https://bestow-regional.api.smartthings.com/invite/Q1jP7BqnNNlL)
3. SmartThings 앱에서 **기기 추가 → 주변 기기 검색**을 실행해 Driver 장치를 생성합니다.
4. 생성된 장치 설정에서 Driver가 요구하는 고유 이름, LAN 장치/앱 IP, Bridge Address를 입력합니다. Bridge Address는 `<NAS_LAN_IP>:8088`입니다.
5. NAS와 Hub뿐 아니라 메시지를 보내는 IoT 장치/서버도 가능하면 DHCP 예약으로 IP를 고정합니다.
6. DSM GUI에서 동작을 확인합니다. LAN Trigger/Motion/Presence처럼 LAN 장치 메시지를 Hub로 전달받는 Driver는 **LAN 콜백 등록** 목록이 채워집니다. Web Requestor, Online Status Monitor, EdgeBridge Monitor처럼 forward/ping만 쓰는 Driver는 등록 목록이 비어 있어도 정상이며 **요약** 지표와 **기록**으로 확인합니다.

Driver마다 설정 항목과 장치 생성 방식이 조금 다르므로 해당 upstream 저장소의 안내를 함께 확인하세요.

원본 프로젝트와 인터페이스 설명은 [toddaustin07/edgebridge](https://github.com/toddaustin07/edgebridge)를 참고하세요. 이 구현은 upstream commit `dc46d197ffdfa590d7691420a6b67e9cd4a4a6ae`, embedded version `1.2318101200`을 기준으로 검증했습니다.

## 🔒 반드시 적용할 네트워크 보안

> [!WARNING]
> **공유기에서 TCP 8088을 인터넷으로 포트 포워딩하지 마세요.** 이 브리지는 LAN 서비스입니다. 외부에서 필요하면 VPN으로 집 네트워크에 접속하세요.

DSM 방화벽 또는 `Allowed_Client_Networks`의 명시적 allowlist 중 최소 하나는 반드시 적용해 다음 출발지만 TCP 8088에 접근하도록 제한하세요.

- SmartThings Hub의 고정 IP
- 브리지로 메시지를 보내는 IoT 장치/서버 IP
- 상태 GUI를 볼 관리자 PC/휴대폰 IP

DSM에서는 **제어판 → 보안 → 방화벽 → 규칙 편집**에서 SmartThings Edge Bridge 또는 사용자 지정 TCP `8088` 규칙을 만들고, 위 IP의 허용 규칙을 일반 거부 규칙보다 위에 둡니다. Hub와 NAS가 서로 다른 VLAN이면 `Hub → NAS:8088`뿐 아니라 `NAS → Hub`의 Edge Driver 동적 TCP 포트도 VLAN 방화벽에서 허용해야 합니다.

기본 설정도 다음을 적용합니다.

- 사설·loopback·link-local 목적지로 `/api/forward` 요청 금지
- 외부 URL redirect를 최대 3회까지 매번 재검증하고 검증한 IP로 연결하며, origin이 바뀌면 body 요청을 차단하고 안전 목록 외 헤더(Authorization/Cookie/X-API-Key 등) 제거
- DNS 검사에 사용한 IP로 실제 연결을 고정
- 정확한 `https://api.smartthings.com` 호스트에만 PAT 추가
- PAT를 사용할 수 있는 클라이언트는 기본적으로 loopback뿐
- 등록 요청의 `hubaddr` IP가 실제 요청을 보낸 Hub IP와 같아야 함
- PAT, Authorization, 전체 URL query와 body를 이벤트 로그에 남기지 않음

GUI와 상태 API는 설정에서 허용한 LAN 클라이언트가 직접 접근할 수 있는 읽기 전용 화면이며, DSM 로그인 자체를 인증 수단으로 사용하지 않습니다. IP와 Edge ID는 화면/API에서 일부 마스킹됩니다.

## ⚙️ 설정 변경

설정 파일은 업그레이드 후에도 유지됩니다.

```text
/var/packages/smartthingsedgebridge/var/edgebridge.cfg
```

DSM **제어판 → 터미널 및 SNMP**에서 SSH를 잠시 켜고 접속한 뒤, 설정 파일 소유권을 유지하도록 패키지 사용자 권한으로 수정합니다. 완료 후 SSH를 다시 끄고 패키지 센터에서 서비스를 재시작합니다.

```sh
sudo -u smartthingsedgebridge vi /var/packages/smartthingsedgebridge/var/edgebridge.cfg
sudo chmod 600 /var/packages/smartthingsedgebridge/var/edgebridge.cfg
```

주요 항목:

```ini
[config]
Server_IP =
Server_Port = 8088

# 필요한 경우에만 입력
SmartThings_Bearer_Token =

# LG ThinQ Bridge 수동 주소 호환. 같은 사설 LAN 요청을 기본 허용.
AEB_Enabled = yes
AEB_Client_Networks = private
AEB_Allowed_Hosts = *.lgthinq.com,lgthinq.com

# register 및 ThinQ 외 범용 forward를 호출할 Hub 고정 IP. 해당 기능 사용 시 필요.
Hub_Client_Networks = 192.168.1.25/32

# PAT 자동 주입을 허용할 Hub 고정 IP. PAT 미사용 시 loopback 유지 가능.
Token_Client_Networks = 192.168.1.25/32

# private 또는 Hub/IoT/관리 단말 CIDR 목록
Allowed_Client_Networks = 192.168.1.25/32,192.168.1.40/32,192.168.1.50/32

forwarding_timeout = 5
hub_timeout = 5
Max_Registrations = 512
Max_Registrations_Per_Device = 16
Allow_Private_Forward_Targets = no
Dashboard_Enabled = yes
```

DSM 메인 메뉴 바로가기와 패키지 포트 규칙은 기본 포트 `8088`을 사용합니다. `Server_Port`를 바꾸면 새 주소를 직접 열고 DSM 방화벽 규칙도 수동으로 추가해야 합니다.

`SmartThings_Bearer_Token`은 선택 사항이며 **LG ThinQ PAT가 아닙니다.** 필요할 때는 [SmartThings PAT 생성 페이지](https://account.smartthings.com/tokens)에서 필요한 최소 scope만 선택하고 [공식 인증 안내](https://developer.smartthings.com/docs/getting-started/authorization-and-permissions)를 따라 만든 뒤, 설정 파일의 토큰과 `Token_Client_Networks=<Hub_IP>/32`를 함께 갱신하고 패키지를 재시작합니다. 새 PAT는 24시간 후 만료되므로 계속 사용할 경우 토큰을 교체하고 매번 재시작해야 합니다. 장기 연동용 Service Integration은 이 패키지에 토큰만 넣어 바꾸는 drop-in 옵션이 아니라 별도 인증 코드 개발이 필요한 대안입니다. GUI의 “설정됨”은 문자열이 존재한다는 뜻일 뿐 유효성을 검증한 결과가 아닙니다. `401` 또는 forward 실패가 보이면 만료부터 확인하세요.

## 🔌 호환 API와 AEB 범위

```text
GET|POST /api/ping
GET|POST|PUT|DELETE /api/forward?url=<HTTP(S) URL>
POST|DELETE /api/register?devaddr=<장치 IP>&hubaddr=<Hub IP:포트>&edgeid=<UUID>
```

ThinQ 수동 AEB 호환 범위는 LG ThinQ Bridge에서 관찰된 최소 HTTP 표면인 ping과 LG API forward입니다. 기본적으로 `*.lgthinq.com`과 `lgthinq.com` HTTPS 목적지만 허용합니다. 구현 기준과 관찰된 호출 흐름은 [LG ThinQ AEB Relay](https://github.com/efirlus/lgthinq-aeb-relay)를 참고하세요.

이 SPK에는 `_edgebridge._tcp` **mDNS 자동 발견**과 AEB의 **MQTT Realtime Push**가 포함되지 않습니다. 따라서 ThinQ Driver의 Auto-discover와 Realtime Push를 끄고 수동 주소·polling으로 사용해야 합니다. 자동 발견, MQTT, redirect/callback 등 더 넓은 AEB 호환이 필요하면 [공식 AndroidEdgeBridge](https://aeb.dothesmartthings.com/) 또는 Synology Container Manager용 [WooBooung edgebridge-aeb Docker](https://github.com/WooBooung/edgebridge)를 사용하세요.

원본의 정상 wire 동작을 유지하면서 다음 안전 변경이 있습니다.

- `/api/ping`은 정확한 경로의 GET/POST에 AEB 호환 상태 JSON을 반환
- `hubaddr`는 등록 요청의 실제 peer IP와 일치해야 함
- private forwarding target은 기본 차단
- redirect는 최대 3회까지 각 hop을 다시 검증하고 DNS pinning한 뒤 안전하게 추적
- 일반 Todd 호환 요청은 HTTP 200에서만 body를 반환하고, ThinQ AEB 요청은 LG API의 status/body를 그대로 전달
- 요청·응답 크기, 동시 worker, socket/outbound timeout을 제한
- 손상된 `.registrations`는 삭제하지 않고 timestamp가 붙은 파일로 격리

## 🗂️ 데이터와 로그

| 경로 | 용도 |
| --- | --- |
| `/var/packages/smartthingsedgebridge/var/edgebridge.cfg` | 설정 파일 (업그레이드 후 유지) |
| `/var/packages/smartthingsedgebridge/var/.registrations` | LAN 콜백 영속 등록 (Todd 원본 호환 JSONL, 원자적 교체) |
| `/var/packages/smartthingsedgebridge/var/edgebridge.log` | 애플리케이션 로그 |
| `/var/packages/smartthingsedgebridge/var/launcher.log` | 런처 로그 |

애플리케이션 로그는 파일당 2 MiB, 백업 3개로 회전합니다.

## 🛠️ 소스에서 빌드

Windows PowerShell:

```powershell
./tools/build.ps1
```

Linux/macOS:

```sh
./tools/build.sh
```

결과:

```text
dist/smartthingsedgebridge-1.1.0-105-noarch.spk
dist/SHA256SUMS
```

빌드기는 outer SPK와 `package.tgz`의 필수 파일, 실행 권한, JSON 설정을 검증합니다. 공개 배포용 정식 빌드에는 대상 DSM 버전에 맞는 [Synology pkgscripts-ng](https://github.com/SynologyOpenSource/pkgscripts-ng) 툴킷 사용을 권장합니다. 현재 제공 산출물은 unsigned이므로 수동 설치 시 제3자 패키지 경고가 나타나는 것이 정상입니다.

## ✅ 테스트

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
node --check src/edgebridge/static/app.js
python tools/build_spk.py --root . --version 1.1.0-105
```

현재 자동 테스트는 AEB GET/POST ping, Station IP 미설정 상태의 LG HTTPS GET/POST/PUT/DELETE forward, LG host allowlist·HTTP·suffix confusion·redirect 차단, 오류 status/body 보존, 등록·삭제·재시작 영속화, PAT exact-host 및 client 제한, Hub 전달, body/절대 deadline, cross-origin 비밀 제거와 body 차단을 포함합니다.

## 📜 라이선스와 출처

- 프로젝트 라이선스: [Apache License 2.0](LICENSE)
- Upstream attribution: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- 원본 EdgeBridge: Copyright 2021–2023 Todd Austin, Apache-2.0

---

<div align="center">

<img src="packaging/icons/icon-32.png" width="24" alt="">

<sub>**SmartThings Edge Bridge for Synology DSM** · [toddaustin07/edgebridge](https://github.com/toddaustin07/edgebridge) 기반</sub>

</div>
