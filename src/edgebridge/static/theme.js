(function () {
  "use strict";
  // Runs before first paint (loaded without defer) so a saved theme choice
  // never flashes the opposite scheme. CSP forbids inline scripts, hence file.
  try {
    var theme = localStorage.getItem("edgebridge-theme");
    if (theme === "dark" || theme === "light") {
      document.documentElement.setAttribute("data-theme", theme);
    }
  } catch (error) {
    /* localStorage가 막힌 환경(사생활 보호 모드 등)에서는 시스템 테마를 따른다. */
  }
})();
