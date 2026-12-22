/* Bi-directional theme sync between MkDocs Material (/docs/, /docs/zh/)
 * and the main site's localStorage.theme (site/assets/theme.js). */
(function () {
  'use strict';

  function palettePayload(dark) {
    return JSON.stringify(dark ? {
      index: 1,
      color: {
        media: '(prefers-color-scheme: dark)',
        scheme: 'slate',
        primary: 'custom',
        accent: 'custom'
      }
    } : {
      index: 0,
      color: {
        media: '(prefers-color-scheme: light)',
        scheme: 'default',
        primary: 'custom',
        accent: 'custom'
      }
    });
  }

  function docsRootPrefix() {
    var path = location.pathname;
    var idx = path.indexOf('/docs/');
    if (idx !== -1) return path.slice(0, idx + 6);
    if (path.slice(-5) === '/docs') return path + '/';
    return '/docs/';
  }

  function persistTheme(dark) {
    var payload = palettePayload(dark);
    var root = docsRootPrefix();
    try {
      localStorage.setItem('theme', dark ? 'dark' : 'light');
      localStorage.setItem(root + '.__palette', payload);
      localStorage.setItem(root + 'zh/.__palette', payload);
    } catch (e) {}
  }

  function applyStoredTheme() {
    var saved = null;
    try { saved = localStorage.getItem('theme'); } catch (e) {}
    if (saved !== 'dark' && saved !== 'light') return;
    var desiredScheme = saved === 'dark' ? 'slate' : 'default';
    var current = document.body.getAttribute('data-md-color-scheme');
    if (current === desiredScheme) return;
    var input = document.querySelector('input[name="__palette"][data-md-color-scheme="' + desiredScheme + '"]');
    if (input) {
      input.checked = true;
      input.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
      document.body.setAttribute('data-md-color-scheme', desiredScheme);
    }
    persistTheme(saved === 'dark');
  }

  function watchPalette() {
    var form = document.querySelector('form[data-md-component="palette"]');
    if (!form) return;
    form.addEventListener('change', function (e) {
      var target = e.target;
      if (!target || target.name !== '__palette') return;
      var scheme = target.getAttribute('data-md-color-scheme');
      if (scheme === 'slate' || scheme === 'default') {
        persistTheme(scheme === 'slate');
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      applyStoredTheme();
      watchPalette();
    });
  } else {
    applyStoredTheme();
    watchPalette();
  }
})();
