(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const $$ = (selector) => document.querySelectorAll(selector);
  const state = {
    previousMetrics: {},
    timer: null,
    loading: false,
    endpoint: "",
    lastData: null,
    offline: false
  };

  /* ---------- Internationalization ---------- */

  const LANG_KEY = "edgebridge-lang";
  const LANGS = ["ko", "en", "ja", "zh"];
  const LOCALES = { ko: "ko-KR", en: "en-US", ja: "ja-JP", zh: "zh-CN" };
  const LANG_NAMES = { ko: "한국어", en: "English", ja: "日本語", zh: "中文" };
  let memoryLang = null; // localStorage가 막힌 환경에서도 세션 동안 선택을 유지한다.

  const I18N = {
    ko: {
      skip: "본문으로 건너뛰기",
      checking: "연결 확인 중",
      refresh: "지금 새로고침",
      language: "언어 변경",
      themeToDark: "다크 모드로 전환",
      themeToLight: "라이트 모드로 전환",
      statusChecking: "서비스 확인 중",
      heroChecking: "브리지 상태를 확인하고 있습니다",
      heroCheckingSummary: "상태 API에서 최신 정보를 불러오고 있습니다.",
      labelOnline: "서비스 온라인",
      labelOnlineNoAeb: "온라인 · AEB 꺼짐",
      labelDegraded: "확인이 필요한 상태",
      labelOffline: "서비스 연결 실패",
      titleAebOn: "ThinQ 수동 AEB HTTP 경로가 활성화되었습니다",
      summaryAebOn: "아래 주소를 입력한 뒤 실제 연결은 AEB Ping과 외부 전달 수치가 증가하는지 확인하세요.",
      titleAebOff: "일반 EdgeBridge만 실행 중입니다",
      summaryAebOff: "ThinQ Bridge를 사용하려면 설정 파일에서 AEB_Enabled를 yes로 바꾸고 패키지를 재시작하세요.",
      titleStorage: "영속 저장소를 확인해 주세요",
      summaryStorage: "브리지는 실행 중이지만 등록 정보 파일을 격리했거나 저장에 실패한 기록이 있습니다.",
      titleOffline: "브리지에 연결할 수 없습니다",
      summaryOffline: "패키지가 실행 중인지, NAS 방화벽과 TCP 8088 설정을 확인해 주세요.",
      endpointLabel: "AEB 수동 주소 · http:// 제외",
      copy: "복사",
      copied: "AEB 수동 주소를 복사했습니다.",
      summary: "요약",
      uptime: "가동 시간",
      startedChecking: "시작 시각 확인 중",
      startedAt: "{t} 시작",
      updatedAt: "{t} 갱신",
      disconnected: "연결 끊김",
      aebPing: "AEB Ping",
      aebPingDesc: "ThinQ Bridge 연결 확인 요청",
      aebForward: "AEB 외부 전달",
      hubForward: "Hub 전달",
      failedBlocked: "실패 {f} · 차단 {b}",
      failedBlockedEmpty: "실패 — · 차단 —",
      failedOnly: "실패 {f}",
      failedEmpty: "실패 —",
      registrations: "LAN 콜백 등록",
      loading: "상태를 불러오는 중입니다.",
      privacyNote: "ThinQ 기기 수가 아닙니다. /api/register를 사용하는 LAN 콜백만 표시되므로 ThinQ Bridge 사용 중 0대여도 정상입니다. 주소와 Edge ID는 일부 마스킹됩니다.",
      emptyRegistrations: "등록된 LAN 콜백이 없습니다. ThinQ 기기 수와 무관하므로 0대여도 정상입니다.",
      history: "기록",
      waitingEvents: "새 이벤트를 기다리는 중입니다.",
      runtime: "실행 환경",
      dNas: "NAS",
      dListen: "수신 주소",
      dClients: "허용 클라이언트",
      dAebCompat: "AEB 수동 호환",
      dAebPolicy: "AEB 정책",
      dPat: "SmartThings PAT (선택)",
      dStorage: "영속 저장소",
      dVersion: "패키지 / Upstream",
      privateLan: "사설 LAN 대역",
      hubLocked: "범용 Hub API 잠금",
      hubPrefix: "Hub {v}",
      aebReady: "준비됨 · 수동 주소 방식",
      aebOff: "꺼짐",
      privateLanShort: "사설 LAN",
      notSet: "미설정",
      lgHostsOnly: "LG 호스트만",
      patSet: "설정됨 · 유효성 미검증",
      patUnset: "설정 안 됨",
      storageOk: "정상 · 원자적 저장",
      storageCheck: "확인 필요",
      security: "LAN 전용 서비스",
      securityBody: "공유기에서 TCP 8088을 인터넷으로 포트 포워딩하지 마세요. 원격 접속은 VPN을 사용하고, DSM 방화벽에서 Hub와 필요한 IoT 장치만 허용하는 구성이 안전합니다.",
      footerUpstream: "Upstream 프로젝트",
      noRecord: "기록 없음",
      uptimeDH: "{d}일 {h}시간",
      uptimeHM: "{h}시간 {m}분",
      uptimeM: "{m}분",
      events: {
        "service.started": "브리지 서비스를 시작했습니다.",
        "state.quarantined": "등록 정보 파일이 손상되어 격리했습니다.",
        "aeb.blocked": "허용되지 않은 ThinQ/AEB 외부 전달 요청을 차단했습니다.",
        "registration.saved": "Edge 장치 등록을 추가하거나 갱신했습니다.",
        "registration.deleted": "Edge 장치 등록을 삭제했습니다.",
        "registration.limit": "최대 등록 수에 도달했습니다.",
        "registration.scrubbed": "연속 전달 실패로 오래된 등록을 정리했습니다.",
        "storage.save_failed": "등록 정보를 저장하지 못했습니다.",
        "forward.failed": "외부 요청 전달에 실패했습니다.",
        "forward.sent": "외부 대상에 {method} 요청을 전달했습니다.",
        "forward.status": "외부 대상 응답 상태는 {status}입니다.",
        "aeb.forwarded": "LG ThinQ API에 {method} 요청을 전달했습니다.",
        "device.hub_timeout": "요청 제한 시간 안에 일부 Hub 전달을 마치지 못했습니다.",
        "device.processed": "등록된 LAN 장치 메시지를 처리했습니다.",
        "device.failed": "LAN 장치 메시지를 Hub에 전달하지 못했습니다."
      }
    },
    en: {
      skip: "Skip to content",
      checking: "Checking connection",
      refresh: "Refresh now",
      language: "Change language",
      themeToDark: "Switch to dark mode",
      themeToLight: "Switch to light mode",
      statusChecking: "Checking service",
      heroChecking: "Checking bridge status",
      heroCheckingSummary: "Fetching the latest information from the status API.",
      labelOnline: "Service online",
      labelOnlineNoAeb: "Online · AEB off",
      labelDegraded: "Needs attention",
      labelOffline: "Connection failed",
      titleAebOn: "ThinQ manual AEB HTTP path is active",
      summaryAebOn: "Enter the address below, then confirm the connection by watching AEB Ping and forward counts increase.",
      titleAebOff: "Only the generic EdgeBridge is running",
      summaryAebOff: "To use ThinQ Bridge, set AEB_Enabled to yes in the config file and restart the package.",
      titleStorage: "Check the persistent storage",
      summaryStorage: "The bridge is running, but a registration file was quarantined or a save failure was recorded.",
      titleOffline: "Cannot reach the bridge",
      summaryOffline: "Check that the package is running and review the NAS firewall and TCP 8088 settings.",
      endpointLabel: "AEB manual address · no http://",
      copy: "Copy",
      copied: "AEB manual address copied.",
      summary: "Summary",
      uptime: "Uptime",
      startedChecking: "Checking start time",
      startedAt: "Started {t}",
      updatedAt: "Updated {t}",
      disconnected: "Disconnected",
      aebPing: "AEB Ping",
      aebPingDesc: "ThinQ Bridge connectivity checks",
      aebForward: "AEB forwards",
      hubForward: "Hub deliveries",
      failedBlocked: "Failed {f} · Blocked {b}",
      failedBlockedEmpty: "Failed — · Blocked —",
      failedOnly: "Failed {f}",
      failedEmpty: "Failed —",
      registrations: "LAN callback registrations",
      loading: "Loading status…",
      privacyNote: "This is not the number of ThinQ appliances. Only LAN callbacks using /api/register appear here, so 0 is normal while using ThinQ Bridge. Addresses and Edge IDs are partially masked.",
      emptyRegistrations: "No LAN callbacks are registered. This is unrelated to ThinQ appliances, so 0 is normal.",
      history: "History",
      waitingEvents: "Waiting for new events.",
      runtime: "Runtime",
      dNas: "NAS",
      dListen: "Listen address",
      dClients: "Allowed clients",
      dAebCompat: "AEB manual compat",
      dAebPolicy: "AEB policy",
      dPat: "SmartThings PAT (optional)",
      dStorage: "Persistent storage",
      dVersion: "Package / Upstream",
      privateLan: "Private LAN ranges",
      hubLocked: "Generic hub API locked",
      hubPrefix: "Hub {v}",
      aebReady: "Ready · manual address",
      aebOff: "Off",
      privateLanShort: "Private LAN",
      notSet: "Not set",
      lgHostsOnly: "LG hosts only",
      patSet: "Set · not validated",
      patUnset: "Not set",
      storageOk: "Healthy · atomic writes",
      storageCheck: "Needs review",
      security: "LAN-only service",
      securityBody: "Do not port-forward TCP 8088 to the internet on your router. Use a VPN for remote access, and allow only the hub and required IoT devices in the DSM firewall.",
      footerUpstream: "Upstream project",
      noRecord: "No record",
      uptimeDH: "{d}d {h}h",
      uptimeHM: "{h}h {m}m",
      uptimeM: "{m}m",
      events: {
        "service.started": "Bridge service started.",
        "state.quarantined": "A corrupted registration file was quarantined.",
        "aeb.blocked": "Blocked a ThinQ/AEB forward request to a disallowed destination.",
        "registration.saved": "Added or updated an Edge device registration.",
        "registration.deleted": "Deleted an Edge device registration.",
        "registration.limit": "Reached the maximum number of registrations.",
        "registration.scrubbed": "Removed a stale registration after repeated delivery failures.",
        "storage.save_failed": "Failed to save registrations.",
        "forward.failed": "Failed to forward an external request.",
        "forward.sent": "Forwarded a {method} request to an external target.",
        "forward.status": "External target responded with status {status}.",
        "aeb.forwarded": "Forwarded a {method} request to the LG ThinQ API.",
        "device.hub_timeout": "Some hub deliveries did not finish within the request deadline.",
        "device.processed": "Processed a message from a registered LAN device.",
        "device.failed": "Failed to deliver a LAN device message to the hub."
      }
    },
    ja: {
      skip: "本文へスキップ",
      checking: "接続確認中",
      refresh: "今すぐ更新",
      language: "言語を変更",
      themeToDark: "ダークモードに切り替え",
      themeToLight: "ライトモードに切り替え",
      statusChecking: "サービス確認中",
      heroChecking: "ブリッジの状態を確認しています",
      heroCheckingSummary: "ステータスAPIから最新情報を取得しています。",
      labelOnline: "サービスオンライン",
      labelOnlineNoAeb: "オンライン · AEBオフ",
      labelDegraded: "要確認の状態",
      labelOffline: "接続に失敗",
      titleAebOn: "ThinQ手動AEB HTTP経路が有効です",
      summaryAebOn: "下のアドレスを入力し、AEB Pingと外部転送の数値が増えるかで実際の接続を確認してください。",
      titleAebOff: "汎用EdgeBridgeのみ実行中です",
      summaryAebOff: "ThinQ Bridgeを使うには設定ファイルのAEB_Enabledをyesにしてパッケージを再起動してください。",
      titleStorage: "永続ストレージを確認してください",
      summaryStorage: "ブリッジは動作していますが、登録ファイルの隔離または保存失敗の記録があります。",
      titleOffline: "ブリッジに接続できません",
      summaryOffline: "パッケージの実行状態とNASのファイアウォール、TCP 8088設定を確認してください。",
      endpointLabel: "AEB手動アドレス · http://なし",
      copy: "コピー",
      copied: "AEB手動アドレスをコピーしました。",
      summary: "概要",
      uptime: "稼働時間",
      startedChecking: "開始時刻を確認中",
      startedAt: "{t} 開始",
      updatedAt: "{t} 更新",
      disconnected: "接続が切断されました",
      aebPing: "AEB Ping",
      aebPingDesc: "ThinQ Bridge接続確認リクエスト",
      aebForward: "AEB外部転送",
      hubForward: "Hub転送",
      failedBlocked: "失敗 {f} · 遮断 {b}",
      failedBlockedEmpty: "失敗 — · 遮断 —",
      failedOnly: "失敗 {f}",
      failedEmpty: "失敗 —",
      registrations: "LANコールバック登録",
      loading: "状態を読み込んでいます。",
      privacyNote: "ThinQ家電の台数ではありません。/api/registerを使うLANコールバックのみ表示されるため、ThinQ Bridge使用中に0件でも正常です。アドレスとEdge IDは一部マスクされます。",
      emptyRegistrations: "登録済みのLANコールバックはありません。ThinQ家電の台数とは無関係のため、0件でも正常です。",
      history: "履歴",
      waitingEvents: "新しいイベントを待っています。",
      runtime: "実行環境",
      dNas: "NAS",
      dListen: "待受アドレス",
      dClients: "許可クライアント",
      dAebCompat: "AEB手動互換",
      dAebPolicy: "AEBポリシー",
      dPat: "SmartThings PAT（任意）",
      dStorage: "永続ストレージ",
      dVersion: "パッケージ / Upstream",
      privateLan: "プライベートLAN帯域",
      hubLocked: "汎用Hub APIロック",
      hubPrefix: "Hub {v}",
      aebReady: "準備完了 · 手動アドレス方式",
      aebOff: "オフ",
      privateLanShort: "プライベートLAN",
      notSet: "未設定",
      lgHostsOnly: "LGホストのみ",
      patSet: "設定済み · 未検証",
      patUnset: "未設定",
      storageOk: "正常 · アトミック保存",
      storageCheck: "要確認",
      security: "LAN専用サービス",
      securityBody: "ルーターでTCP 8088をインターネットへポート転送しないでください。リモートアクセスにはVPNを使い、DSMファイアウォールでHubと必要なIoTデバイスのみ許可する構成が安全です。",
      footerUpstream: "アップストリーム",
      noRecord: "記録なし",
      uptimeDH: "{d}日{h}時間",
      uptimeHM: "{h}時間{m}分",
      uptimeM: "{m}分",
      events: {
        "service.started": "ブリッジサービスを開始しました。",
        "state.quarantined": "破損した登録ファイルを隔離しました。",
        "aeb.blocked": "許可されていないThinQ/AEB外部転送リクエストをブロックしました。",
        "registration.saved": "Edgeデバイス登録を追加または更新しました。",
        "registration.deleted": "Edgeデバイス登録を削除しました。",
        "registration.limit": "登録数の上限に達しました。",
        "registration.scrubbed": "連続した転送失敗により古い登録を整理しました。",
        "storage.save_failed": "登録情報を保存できませんでした。",
        "forward.failed": "外部リクエストの転送に失敗しました。",
        "forward.sent": "外部ターゲットに{method}リクエストを転送しました。",
        "forward.status": "外部ターゲットの応答ステータスは{status}です。",
        "aeb.forwarded": "LG ThinQ APIに{method}リクエストを転送しました。",
        "device.hub_timeout": "リクエスト期限内に一部のHub転送が完了しませんでした。",
        "device.processed": "登録済みLANデバイスのメッセージを処理しました。",
        "device.failed": "LANデバイスのメッセージをHubに転送できませんでした。"
      }
    },
    zh: {
      skip: "跳到正文",
      checking: "正在检查连接",
      refresh: "立即刷新",
      language: "更改语言",
      themeToDark: "切换到深色模式",
      themeToLight: "切换到浅色模式",
      statusChecking: "正在检查服务",
      heroChecking: "正在检查桥接状态",
      heroCheckingSummary: "正在从状态 API 获取最新信息。",
      labelOnline: "服务在线",
      labelOnlineNoAeb: "在线 · AEB 已关闭",
      labelDegraded: "需要检查",
      labelOffline: "连接失败",
      titleAebOn: "ThinQ 手动 AEB HTTP 通道已启用",
      summaryAebOn: "输入下方地址后，通过 AEB Ping 和外部转发计数是否增加来确认实际连接。",
      titleAebOff: "仅通用 EdgeBridge 正在运行",
      summaryAebOff: "要使用 ThinQ Bridge，请在配置文件中将 AEB_Enabled 设为 yes 并重启套件。",
      titleStorage: "请检查持久存储",
      summaryStorage: "桥接正在运行，但注册文件曾被隔离或有保存失败的记录。",
      titleOffline: "无法连接到桥接",
      summaryOffline: "请确认套件正在运行，并检查 NAS 防火墙和 TCP 8088 设置。",
      endpointLabel: "AEB 手动地址 · 不含 http://",
      copy: "复制",
      copied: "已复制 AEB 手动地址。",
      summary: "摘要",
      uptime: "运行时间",
      startedChecking: "正在确认启动时间",
      startedAt: "{t} 启动",
      updatedAt: "{t} 更新",
      disconnected: "连接已断开",
      aebPing: "AEB Ping",
      aebPingDesc: "ThinQ Bridge 连接检查请求",
      aebForward: "AEB 外部转发",
      hubForward: "Hub 转发",
      failedBlocked: "失败 {f} · 拦截 {b}",
      failedBlockedEmpty: "失败 — · 拦截 —",
      failedOnly: "失败 {f}",
      failedEmpty: "失败 —",
      registrations: "LAN 回调注册",
      loading: "正在加载状态。",
      privacyNote: "这不是 ThinQ 家电数量。此处仅显示使用 /api/register 的 LAN 回调，因此使用 ThinQ Bridge 时为 0 也属正常。地址和 Edge ID 会部分打码。",
      emptyRegistrations: "没有已注册的 LAN 回调。这与 ThinQ 家电数量无关，为 0 也属正常。",
      history: "记录",
      waitingEvents: "正在等待新事件。",
      runtime: "运行环境",
      dNas: "NAS",
      dListen: "监听地址",
      dClients: "允许的客户端",
      dAebCompat: "AEB 手动兼容",
      dAebPolicy: "AEB 策略",
      dPat: "SmartThings PAT（可选）",
      dStorage: "持久存储",
      dVersion: "套件 / Upstream",
      privateLan: "私有局域网网段",
      hubLocked: "通用 Hub API 已锁定",
      hubPrefix: "Hub {v}",
      aebReady: "已就绪 · 手动地址方式",
      aebOff: "已关闭",
      privateLanShort: "私有局域网",
      notSet: "未设置",
      lgHostsOnly: "仅 LG 主机",
      patSet: "已设置 · 未验证",
      patUnset: "未设置",
      storageOk: "正常 · 原子写入",
      storageCheck: "需要检查",
      security: "仅限局域网服务",
      securityBody: "请勿在路由器上将 TCP 8088 端口转发到互联网。远程访问请使用 VPN，并在 DSM 防火墙中仅允许 Hub 和所需的 IoT 设备。",
      footerUpstream: "上游项目",
      noRecord: "无记录",
      uptimeDH: "{d}天{h}小时",
      uptimeHM: "{h}小时{m}分钟",
      uptimeM: "{m}分钟",
      events: {
        "service.started": "桥接服务已启动。",
        "state.quarantined": "已隔离损坏的注册文件。",
        "aeb.blocked": "已拦截发往未允许目标的 ThinQ/AEB 转发请求。",
        "registration.saved": "已添加或更新 Edge 设备注册。",
        "registration.deleted": "已删除 Edge 设备注册。",
        "registration.limit": "已达到最大注册数。",
        "registration.scrubbed": "因连续转发失败，已清理过期注册。",
        "storage.save_failed": "无法保存注册信息。",
        "forward.failed": "外部请求转发失败。",
        "forward.sent": "已向外部目标转发 {method} 请求。",
        "forward.status": "外部目标响应状态为 {status}。",
        "aeb.forwarded": "已向 LG ThinQ API 转发 {method} 请求。",
        "device.hub_timeout": "部分 Hub 转发未能在请求时限内完成。",
        "device.processed": "已处理已注册 LAN 设备的消息。",
        "device.failed": "未能将 LAN 设备消息转发到 Hub。"
      }
    }
  };

  function detectLang() {
    const nav = (navigator.language || "en").toLowerCase();
    if (nav.startsWith("ko")) return "ko";
    if (nav.startsWith("ja")) return "ja";
    if (nav.startsWith("zh")) return "zh";
    return "en";
  }

  function storedLang() {
    try {
      const lang = localStorage.getItem(LANG_KEY);
      if (LANGS.includes(lang)) return lang;
    } catch (_error) {
      /* memoryLang 폴백 사용 */
    }
    return memoryLang;
  }

  function activeLang() {
    return storedLang() || detectLang();
  }

  function fmt(template, params) {
    return template.replace(/\{(\w+)\}/g, (match, key) =>
      params && params[key] !== undefined ? String(params[key]) : match
    );
  }

  function t(key) {
    const lang = activeLang();
    return (I18N[lang] && I18N[lang][key]) || I18N.ko[key] || key;
  }

  function eventText(event) {
    const lang = activeLang();
    const events = (I18N[lang] && I18N[lang].events) || {};
    const template = event.code && (events[event.code] || I18N.ko.events[event.code]);
    if (!template) return event.message;
    return fmt(template, event.params || {});
  }

  function applyLanguage() {
    const lang = activeLang();
    document.documentElement.lang = lang;
    $$("[data-i18n]").forEach((element) => {
      element.textContent = t(element.getAttribute("data-i18n"));
    });
    $$('[data-action="refresh"]').forEach((button) => {
      button.setAttribute("aria-label", t("refresh"));
      button.title = t("refresh");
    });
    $$('[data-action="language"]').forEach((button) => {
      button.setAttribute("aria-label", t("language"));
      button.title = t("language");
    });
    applyTheme();
    if (state.lastData) {
      renderStatus(state.lastData);
    } else if (state.offline) {
      renderOffline(null);
    }
  }

  function cycleLanguage() {
    const next = LANGS[(LANGS.indexOf(activeLang()) + 1) % LANGS.length];
    memoryLang = next;
    try {
      localStorage.setItem(LANG_KEY, next);
    } catch (_error) {
      /* 저장이 막혀도 memoryLang으로 이 세션에서는 유지된다. */
    }
    applyLanguage();
    showToast(LANG_NAMES[next]);
  }

  /* ---------- Theme (One UI 라이트/다크 전환) ---------- */

  const THEME_KEY = "edgebridge-theme";
  const THEME_COLORS = { light: "#f2f4f8", dark: "#0b0c0e" };
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
  let memoryTheme = null; // localStorage가 막힌 환경에서도 세션 동안 선택을 유지한다.

  function storedTheme() {
    try {
      const theme = localStorage.getItem(THEME_KEY);
      if (theme === "dark" || theme === "light") return theme;
    } catch (_error) {
      /* 아래 memoryTheme 폴백 사용 */
    }
    return memoryTheme;
  }

  function activeTheme() {
    return storedTheme() || (darkQuery.matches ? "dark" : "light");
  }

  function applyTheme() {
    const forced = storedTheme();
    const theme = activeTheme();
    if (forced) {
      document.documentElement.setAttribute("data-theme", forced);
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
    const nextLabel = theme === "dark" ? t("themeToLight") : t("themeToDark");
    const icon = theme === "dark" ? "#i-sun" : "#i-moon";
    $$('[data-action="theme"]').forEach((button) => {
      button.setAttribute("aria-label", nextLabel);
      button.title = nextLabel;
      const use = button.querySelector("use");
      if (use) {
        use.setAttribute("href", icon);
        // 구형 WebKit은 href 대신 xlink:href만 인식한다.
        use.setAttributeNS("http://www.w3.org/1999/xlink", "xlink:href", icon);
      }
    });
    // 수동 지정 시에는 미디어 조건과 무관하게 브라우저 크롬 색을 통일한다.
    $$('meta[name="theme-color"]').forEach((meta) => {
      const scheme = (meta.media || "").includes("dark") ? "dark" : "light";
      meta.setAttribute("content", THEME_COLORS[forced || scheme]);
    });
  }

  function toggleTheme() {
    const next = activeTheme() === "dark" ? "light" : "dark";
    memoryTheme = next;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (_error) {
      /* 저장이 막혀도 memoryTheme 덕분에 이 세션에서는 전환이 유지된다. */
    }
    applyTheme();
  }

  /* ---------- Formatting ---------- */

  function formatNumber(value) {
    return new Intl.NumberFormat(LOCALES[activeLang()]).format(Number(value || 0));
  }

  function formatUptime(totalSeconds) {
    let seconds = Math.max(0, Number(totalSeconds || 0));
    const days = Math.floor(seconds / 86400);
    seconds %= 86400;
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    if (days) return fmt(t("uptimeDH"), { d: days, h: hours });
    if (hours) return fmt(t("uptimeHM"), { h: hours, m: minutes });
    return fmt(t("uptimeM"), { m: minutes });
  }

  function formatDate(value, withDate) {
    if (!value) return t("noRecord");
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return t("noRecord");
    return new Intl.DateTimeFormat(LOCALES[activeLang()], {
      month: withDate ? "2-digit" : undefined,
      day: withDate ? "2-digit" : undefined,
      hour: "2-digit",
      minute: "2-digit",
      second: withDate ? undefined : "2-digit",
      hour12: false
    }).format(date);
  }

  function setText(id, value) {
    const element = $(id);
    if (element) element.textContent = value;
  }

  function setUpdated(value) {
    $$("[data-updated-at]").forEach((element) => {
      element.textContent = value;
    });
  }

  function setMetric(id, value, key) {
    const element = $(id);
    if (!element) return;
    const next = String(value);
    if (state.previousMetrics[key] !== undefined && state.previousMetrics[key] !== next) {
      element.classList.remove("bump");
      void element.offsetWidth;
      element.classList.add("bump");
    }
    state.previousMetrics[key] = next;
    element.textContent = next;
  }

  /* ---------- Rendering ---------- */

  function applyStatus(kind, label, title, summary) {
    const dot = $("status-dot");
    if (dot) dot.className = `status-dot ${kind}`;
    setText("status-label", label);
    $("hero-icon").className = `hero-badge ${kind}`;
    setText("status-title", title);
    setText("status-summary", summary);
  }

  function renderStatus(data) {
    state.lastData = data;
    state.offline = false;
    const status = data.service.status;
    const aebEnabled = data.configuration.aebEnabled !== false;
    if (status === "online") {
      applyStatus(
        aebEnabled ? "online" : "degraded",
        aebEnabled ? t("labelOnline") : t("labelOnlineNoAeb"),
        aebEnabled ? t("titleAebOn") : t("titleAebOff"),
        aebEnabled ? t("summaryAebOn") : t("summaryAebOff")
      );
    } else {
      applyStatus("degraded", t("labelDegraded"), t("titleStorage"), t("summaryStorage"));
    }

    const endpointHost = location.hostname || data.listen.lanAddress;
    const displayHost = endpointHost.includes(":") && !endpointHost.startsWith("[") ? `[${endpointHost}]` : endpointHost;
    state.endpoint = `${displayHost}:${data.listen.port}`;
    setText("endpoint-value", state.endpoint);
    setUpdated(fmt(t("updatedAt"), { t: formatDate(data.refreshedAt, false) }));

    setMetric("metric-uptime", formatUptime(data.service.uptimeSeconds), "uptime");
    setText("metric-started", fmt(t("startedAt"), { t: formatDate(data.service.startedAt, true) }));
    setMetric("metric-aeb-ping", formatNumber(data.metrics.aeb_ping), "aeb-ping");
    setMetric("metric-forwarded", formatNumber(data.metrics.aeb_forwarded), "aeb-forwarded");
    setText(
      "metric-forward-errors",
      fmt(t("failedBlocked"), {
        f: formatNumber(data.metrics.aeb_failed),
        b: formatNumber(data.metrics.aeb_blocked)
      })
    );
    setMetric("metric-hub", formatNumber(data.metrics.hub_deliveries), "hub");
    setText("metric-hub-errors", fmt(t("failedOnly"), { f: formatNumber(data.metrics.hub_failed) }));

    renderRegistrations(data.registrations);
    renderEvents(data.events);
    renderDetails(data);
  }

  function deviceCard(record) {
    const card = document.createElement("article");
    card.className = "card device-card";

    const badge = document.createElement("div");
    badge.className = "device-badge";
    badge.setAttribute("aria-hidden", "true");
    badge.innerHTML = '<svg width="22" height="22"><use href="#i-device"/></svg>';

    const info = document.createElement("div");
    info.className = "device-info";
    const name = document.createElement("strong");
    name.textContent = `${record.deviceAddress}${record.devicePort ? `:${record.devicePort}` : ""}`;
    const hub = document.createElement("span");
    hub.textContent = fmt(t("hubPrefix"), { v: `${record.hubAddress}:${record.hubPort}` });
    const edge = document.createElement("small");
    edge.textContent = record.edgeId;
    info.append(name, hub, edge);

    card.append(badge, info);
    return card;
  }

  function renderRegistrations(records) {
    const grid = $("device-grid");
    grid.replaceChildren();
    setText("registration-count", String(records.length));
    if (!records.length) {
      const empty = document.createElement("div");
      empty.className = "card device-empty";
      empty.textContent = t("emptyRegistrations");
      grid.appendChild(empty);
      return;
    }
    records.forEach((record) => grid.appendChild(deviceCard(record)));
  }

  function renderEvents(events) {
    const list = $("event-list");
    list.replaceChildren();
    if (!events.length) {
      const item = document.createElement("li");
      item.className = "event-placeholder";
      item.textContent = t("waitingEvents");
      list.appendChild(item);
      return;
    }
    events.forEach((event) => {
      const item = document.createElement("li");
      item.className = event.level || "info";
      const dot = document.createElement("span");
      dot.className = "event-dot";
      dot.setAttribute("aria-hidden", "true");
      const body = document.createElement("div");
      body.className = "event-body";
      const message = document.createElement("strong");
      message.textContent = eventText(event);
      const time = document.createElement("time");
      time.dateTime = event.at;
      time.textContent = formatDate(event.at, false);
      body.append(message, time);
      item.append(dot, body);
      list.appendChild(item);
    });
  }

  function renderDetails(data) {
    const config = data.configuration;
    setText("detail-hostname", `${data.service.hostname} · Python ${data.service.pythonVersion}`);
    setText("detail-listen", `${data.listen.bindAddress}:${data.listen.port}`);
    const lanNetworks = config.allowedClientNetworks === "private" ? t("privateLan") : config.allowedClientNetworks;
    const hubNetworks = config.hubClientNetworks === "loopback"
      ? t("hubLocked")
      : fmt(t("hubPrefix"), { v: config.hubClientNetworks });
    setText("detail-networks", `${lanNetworks} · ${hubNetworks}`);
    setText("detail-aeb", config.aebEnabled !== false ? t("aebReady") : t("aebOff"));
    const aebNetworks = config.aebClientNetworks === "private" ? t("privateLanShort") : (config.aebClientNetworks || t("notSet"));
    setText("detail-aeb-policy", `${aebNetworks} → ${config.aebAllowedHosts || t("lgHostsOnly")}`);
    setText("detail-token", config.smartThingsTokenConfigured ? t("patSet") : t("patUnset"));
    setText("detail-storage", data.storage.healthy ? t("storageOk") : t("storageCheck"));
    setText("detail-version", `${data.service.version} / ${data.service.upstreamVersion} (${data.service.upstreamCommit})`);
  }

  function renderOffline(error) {
    state.offline = true;
    applyStatus("offline", t("labelOffline"), t("titleOffline"), t("summaryOffline"));
    setUpdated(t("disconnected"));
    if (error) console.warn("Edge Bridge status fetch failed", error);
  }

  /* ---------- Refresh loop ---------- */

  async function refresh() {
    if (state.loading) return;
    state.loading = true;
    $$('[data-action="refresh"]').forEach((button) => button.classList.add("loading"));
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 4000);
    try {
      const response = await fetch("/api/admin/status", {
        cache: "no-store",
        headers: { Accept: "application/json" },
        signal: controller.signal
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      renderStatus(await response.json());
    } catch (error) {
      renderOffline(error);
    } finally {
      window.clearTimeout(timeout);
      state.loading = false;
      $$('[data-action="refresh"]').forEach((button) => button.classList.remove("loading"));
    }
  }

  function showToast(message) {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.add("visible");
    window.setTimeout(() => toast.classList.remove("visible"), 1800);
  }

  async function copyEndpoint() {
    if (!state.endpoint) return;
    try {
      await navigator.clipboard.writeText(state.endpoint);
    } catch (_error) {
      const input = document.createElement("textarea");
      input.value = state.endpoint;
      input.setAttribute("readonly", "");
      input.style.position = "fixed";
      input.style.opacity = "0";
      document.body.appendChild(input);
      input.select();
      document.execCommand("copy");
      input.remove();
    }
    showToast(t("copied"));
  }

  /* ---------- Expandable app bar ---------- */

  const appbar = $("appbar");
  const heroTitle = $("hero-title");

  function syncAppbar() {
    appbar.classList.toggle("scrolled", window.scrollY > 4);
    // 큰 제목이 상단 바 밑으로 사라지는 순간 좁은 형태로 전환한다.
    const condensed = heroTitle ? heroTitle.getBoundingClientRect().bottom < 58 : window.scrollY > 120;
    appbar.classList.toggle("condensed", condensed);
  }

  /* ---------- Init ---------- */

  $$('[data-action="refresh"]').forEach((button) => button.addEventListener("click", refresh));
  $$('[data-action="theme"]').forEach((button) => button.addEventListener("click", toggleTheme));
  $$('[data-action="language"]').forEach((button) => button.addEventListener("click", cycleLanguage));
  $("copy-endpoint").addEventListener("click", copyEndpoint);
  document.addEventListener("scroll", syncAppbar, { passive: true });
  window.addEventListener("resize", syncAppbar);
  if (typeof darkQuery.addEventListener === "function") {
    darkQuery.addEventListener("change", applyTheme);
  }
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
  applyLanguage();
  syncAppbar();
  refresh();
  state.timer = window.setInterval(refresh, 5000);
})();
