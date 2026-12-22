/* Theme switching, shared across landing, gallery, map, assistant, and synced
 * with MkDocs Material (/docs/ and /docs/zh/).
 *
 * Loaded as a blocking script in <head> so the stored theme is applied before
 * first paint (a deferred script would flash the light theme first). The
 * stylesheet also honours prefers-color-scheme on its own, so the site still
 * follows the OS with JavaScript disabled.
 */
(function () {
  'use strict';

  var root = document.documentElement;
  var media = window.matchMedia('(prefers-color-scheme: dark)');

  function stored() {
    try { return localStorage.getItem('theme'); } catch (e) { return null; }
  }

  function docsBase() {
    return location.pathname.replace(/[^/]*$/, '');
  }

  function syncDocsPalette(theme) {
    var dark = theme === 'dark';
    var payload = JSON.stringify(dark ? {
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
    var base = docsBase();
    try {
      localStorage.setItem(base + 'docs/.__palette', payload);
      localStorage.setItem(base + 'docs/zh/.__palette', payload);
    } catch (e) {}
  }

  var initial = stored();
  root.dataset.theme = initial || (media.matches ? 'dark' : 'light');
  if (initial === 'dark' || initial === 'light') {
    syncDocsPalette(initial);
  }

  // Follow the OS while the visitor hasn't made an explicit choice.
  function followSystem(e) {
    if (stored()) return;
    root.dataset.theme = e.matches ? 'dark' : 'light';
  }

  // MediaQueryList only gained addEventListener in Safari 14; the older
  // addListener is all Safari 13 and the Android WebViews of that era have,
  // and calling the missing one throws and takes the toggle wiring with it.
  if (media.addEventListener) {
    media.addEventListener('change', followSystem);
  } else if (media.addListener) {
    media.addListener(followSystem);
  }

  document.addEventListener('DOMContentLoaded', function () {
    var btn = document.getElementById('theme-toggle');
    if (!btn) return;

    function sync() {
      var dark = root.dataset.theme === 'dark';
      var isZh = (root.lang || '').toLowerCase().indexOf('zh') === 0;
      btn.setAttribute('aria-pressed', String(dark));
      var label = isZh
        ? (dark ? '切换至浅色主题' : '切换至深色主题')
        : (dark ? 'Switch to light theme' : 'Switch to dark theme');
      btn.setAttribute('aria-label', label);
      btn.title = label;
    }

    sync();

    btn.addEventListener('click', function () {
      var next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      root.dataset.theme = next;
      try { localStorage.setItem('theme', next); } catch (e) {}
      syncDocsPalette(next);
      sync();
    });

    window.addEventListener('svgcad:langchange', sync);
  });
})();
