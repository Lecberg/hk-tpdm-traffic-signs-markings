/* Reusable inline Leaflet mini-map for the dedicated Assistant page.
 *
 * Shares one lazy-loaded cell and icon cache across every inline map opened in
 * a chat session, renders the same zoom tiers as map.js (binned clusters, dots,
 * and SVG sign plates with direction ticks), and keeps scrollWheelZoom inactive
 * until clicked so scrolling the chat thread never gets trapped.
 */
(function () {
  'use strict';

  if (typeof window.L === 'undefined') return;

  var DOT_ZOOM = 15;
  var ICON_ZOOM = 17;
  var MAX_ICONS = 600;
  var BIN_PX = 84;
  var CELL_RETRY_MS = 1200;
  var HK_BOUNDS = [[22.1, 113.8], [22.65, 114.5]];
  var EXACT_CODE = /^TS\d+[A-Z]?$/;

  // ---- shared data cache ---------------------------------------------------

  var cellSize = 0.05;
  var cellIndex = {};
  var cellSplits = {};
  var cellCache = {};
  var cellPending = {};
  var indexPromise = null;

  var iconAvailable = null;
  var iconAspect = {};
  var iconsPromise = null;

  function fetchJson(path) {
    return fetch(path).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status + ' for ' + path);
      return r.json();
    });
  }

  function ensureIndex() {
    if (!indexPromise) {
      indexPromise = fetchJson('map-data/index.json').then(function (idx) {
        cellSize = idx.cell;
        cellIndex = idx.cells || {};
        cellSplits = idx.splits || {};
        return true;
      }).catch(function (err) {
        indexPromise = null;
        throw err;
      });
    }
    return indexPromise;
  }

  function ensureIcons() {
    if (!iconsPromise) {
      iconsPromise = fetchJson('map-icons/index.json').then(function (aspects) {
        iconAspect = aspects || {};
        iconAvailable = new Set(Object.keys(iconAspect));
        return true;
      }).catch(function () {
        iconAvailable = new Set();
        return false;
      });
    }
    return iconsPromise;
  }

  function fetchCell(key) {
    return fetch('map-data/' + key + '.json').then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status + ' for cell ' + key);
      return r.json();
    });
  }

  function loadCell(key) {
    if (cellCache[key]) return Promise.resolve(cellCache[key]);
    if (!cellPending[key]) {
      cellPending[key] = fetchCell(key)
        .catch(function () {
          return new Promise(function (resolve) { setTimeout(resolve, CELL_RETRY_MS); })
            .then(function () { return fetchCell(key); });
        })
        .then(function (rows) {
          cellCache[key] = rows;
          delete cellPending[key];
          return rows;
        }, function (err) {
          delete cellPending[key];
          throw err;
        });
    }
    return cellPending[key];
  }

  function cellKeysForBounds(b) {
    var keys = [];
    var x0 = Math.floor(b.getWest() / cellSize), x1 = Math.floor(b.getEast() / cellSize);
    var y0 = Math.floor(b.getSouth() / cellSize), y1 = Math.floor(b.getNorth() / cellSize);
    for (var x = x0; x <= x1; x++) {
      for (var y = y0; y <= y1; y++) {
        var key = x + '_' + y;
        if (!cellIndex[key]) continue;
        var split = cellSplits[key];
        if (!split) { keys.push(key); continue; }
        var sub = cellSize / split.n;
        var i0 = Math.max(0, Math.floor((b.getWest() - x * cellSize) / sub));
        var i1 = Math.min(split.n - 1, Math.floor((b.getEast() - x * cellSize) / sub));
        var j0 = Math.max(0, Math.floor((b.getSouth() - y * cellSize) / sub));
        var j1 = Math.min(split.n - 1, Math.floor((b.getNorth() - y * cellSize) / sub));
        for (var i = i0; i <= i1; i++) {
          for (var j = j0; j <= j1; j++) {
            var part = i + '-' + j;
            if (split.parts[part]) keys.push(key + '_' + part);
          }
        }
      }
    }
    return keys;
  }

  // ---- helpers -------------------------------------------------------------

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function escapeHtml(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function siteCode(c) {
    return String(c || '').toUpperCase().indexOf('TS') === 0
      ? 'TS_' + String(c).slice(2).toUpperCase()
      : String(c || '');
  }

  function compactCount(n) {
    if (n < 1000) return String(n);
    return (n / 1000).toFixed(n < 10000 ? 1 : 0).replace(/\.0$/, '') + 'k';
  }

  function formatKm(km) {
    return km < 1 ? Math.round(km * 1000) + ' m' : (Math.round(km * 10) / 10) + ' km';
  }

  function distanceKm(aLat, aLon, bLat, bLon) {
    var p1 = aLat * Math.PI / 180, p2 = bLat * Math.PI / 180;
    var dp = p2 - p1, dl = (bLon - aLon) * Math.PI / 180;
    var h = Math.sin(dp / 2) * Math.sin(dp / 2) +
      Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 6371.0088 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  function iconSize(zoom) {
    return zoom >= 19 ? 32 : zoom >= 18 ? 26 : 21;
  }

  function mapUrlFor(scope, place) {
    var params = new URLSearchParams();
    params.set('lat', String(Number(scope.center[0].toFixed(7))));
    params.set('lng', String(Number(scope.center[1].toFixed(7))));
    params.set('r', String(scope.radius_km || 0.5));
    if (scope.code) params.set('code', scope.code);
    if (place && (place.name_en || place.name_zh_hant)) {
      params.set('place', place.name_en || place.name_zh_hant);
    }
    return 'map.html?' + params.toString();
  }

  // ---- base map factory ----------------------------------------------------

  var landsDept = '&copy; <a href="https://portal.csdi.gov.hk/" target="_blank" rel="noopener noreferrer">Lands Department</a>';
  var cartoAttr = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener noreferrer">CARTO</a>';

  function hkLayer(path, zIndex) {
    return L.tileLayer('https://mapapi.geodata.gov.hk/gs/api/v1.0.0/xyz/' + path + '/wgs84/{z}/{x}/{y}.png', {
      maxZoom: 20, zIndex: zIndex, attribution: landsDept
    });
  }

  function cartoLayer(style) {
    return L.tileLayer('https://{s}.basemaps.cartocdn.com/' + style + '/{z}/{x}/{y}{r}.png', {
      maxZoom: 20, zIndex: 1, attribution: cartoAttr
    });
  }

  function attachBaseMap(canvas, center, zoom, language) {
    var map = L.map(canvas, {
      center: center,
      zoom: zoom,
      minZoom: 10,
      maxZoom: 20,
      maxBounds: HK_BOUNDS,
      preferCanvas: true,
      scrollWheelZoom: false
    });

    var baseLayers = {
      'Map': hkLayer('basemap', 1).addTo(map),
      'Satellite': hkLayer('imagery', 1),
      'Light': cartoLayer('light_nolabels'),
      'OpenStreetMap': L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 20, maxNativeZoom: 19, zIndex: 1,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>'
      })
    };

    var enLabels = hkLayer('label/hk/en', 5);
    var tcLabels = hkLayer('label/hk/tc', 5);
    if (language === 'zh-Hant') tcLabels.addTo(map); else enLabels.addTo(map);

    var overlays = {
      'Street names (EN)': enLabels,
      '街道名稱 (中文)': tcLabels
    };

    var layersControl = L.control.layers(baseLayers, overlays).addTo(map);
    L.DomEvent.off(layersControl.getContainer(), {
      mouseenter: layersControl._expandSafely,
      mouseleave: layersControl.collapse
    }, layersControl);
    map.off('click', L.Control.Layers.prototype.collapse, layersControl);
    map.on('click', function () { layersControl.collapse(); });

    map.attributionControl.setPrefix(false);
    map.attributionControl.addAttribution('Signs: <a href="https://data.gov.hk/en-data/dataset/hk-td-tis_16-traffic-aids-drawings-v2" target="_blank" rel="noopener noreferrer">TD</a>');

    // Enable wheel zoom only after clicking inside the map; release on leave.
    map.on('click', function () { map.scrollWheelZoom.enable(); });
    map.on('mouseout', function () { map.scrollWheelZoom.disable(); });

    return {
      map: map,
      setLabelLanguage: function (nextLang) {
        if (nextLang === 'zh-Hant') {
          if (map.hasLayer(enLabels)) map.removeLayer(enLabels);
          if (!map.hasLayer(tcLabels)) tcLabels.addTo(map);
        } else {
          if (map.hasLayer(tcLabels)) map.removeLayer(tcLabels);
          if (!map.hasLayer(enLabels)) enLabels.addTo(map);
        }
      }
    };
  }

  // ---- localized UI strings ------------------------------------------------

  var LABELS = {
    en: {
      recenter: 'Re-center',
      expand: 'Expand',
      compact: 'Compact',
      openFull: 'Open in Map tab ↗',
      loading: 'Loading signs…',
      loadError: 'Could not load map signs',
      partial: 'Some signs could not be loaded — pan or zoom to retry',
      inViewOne: '1 sign in view',
      inViewMany: '{n} signs in view',
      noMatch: 'No matching signs in view',
      allSigns: 'All traffic signs',
      openGallery: 'Open in gallery',
      facing: 'Facing {deg}°',
      tpdmSign: 'TPDM traffic sign',
      choiceTitle: 'Candidate locations — click a numbered pin to select',
      scrollHint: 'Click map to enable wheel zoom'
    },
    'zh-Hant': {
      recenter: '重新置中',
      expand: '放大檢視',
      compact: '標準高度',
      openFull: '在完整地圖開啟 ↗',
      loading: '正在載入標誌…',
      loadError: '無法載入地圖標誌資料',
      partial: '部分標誌未能載入，請移動或縮放重試',
      inViewOne: '畫面內有 1 個標誌',
      inViewMany: '畫面內有 {n} 個標誌',
      noMatch: '此範圍內沒有符合的標誌',
      allSigns: '全部交通標誌',
      openGallery: '在圖庫開啟',
      facing: '朝向 {deg}°',
      tpdmSign: 'TPDM 交通標誌',
      choiceTitle: '候選地點 — 點擊編號標記即可選擇',
      scrollHint: '點擊地圖後可用滾輪縮放'
    }
  };

  function msg(lang, key, vars) {
    var dict = LABELS[lang === 'zh-Hant' ? 'zh-Hant' : 'en'];
    var out = dict[key] || LABELS.en[key] || '';
    if (vars) {
      Object.keys(vars).forEach(function (k) {
        out = out.replace('{' + k + '}', String(vars[k]));
      });
    }
    return out;
  }

  // ---- area result inline map ----------------------------------------------

  function createAreaMap(container, block, opts) {
    opts = opts || {};
    var scope = block && block.query_scope;
    if (!container || !scope || !Array.isArray(scope.center) || scope.center.length < 2) return null;

    var lat = Number(scope.center[0]);
    var lon = Number(scope.center[1]);
    var radiusKm = Number(scope.radius_km) || 0.5;
    var codeText = scope.code ? String(scope.code).toUpperCase() : null;
    var place = block.place || null;
    var lang = opts.language === 'zh-Hant' ? 'zh-Hant' : 'en';
    var expanded = false;
    var destroyed = false;

    var shell = el('div', 'inline-map-shell');
    var toolbar = el('div', 'inline-map-toolbar');
    var info = el('div', 'inline-map-info');
    var statusEl = el('span', 'inline-map-status', msg(lang, 'loading'));
    var hintEl = el('span', 'inline-map-hint', msg(lang, 'scrollHint'));
    info.appendChild(statusEl);
    info.appendChild(hintEl);

    var controls = el('div', 'inline-map-controls');
    var recenterBtn = el('button', 'inline-map-btn', msg(lang, 'recenter'));
    recenterBtn.type = 'button';
    var expandBtn = el('button', 'inline-map-btn', msg(lang, 'expand'));
    expandBtn.type = 'button';
    var openFullLink = el('a', 'inline-map-link', msg(lang, 'openFull'));
    openFullLink.href = mapUrlFor(scope, place);
    openFullLink.target = '_blank';
    openFullLink.rel = 'noopener noreferrer';

    controls.appendChild(recenterBtn);
    controls.appendChild(expandBtn);
    controls.appendChild(openFullLink);
    toolbar.appendChild(info);
    toolbar.appendChild(controls);

    var canvas = el('div', 'inline-map-canvas');
    canvas.setAttribute('role', 'application');
    canvas.setAttribute('aria-label', (place && (place.name_en || place.name_zh_hant)) || 'Inline traffic signs map');
    shell.appendChild(toolbar);
    shell.appendChild(canvas);
    container.appendChild(shell);

    var base = attachBaseMap(canvas, [lat, lon], 15, lang);
    var map = base.map;
    var queryLayer = L.layerGroup().addTo(map);
    var clusterLayer = L.layerGroup().addTo(map);
    var signLayer = L.layerGroup().addTo(map);
    var signMarkers = {};
    var lastCount = null;
    var lastError = null;

    // Draw the search circle and centre marker.
    L.circle([lat, lon], {
      radius: radiusKm * 1000,
      color: '#c1121f',
      weight: 2,
      fillColor: '#c1121f',
      fillOpacity: 0.08,
      interactive: false
    }).addTo(queryLayer);
    L.circleMarker([lat, lon], {
      radius: 5,
      color: '#ffffff',
      weight: 2,
      fillColor: '#c1121f',
      fillOpacity: 1,
      interactive: false
    }).addTo(queryLayer);

    function fit() {
      if (destroyed) return;
      var bounds = L.latLng(lat, lon).toBounds(radiusKm * 2000);
      map.fitBounds(bounds, { padding: [22, 22], maxZoom: 17, animate: false });
    }

    function updateStatusText() {
      if (lastError) {
        statusEl.textContent = msg(lang, lastError);
        return;
      }
      if (lastCount == null) {
        statusEl.textContent = msg(lang, 'loading');
      } else if (lastCount === 0) {
        statusEl.textContent = msg(lang, 'noMatch');
      } else if (lastCount === 1) {
        statusEl.textContent = msg(lang, 'inViewOne');
      } else {
        statusEl.textContent = msg(lang, 'inViewMany', { n: lastCount.toLocaleString() });
      }
    }

    function clearSigns() {
      signLayer.clearLayers();
      signMarkers = {};
    }

    function visibleCellKeys() {
      return cellKeysForBounds(map.getBounds().pad(0.05));
    }

    function visibleRows() {
      var bounds = map.getBounds().pad(0.05);
      var rows = [];
      visibleCellKeys().forEach(function (key) {
        var cell = cellCache[key];
        if (!cell) return;
        for (var i = 0; i < cell.length; i++) {
          var r = cell[i];
          if (codeText && r[0].toUpperCase() !== codeText) continue;
          if (distanceKm(lat, lon, r[2], r[1]) > radiusKm) continue;
          if (bounds.contains([r[2], r[1]])) rows.push(r);
        }
      });
      return rows;
    }

    function popupHtml(c, angle) {
      var sc = siteCode(c);
      var hasIcon = iconAvailable && iconAvailable.has(sc);
      var safeCode = escapeHtml(c);
      var safeSc = escapeHtml(sc);
      var h = '<div class="sign-popup">';
      if (hasIcon) h += '<img src="map-icons/' + safeSc + '.svg" alt="' + safeCode + '">';
      h += '<div class="code">' + safeCode + '</div>';
      h += '<div class="meta">' + (angle != null
        ? escapeHtml(msg(lang, 'facing', { deg: angle })) +
          ' <span class="dir" style="transform:rotate(' + Number(angle) + 'deg)">&#9650;</span>'
        : escapeHtml(msg(lang, 'tpdmSign'))) + '</div>';
      if (hasIcon) {
        h += '<div class="dl"><a href="svgs/' + safeSc + '.svg" download>SVG</a>' +
          '<a href="dxfs/' + safeSc + '.dxf" download>DXF</a></div>';
      }
      if (EXACT_CODE.test(c) && hasIcon) {
        h += '<div class="popup-actions"><a href="index.html?q=' + encodeURIComponent(sc) +
          '" target="_blank" rel="noopener noreferrer">' + escapeHtml(msg(lang, 'openGallery')) + '</a></div>';
      }
      h += '</div>';
      return h;
    }

    function makeMarker(r, useIcons, zoom) {
      var c = r[0], rLon = r[1], rLat = r[2], angle = r[3];
      var sc = siteCode(c);
      var marker;
      if (useIcons && iconAvailable && iconAvailable.has(sc)) {
        var size = iconSize(zoom);
        var ar = Math.max(0.4, Math.min(2.5, iconAspect[sc] || 1));
        var w = Math.round(size * ar);
        var html = '<div class="sign-plate"><img src="map-icons/' + escapeHtml(sc) + '.svg" alt=""></div>';
        if (angle != null) {
          html += '<div class="tick-wrap" style="transform:rotate(' + Number(angle) +
            'deg)"><div class="sign-tick"></div></div>';
        }
        marker = L.marker([rLat, rLon], {
          icon: L.divIcon({
            className: 'sign-marker',
            html: html,
            iconSize: [w, size],
            iconAnchor: [w / 2, size / 2]
          })
        });
      } else {
        marker = L.circleMarker([rLat, rLon], {
          radius: useIcons ? 5 : zoom >= 16 ? 4.5 : 3.5,
          color: '#ffffff',
          weight: 1,
          fillColor: '#c1121f',
          fillOpacity: 0.9
        });
      }
      marker.bindPopup(function () { return popupHtml(c, angle); });
      marker.bindTooltip(c, { direction: 'top', className: 'sign-tip' });
      return marker;
    }

    function bubbleMarker(bLat, bLon, count) {
      var d = Math.round(Math.min(54, 24 + Math.sqrt(count) * 0.45));
      var marker = L.marker([bLat, bLon], {
        icon: L.divIcon({
          className: 'cluster-bubble-wrap',
          html: '<div class="cluster-bubble" style="width:' + d + 'px;height:' + d +
            'px;line-height:' + d + 'px">' + compactCount(count) + '</div>',
          iconSize: [d, d],
          iconAnchor: [d / 2, d / 2]
        }),
        keyboard: false
      });
      marker.on('click', function () {
        map.setView([bLat, bLon], Math.min(map.getZoom() + 2, 16));
      });
      return marker;
    }

    function renderSigns() {
      clusterLayer.clearLayers();
      var zoom = map.getZoom();
      var rows = visibleRows();
      var useIcons = zoom >= ICON_ZOOM && rows.length <= MAX_ICONS;
      var mode = (useIcons ? 'i' + iconSize(zoom) : 'd' + (zoom >= 16 ? 1 : 0));
      var wanted = {};
      rows.forEach(function (r) {
        wanted[mode + '|' + r[0] + '|' + r[1] + '|' + r[2]] = r;
      });
      Object.keys(signMarkers).forEach(function (key) {
        if (!wanted[key]) {
          signLayer.removeLayer(signMarkers[key]);
          delete signMarkers[key];
        }
      });
      Object.keys(wanted).forEach(function (key) {
        if (!signMarkers[key]) {
          var m = makeMarker(wanted[key], useIcons, zoom);
          signMarkers[key] = m;
          signLayer.addLayer(m);
        }
      });
      lastCount = rows.length;
      updateStatusText();
    }

    function renderBinnedBubbles() {
      clearSigns();
      clusterLayer.clearLayers();
      var zoom = map.getZoom();
      var bins = {};
      var rows = visibleRows();
      rows.forEach(function (r) {
        var p = map.project([r[2], r[1]], zoom);
        var key = Math.floor(p.x / BIN_PX) + '_' + Math.floor(p.y / BIN_PX);
        var bin = bins[key] || (bins[key] = { count: 0, latSum: 0, lonSum: 0 });
        bin.count++;
        bin.latSum += r[2];
        bin.lonSum += r[1];
      });
      Object.keys(bins).forEach(function (key) {
        var bin = bins[key];
        clusterLayer.addLayer(bubbleMarker(bin.latSum / bin.count, bin.lonSum / bin.count, bin.count));
      });
      lastCount = rows.length;
      updateStatusText();
    }

    function render() {
      if (destroyed) return;
      if (map.getZoom() < DOT_ZOOM) renderBinnedBubbles();
      else renderSigns();
    }

    function refresh() {
      if (destroyed) return;
      ensureIndex().then(function () {
        if (destroyed) return;
        var missing = visibleCellKeys().filter(function (k) { return !cellCache[k]; });
        if (!missing.length) { lastError = null; render(); return; }
        lastError = null;
        lastCount = null;
        updateStatusText();
        var failed = 0;
        Promise.all(missing.map(function (key) {
          return loadCell(key).catch(function () { failed++; });
        })).then(function () {
          if (destroyed) return;
          render();
          if (failed) {
            lastError = 'partial';
            updateStatusText();
          }
        });
      }).catch(function () {
        if (destroyed) return;
        lastError = 'loadError';
        updateStatusText();
      });
    }

    recenterBtn.addEventListener('click', function () { fit(); });
    expandBtn.addEventListener('click', function () {
      expanded = !expanded;
      canvas.classList.toggle('is-expanded', expanded);
      expandBtn.textContent = msg(lang, expanded ? 'compact' : 'expand');
      setTimeout(function () {
        if (!destroyed) map.invalidateSize({ pan: false });
      }, 20);
    });

    map.on('moveend zoomend', refresh);

    fit();
    ensureIcons().then(function () { if (!destroyed) render(); });
    refresh();
    // Ensure tiles & bounds settle once flex/card layout paints.
    requestAnimationFrame(function () {
      if (!destroyed) {
        map.invalidateSize({ pan: false });
        fit();
      }
    });

    return {
      fit: fit,
      invalidateSize: function () {
        if (!destroyed) map.invalidateSize({ pan: false });
      },
      setLanguage: function (nextLang) {
        lang = nextLang === 'zh-Hant' ? 'zh-Hant' : 'en';
        recenterBtn.textContent = msg(lang, 'recenter');
        expandBtn.textContent = msg(lang, expanded ? 'compact' : 'expand');
        openFullLink.textContent = msg(lang, 'openFull');
        hintEl.textContent = msg(lang, 'scrollHint');
        updateStatusText();
        base.setLabelLanguage(lang);
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        map.remove();
        if (shell.parentNode) shell.parentNode.removeChild(shell);
      }
    };
  }

  // ---- disambiguation choice pins inline map -------------------------------

  function createChoiceMap(container, choices, onPick, opts) {
    opts = opts || {};
    var valid = (choices || []).filter(function (c) {
      var item = c && c.item;
      return item && Number.isFinite(item.latitude) && Number.isFinite(item.longitude);
    });
    if (!container || !valid.length) return null;

    var lang = opts.language === 'zh-Hant' ? 'zh-Hant' : 'en';
    var destroyed = false;

    var shell = el('div', 'inline-map-shell is-choice-map');
    var toolbar = el('div', 'inline-map-toolbar');
    var titleEl = el('span', 'inline-map-status', msg(lang, 'choiceTitle'));
    toolbar.appendChild(titleEl);
    var canvas = el('div', 'inline-map-canvas inline-map-choice-canvas');
    canvas.setAttribute('role', 'application');
    canvas.setAttribute('aria-label', msg(lang, 'choiceTitle'));
    shell.appendChild(toolbar);
    shell.appendChild(canvas);
    container.appendChild(shell);

    var first = valid[0].item;
    var base = attachBaseMap(canvas, [first.latitude, first.longitude], 14, lang);
    var map = base.map;
    var pinLayer = L.layerGroup().addTo(map);
    var points = [];

    choices.forEach(function (choice, i) {
      var item = choice && choice.item;
      if (!item || !Number.isFinite(item.latitude) || !Number.isFinite(item.longitude)) return;
      var marker = L.marker([item.latitude, item.longitude], {
        title: choice.label,
        keyboard: true,
        icon: L.divIcon({
          className: 'choice-pin',
          iconSize: [28, 28],
          iconAnchor: [14, 28],
          html: '<span><b>' + (i + 1) + '</b></span>'
        })
      }).addTo(pinLayer);
      marker.bindTooltip(choice.label, { direction: 'top', offset: [0, -26], className: 'sign-tip' });
      marker.on('click', function () {
        if (!destroyed && typeof onPick === 'function') onPick(choice);
      });
      points.push([item.latitude, item.longitude]);
    });

    function fit() {
      if (destroyed || !points.length) return;
      if (points.length === 1) {
        map.setView(points[0], 15, { animate: false });
      } else {
        map.fitBounds(L.latLngBounds(points).pad(0.35), { maxZoom: 15, animate: false });
      }
    }

    fit();
    requestAnimationFrame(function () {
      if (!destroyed) {
        map.invalidateSize({ pan: false });
        fit();
      }
    });

    return {
      fit: fit,
      invalidateSize: function () {
        if (!destroyed) map.invalidateSize({ pan: false });
      },
      setLanguage: function (nextLang) {
        lang = nextLang === 'zh-Hant' ? 'zh-Hant' : 'en';
        titleEl.textContent = msg(lang, 'choiceTitle');
        base.setLabelLanguage(lang);
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        map.remove();
        if (shell.parentNode) shell.parentNode.removeChild(shell);
      }
    };
  }

  window.svgCadInlineMap = {
    createAreaMap: createAreaMap,
    createChoiceMap: createChoiceMap
  };
})();
