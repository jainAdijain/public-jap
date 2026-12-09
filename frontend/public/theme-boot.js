/* Light, Dark or System (UI-4). Runs before the page draws, so a device set to Dark never
   flashes the light page while the app loads. It is a file, not an inline script, because the
   Content-Security-Policy allows scripts from this site only (IDEA-13). The key and the values
   are the ones src/theme.ts reads and writes; keep the two in step. */
;(function () {
  try {
    var t = window.localStorage.getItem('jap.theme')
    if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t)
  } catch (e) {
    /* storage blocked: follow the device, as System does */
  }
})()
