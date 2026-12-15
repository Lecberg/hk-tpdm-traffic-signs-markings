/* Docker edition: the dedicated full-page Assistant tab (assistant.html)
 * with persistent session history sidebar and inline Leaflet mini-maps, plus
 * the nav reveal and search hand-offs on Gallery (index.html) and Map
 * (map.html).
 *
 * The public static site ships runtime-config.json with api_enabled false,
 * so the Assistant tab stays hidden there and assistant.html shows a friendly
 * Docker-edition notice.
 */
(function () {
  'use strict';

  var onAssistant = !!document.getElementById('assistant-thread');
  var onMap = !onAssistant && !!(window.svgCadMap && window.svgCadSearch);
  var onGallery = !onAssistant && !onMap && !!window.svgCadGallery;
  if (!onAssistant && !onMap && !onGallery) return;

  function revealAssistantNav() {
    document.querySelectorAll('[data-assistant-nav]').forEach(function (link) {
      link.hidden = false;
    });
  }

  // A request reads as a question for the agent rather than a code or short place name.
  function looksLikeSentence(text) {
    return text.trim().split(/\s+/).length >= 3 ||
      /\b(near|nearby|within|around|metres?|meters?|km|kilomet(re|er)s?|tpdm|rules?|visibility|justified|spacing|marking|markings)\b|附近|公里|米內|條文|規則|標記/i.test(text);
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function button(text, onClick, cls) {
    var b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }

  function assistantAskUrl(text) {
    return 'assistant.html?ask=' + encodeURIComponent(String(text || '').trim().slice(0, 2000));
  }

  function renderUnavailableNotice() {
    var thread = document.getElementById('assistant-thread');
    var composerBar = document.getElementById('assistant-composer-bar');
    var sidebar = document.getElementById('assistant-sidebar');
    var toggle = document.getElementById('assistant-sidebar-toggle');
    if (composerBar) composerBar.hidden = true;
    if (sidebar) sidebar.hidden = true;
    if (toggle) toggle.hidden = true;
    if (!thread) return;
    thread.textContent = '';
    var box = el('section', 'assistant-welcome assistant-offline-notice');
    box.appendChild(el('h2', '', 'Assistant requires the local Docker edition'));
    box.appendChild(el('p', '',
      'The static edition serves the drawing gallery and interactive map directly in your browser. ' +
      'Start the local Docker stack to chat with the AI assistant and check official design rules.'));
    var actions = el('div', 'assistant-agent-actions');
    var toGallery = el('a', 'assistant-link', 'Browse gallery');
    toGallery.href = 'index.html';
    var toMap = el('a', 'assistant-link', 'Open map');
    toMap.href = 'map.html';
    actions.appendChild(toGallery);
    actions.appendChild(toMap);
    box.appendChild(actions);
    thread.appendChild(box);
  }

  fetch('runtime-config.json', { cache: 'no-store' })
    .then(function (r) { if (!r.ok) throw new Error('config'); return r.json(); })
    .then(function (config) {
      if (config.api_enabled !== true || config.api_version !== 1) {
        if (onAssistant) renderUnavailableNotice();
        return null;
      }
      revealAssistantNav();
      return fetch('/api/capabilities', { credentials: 'same-origin', cache: 'no-store' })
        .then(function (r) { if (!r.ok) throw new Error('capabilities'); return r.json(); });
    })
    .then(function (cap) {
      if (!cap) return;
      if (cap.api_version !== 1) throw new Error('API version mismatch');
      var enabled = !!(cap.features && cap.features.search_agent);
      if (onAssistant) startAssistant(enabled, cap);
      else if (onMap) startMapHandoff(enabled);
      else if (onGallery && enabled) startGalleryHandoff();
    })
    .catch(function () {
      if (onAssistant) renderUnavailableNotice();
    });

  // ---- gallery hand-off ----------------------------------------------------

  function startGalleryHandoff() {
    var box = document.getElementById('search');
    if (!box) return;
    var ask = button('Ask assistant →', function () { go(); }, 'gallery-ask');
    ask.hidden = !looksLikeSentence(box.value);
    box.insertAdjacentElement('afterend', ask);
    function go() {
      var text = box.value.trim();
      if (text) location.href = assistantAskUrl(text);
    }
    box.addEventListener('input', function () { ask.hidden = !looksLikeSentence(box.value); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && looksLikeSentence(box.value)) { e.preventDefault(); go(); }
    });
  }

  // ---- map hand-off --------------------------------------------------------

  function startMapHandoff(agentEnabled) {
    var params = new URLSearchParams(location.search);
    var ask = params.get('ask');
    if (ask) {
      location.replace(assistantAskUrl(ask));
      return;
    }
    if (params.get('agent') === '1') {
      location.replace('assistant.html');
      return;
    }
    if (!agentEnabled) return;
    var zh = sessionStorage.getItem('svgcad_language') === 'zh-Hant';
    window.svgCadSearch.addProvider(function (text) {
      return [{
        kind: 'ask',
        group: zh ? '助手' : 'Assistant',
        label: '“' + text.slice(0, 120) + '”',
        secondary: zh ? '在助手頁面提問 →' : 'Ask in Assistant tab →',
        primary: looksLikeSentence(text),
        onSelect: function (value) {
          if (value && value.trim()) location.href = assistantAskUrl(value);
        }
      }];
    });
  }

  // ---- dedicated full-page assistant with session history ------------------

  function startAssistant(agentEnabled, cap) {
    var scrollEl = document.getElementById('assistant-scroll');
    var threadEl = document.getElementById('assistant-thread');
    var composerBar = document.getElementById('assistant-composer-bar');
    var headerTools = document.getElementById('assistant-header-tools');
    var sidebarEl = document.getElementById('assistant-sidebar');
    var backdropEl = document.getElementById('assistant-sidebar-backdrop');
    var sidebarToggleBtn = document.getElementById('assistant-sidebar-toggle');
    var titleEl = document.getElementById('assistant-title');
    var subtitleEl = document.getElementById('assistant-subtitle');
    if (!scrollEl || !threadEl || !composerBar || !headerTools || !sidebarEl) return;

    var inlineMapApi = window.svgCadInlineMap || null;
    var persistentStorage = !!(cap && cap.agent && cap.agent.survives_restart);
    var language = sessionStorage.getItem('svgcad_language') === 'zh-Hant' ? 'zh-Hant' : 'en';
    var zh = function () { return language === 'zh-Hant'; };

    var turns = [];
    var sessionsList = [];
    var activeSessionId = null;
    var historyQuery = '';
    var renamingId = null;
    var confirmDeleteId = null;
    var confirmClearAll = false;
    var busy = false;
    var waiting = false;
    var pendingMessage = null;
    var openMapKeys = new Set();     // keys: turn.id + ':' + mapBlockIndex
    var activeMaps = new Map();      // key -> controller { destroy, invalidateSize, setLanguage }

    var words = {
      en: {
        pageTitle: 'HK Traffic Signs Assistant',
        subtitle: 'Ask about surveyed signs, compare places, or check design rules',
        assistantLabel: 'Assistant',
        records: 'surveyed records',
        incomplete: 'Incomplete data',
        selected: 'Selected point',
        choosePlace: 'Choose a place',
        chooseDrawing: 'Choose a drawing',
        codeOnly: 'Code only; no sourced description',
        centrePoint: 'District centre point, not a boundary',
        select: 'Select',
        source: 'Source',
        busy: 'Thinking and checking data…',
        error: 'Request failed. Please retry.',
        limits: 'The count uses all matching records. The list may show fewer.',
        placeGuide: 'Map points may not mark entrances; district points mark centres.',
        lands: 'Lands Department',
        had: 'Home Affairs Department',
        privacy: 'Requests and search results go to the configured model service.',
        noAgent: 'The assistant needs a configured model service. Gallery and Map still work.',
        request: 'Ask the assistant',
        refine: 'Follow up or ask another question',
        send: 'Send',
        placeholder: 'Ask about surveyed signs, design rules, or compare places…',
        examples: 'Examples',
        about: 'LangGraph · tool-calling agent',
        newChat: '+ New chat',
        newChatShort: 'New chat',
        memoryPersistent: 'Conversations are saved locally in Docker volume storage and survive backend restarts.',
        memoryEphemeral: 'Conversation context stays in memory for this run. Restarting the backend clears it.',
        pickAbove: 'Choose a result above, or click a numbered pin on the map.',
        emptyTitle: 'How can I help with Hong Kong traffic signs?',
        emptyBody: 'Count surveyed signs around any location, compare districts, download SVG/DXF drawings, or check official design rules with citations.',
        showOnMap: 'Show on map',
        hideMap: 'Hide map',
        viewDrawings: 'View in gallery',
        tpdmSources: 'Manual references',
        openPdfPage: 'Open PDF',
        showExcerpt: 'Full clause text',
        diagrams: 'Diagrams',
        tpdmNote: 'Source: Transport Planning and Design Manual (TPDM) Volume 3 (Aug 2026), a design framework — exercise professional judgement and check current legislation.',
        allSigns: 'All traffic signs',
        cancelSearch: 'Cancel search',
        dataNotes: 'Data notes',
        dataNoteText: 'Counts are surveyed records, not necessarily unique physical signs.',
        howItRan: 'How it ran',
        toggleSidebar: 'Toggle history sidebar',
        historySearchPlaceholder: 'Search history…',
        historyEmpty: 'Past conversations appear here.',
        historyNoMatch: 'No matching conversations.',
        today: 'Today',
        yesterday: 'Yesterday',
        prev7Days: 'Previous 7 days',
        older: 'Older',
        savedLocally: 'Saved locally',
        sessionOnly: 'Session only',
        clearAll: 'Clear all',
        confirmClear: 'Clear all?',
        confirm: 'Confirm',
        cancel: 'Cancel',
        save: 'Save',
        rename: 'Rename conversation',
        del: 'Delete conversation',
        deleteConfirm: 'Delete?',
        deleteBtn: 'Delete',
        justNow: 'Just now',
        turnOne: '1 turn',
        turnMany: '{n} turns',
        statuses: { complete: 'Complete', waiting: 'Your choice', working: 'Working', failed: 'Failed', cancelled: 'Cancelled' },
        starters: [
          { tag: 'Map count', text: 'Stop signs near Mong Kok within 500 metres' },
          { tag: 'Design rules', text: 'When is a Stop sign justified over Give Way?' },
          { tag: 'Compare', text: 'Compare Stop signs near Mong Kok and Tsim Sha Tsui' },
          { tag: 'Markings', text: 'What road markings pair with TS 102?' },
          { tag: 'Area summary', text: 'Which sign is most common near Causeway Bay?' },
          { tag: 'Drawing', text: 'Show drawing RM1001' }
        ],
        examplesList: [
          'Stop signs near Mong Kok within 500 metres',
          'Make it 1 kilometre',
          'Compare Stop signs near Mong Kok and Tsim Sha Tsui',
          'Which sign is most common near Causeway Bay?',
          'When is a Stop sign justified over Give Way?',
          'What road markings pair with TS 102?',
          'Show drawing RM1001'
        ]
      },
      'zh-Hant': {
        pageTitle: '香港交通標誌助手',
        subtitle: '查詢已測量交通標誌、比較地點，或查閱設計規則',
        assistantLabel: '助手',
        records: '個已測量的標誌紀錄',
        incomplete: '資料不完整',
        selected: '已選位置',
        choosePlace: '請選擇地點',
        chooseDrawing: '選擇圖紙',
        codeOnly: '只有編號，沒有附來源的描述',
        centrePoint: '區域中心參考點，並非邊界',
        select: '選擇',
        source: '來源',
        busy: '正在查詢並核對資料…',
        error: '請求失敗，請重試。',
        limits: '數量包括全部符合的紀錄，清單可能只顯示部分。',
        placeGuide: '地圖位置未必是入口；區域位置是中心參考點。',
        lands: '地政總署',
        had: '民政事務總署',
        privacy: '查詢內容和結果會傳送至設定的模型服務。',
        noAgent: '助手需要設定模型服務。圖庫和地圖仍可使用。',
        request: '詢問助手',
        refine: '繼續追問或提出新問題',
        send: '傳送',
        placeholder: '搜尋標誌、查詢設計規則或比較地點…',
        examples: '例子',
        about: 'LangGraph · 工具調用代理',
        newChat: '+ 新對話',
        newChatShort: '新對話',
        memoryPersistent: '對話紀錄儲存在本機 Docker 資料卷，重新啟動後端仍會保留。',
        memoryEphemeral: '對話內容僅保留在此執行階段，重新啟動後端會清除。',
        pickAbove: '請選擇上方結果，或點擊地圖上的編號標記。',
        emptyTitle: '想查詢什麼香港交通標誌或設計規則？',
        emptyBody: '你可以點算地點附近已測量的標誌、比較兩個區域、下載 SVG/DXF 圖紙，或查閱附條文出處的官方設計指引。',
        showOnMap: '在地圖顯示',
        hideMap: '隱藏地圖',
        viewDrawings: '在圖庫查看',
        tpdmSources: '設計手冊參考條文',
        openPdfPage: '開啟 PDF',
        showExcerpt: '完整條文',
        diagrams: '圖示',
        tpdmNote: '資料來源：《運輸策劃及設計手冊》（TPDM）第三冊（2026 年 8 月版）；屬設計參考框架，應用時請配合專業判斷及最新法例。',
        allSigns: '全部交通標誌',
        cancelSearch: '取消搜尋',
        dataNotes: '資料說明',
        dataNoteText: '紀錄數量並非獨立路牌數量。',
        howItRan: '執行步驟',
        toggleSidebar: '切換對話紀錄欄',
        historySearchPlaceholder: '搜尋對話紀錄…',
        historyEmpty: '過去的對話會顯示於此。',
        historyNoMatch: '找不到符合的對話。',
        today: '今天',
        yesterday: '昨天',
        prev7Days: '過去 7 天',
        older: '較早之前',
        savedLocally: '已本機儲存',
        sessionOnly: '僅保留於本次',
        clearAll: '清除全部',
        confirmClear: '確定全部清除？',
        confirm: '確定',
        cancel: '取消',
        save: '儲存',
        rename: '重新命名對話',
        del: '刪除對話',
        deleteConfirm: '確定刪除？',
        deleteBtn: '刪除',
        justNow: '剛剛',
        turnOne: '1 則',
        turnMany: '{n} 則',
        statuses: { complete: '完成', waiting: '等待選擇', working: '處理中', failed: '未完成', cancelled: '已取消' },
        starters: [
          { tag: '地點點算', text: '旺角 500 米內的停車標誌' },
          { tag: '設計規則', text: '什麼情況下需要用停車標誌而不是讓路標誌？' },
          { tag: '區域比較', text: '比較旺角和尖沙咀 500 米內的停車標誌' },
          { tag: '路面標記', text: '讓路標誌（TS 102）要配咩路面標記？' },
          { tag: '區域統計', text: '銅鑼灣附近最常見的交通標誌是什麼？' },
          { tag: '圖紙下載', text: '顯示圖紙 RM1001' }
        ],
        examplesList: [
          '旺角 500 米內的停車標誌',
          '改為 1 公里',
          '比較旺角和尖沙咀 500 米內的停車標誌',
          '銅鑼灣附近最常見的交通標誌是什麼？',
          '什麼情況下需要用停車標誌而不是讓路標誌？',
          '讓路標誌（TS 102）要配咩路面標記？',
          '顯示圖紙 RM1001'
        ]
      }
    };

    function t(key) { return words[language][key]; }
    function placeText(place, stem) {
      return place[stem + (zh() ? '_zh_hant' : '_en')] || place[stem + (zh() ? '_en' : '_zh_hant')] || '';
    }
    function safeAsset(path, code, kind) {
      return typeof path === 'string' && path === kind + 's/' + code + '.' + kind ? path : null;
    }
    function safeTpdmUrl(url) {
      return typeof url === 'string' && /^https:\/\/www\.td\.gov\.hk\//.test(url) ? url : null;
    }

    function formatRelativeTime(epochSec) {
      var diff = Math.max(0, Math.floor(Date.now() / 1000 - (epochSec || 0)));
      if (diff < 60) return t('justNow');
      if (diff < 3600) {
        var mins = Math.floor(diff / 60);
        return zh() ? mins + ' 分鐘前' : mins + 'm ago';
      }
      if (diff < 86400) {
        var hrs = Math.floor(diff / 3600);
        return zh() ? hrs + ' 小時前' : hrs + 'h ago';
      }
      var days = Math.floor(diff / 86400);
      if (days < 7) return zh() ? days + ' 天前' : days + 'd ago';
      var d = new Date((epochSec || 0) * 1000);
      return (d.getMonth() + 1) + '/' + d.getDate();
    }

    function dateBucket(epochSec) {
      var now = new Date();
      var startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 1000;
      if (epochSec >= startToday) return 'today';
      if (epochSec >= startToday - 86400) return 'yesterday';
      if (epochSec >= startToday - 7 * 86400) return 'prev7Days';
      return 'older';
    }

    function invalidateOpenMaps() {
      setTimeout(function () {
        activeMaps.forEach(function (ctrl) {
          if (ctrl && typeof ctrl.invalidateSize === 'function') ctrl.invalidateSize();
        });
      }, 220);
    }

    // ---- collapsible sidebar state -----------------------------------------

    var SIDEBAR_PREF_KEY = 'svgcad_history_collapsed';
    var narrowSidebar = window.matchMedia('(max-width: 900px)');
    var sidebarCollapsedDesktop = false;
    try { sidebarCollapsedDesktop = localStorage.getItem(SIDEBAR_PREF_KEY) === '1'; } catch (e) {}
    var drawerOpenMobile = false;

    function syncSidebarLayout() {
      var isNarrow = narrowSidebar.matches;
      if (isNarrow) {
        sidebarEl.classList.remove('is-collapsed');
        sidebarEl.classList.toggle('is-drawer-open', drawerOpenMobile);
        if (backdropEl) backdropEl.hidden = !drawerOpenMobile;
        if (sidebarToggleBtn) sidebarToggleBtn.setAttribute('aria-expanded', drawerOpenMobile ? 'true' : 'false');
      } else {
        drawerOpenMobile = false;
        sidebarEl.classList.remove('is-drawer-open');
        sidebarEl.classList.toggle('is-collapsed', sidebarCollapsedDesktop);
        if (backdropEl) backdropEl.hidden = true;
        if (sidebarToggleBtn) sidebarToggleBtn.setAttribute('aria-expanded', sidebarCollapsedDesktop ? 'false' : 'true');
      }
      if (headerNewChatBtn) {
        headerNewChatBtn.hidden = !isNarrow && !sidebarCollapsedDesktop;
      }
      invalidateOpenMaps();
    }

    if (sidebarToggleBtn) {
      sidebarToggleBtn.addEventListener('click', function () {
        if (narrowSidebar.matches) {
          drawerOpenMobile = !drawerOpenMobile;
        } else {
          sidebarCollapsedDesktop = !sidebarCollapsedDesktop;
          try {
            if (sidebarCollapsedDesktop) localStorage.setItem(SIDEBAR_PREF_KEY, '1');
            else localStorage.removeItem(SIDEBAR_PREF_KEY);
          } catch (e) {}
        }
        syncSidebarLayout();
      });
    }
    if (backdropEl) {
      backdropEl.addEventListener('click', function () {
        drawerOpenMobile = false;
        syncSidebarLayout();
      });
    }
    narrowSidebar.addEventListener('change', syncSidebarLayout);

    // ---- header controls: language switcher + quick new chat ---------------

    var langMenu = el('details', 'assistant-choice assistant-language-menu');
    langMenu.dataset.label = 'Language';
    langMenu.appendChild(el('summary'));
    var langList = el('div', 'assistant-choice-menu');
    langList.setAttribute('role', 'group');
    [['en', 'English'], ['zh-Hant', '繁體中文']].forEach(function (pair) {
      var b = button(pair[1], function () {
        langMenu.open = false;
        if (pair[0] !== language) setLanguage(pair[0]);
      });
      b.dataset.value = pair[0];
      langList.appendChild(b);
    });
    langMenu.appendChild(langList);

    var headerNewChatBtn = button('', function () { startNewChat(); }, 'assistant-reset');
    headerTools.appendChild(langMenu);
    headerTools.appendChild(headerNewChatBtn);
    document.addEventListener('pointerdown', function (e) {
      if (langMenu.open && !langMenu.contains(e.target)) langMenu.open = false;
    });

    // ---- sidebar DOM skeleton ----------------------------------------------

    var sidebarTop = el('div', 'assistant-sidebar-top');
    var newChatBtn = button('', function () { startNewChat(); }, 'assistant-primary assistant-new-chat-btn');
    var historySearch = el('input', 'assistant-history-search');
    historySearch.type = 'search';
    historySearch.autocomplete = 'off';
    historySearch.maxLength = 120;
    sidebarTop.appendChild(newChatBtn);
    sidebarTop.appendChild(historySearch);

    var sessionListEl = el('div', 'assistant-session-list');
    sessionListEl.setAttribute('role', 'navigation');
    sessionListEl.setAttribute('aria-label', 'Saved conversations');

    var sidebarFooter = el('div', 'assistant-sidebar-footer');
    sidebarEl.appendChild(sidebarTop);
    sidebarEl.appendChild(sessionListEl);
    sidebarEl.appendChild(sidebarFooter);

    var searchTimer = null;
    historySearch.addEventListener('input', function () {
      historyQuery = historySearch.value.trim();
      clearTimeout(searchTimer);
      searchTimer = setTimeout(function () { loadSessionsList(); }, 180);
    });

    // ---- sticky bottom composer --------------------------------------------

    var composer = el('div', 'assistant-agent-composer assistant-chat-composer');
    var row = el('div', 'assistant-agent-compose-row');
    var input = el('textarea');
    input.id = 'assistant-agent-input';
    input.rows = 1;
    input.maxLength = 2000;
    var sendBtn = button('', function () { send(input.value); }, 'assistant-primary assistant-send-btn');
    row.appendChild(input);
    row.appendChild(sendBtn);

    var feedback = el('p', 'assistant-agent-feedback');
    feedback.setAttribute('role', 'status');

    var meta = el('div', 'assistant-agent-composer-meta');
    var examples = el('details', 'assistant-agent-examples');
    var examplesSummary = el('summary');
    var exampleList = el('div');
    examples.appendChild(examplesSummary);
    examples.appendChild(exampleList);

    var about = el('details', 'assistant-agent-about');
    var aboutSummary = el('summary');
    var aboutMemory = el('p');
    var aboutPrivacy = el('p');
    about.appendChild(aboutSummary);
    about.appendChild(aboutMemory);
    about.appendChild(aboutPrivacy);

    meta.appendChild(examples);
    meta.appendChild(about);
    composer.appendChild(row);
    composer.appendChild(feedback);
    composer.appendChild(meta);
    composerBar.appendChild(composer);

    function autoSizeInput() {
      input.style.height = 'auto';
      input.style.height = Math.min(input.scrollHeight, 160) + 'px';
    }
    input.addEventListener('input', autoSizeInput);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        send(input.value);
      }
    });

    function rebuildExamples() {
      exampleList.textContent = '';
      t('examplesList').forEach(function (text) {
        exampleList.appendChild(button(text, function () {
          input.value = text;
          autoSizeInput();
          examples.open = false;
          input.focus();
        }));
      });
    }

    function setLanguage(value) {
      language = value;
      sessionStorage.setItem('svgcad_language', language);
      applyWords();
      render();
      renderSidebar();
    }

    function applyWords() {
      langMenu.querySelector('summary').textContent = language === 'zh-Hant' ? '繁體中文' : 'English';
      langList.querySelectorAll('button').forEach(function (b) {
        b.setAttribute('aria-pressed', b.dataset.value === language ? 'true' : 'false');
      });
      if (titleEl) titleEl.textContent = t('pageTitle');
      if (subtitleEl) subtitleEl.textContent = t('subtitle');
      if (sidebarToggleBtn) {
        sidebarToggleBtn.setAttribute('aria-label', t('toggleSidebar'));
        sidebarToggleBtn.title = t('toggleSidebar');
      }
      newChatBtn.textContent = t('newChat');
      headerNewChatBtn.textContent = t('newChatShort');
      historySearch.placeholder = t('historySearchPlaceholder');
      historySearch.setAttribute('aria-label', t('historySearchPlaceholder'));
      sendBtn.textContent = t('send');
      input.placeholder = t('placeholder');
      input.setAttribute('aria-label', turns.length ? t('refine') : t('request'));
      examplesSummary.textContent = t('examples');
      aboutSummary.textContent = agentEnabled ? t('about') : t('noAgent');
      aboutMemory.textContent = persistentStorage ? t('memoryPersistent') : t('memoryEphemeral');
      aboutPrivacy.textContent = t('privacy');
      rebuildExamples();
    }

    function updateControls() {
      input.disabled = !agentEnabled || busy || waiting;
      sendBtn.disabled = input.disabled;
      newChatBtn.disabled = busy;
      headerNewChatBtn.disabled = busy;
      exampleList.querySelectorAll('button').forEach(function (b) { b.disabled = input.disabled; });
      threadEl.querySelectorAll('button[data-agent-choice]').forEach(function (b) {
        b.disabled = busy || b.dataset.agentActive !== 'true';
      });
      threadEl.querySelectorAll('button[data-starter]').forEach(function (b) {
        b.disabled = !agentEnabled || busy || waiting;
      });
      sidebarEl.querySelectorAll('button[data-session-action]').forEach(function (b) {
        b.disabled = busy;
      });
      threadEl.setAttribute('aria-busy', busy ? 'true' : 'false');
      composer.classList.toggle('is-waiting', waiting);
      input.setAttribute('aria-label', turns.length ? t('refine') : t('request'));
    }

    // ---- session history API & sidebar rendering ---------------------------

    function loadSessionsList() {
      var url = '/api/sessions' + (historyQuery ? '?q=' + encodeURIComponent(historyQuery) : '');
      return fetch(url, { credentials: 'same-origin', cache: 'no-store' })
        .then(function (r) { if (!r.ok) throw new Error('sessions'); return r.json(); })
        .then(function (data) {
          sessionsList = data.sessions || [];
          if (typeof data.persistent === 'boolean') {
            persistentStorage = data.persistent;
            aboutMemory.textContent = persistentStorage ? t('memoryPersistent') : t('memoryEphemeral');
          }
          if (data.active_id !== undefined && !activeSessionId && turns.length) {
            activeSessionId = data.active_id;
          }
          renderSidebar();
          return data;
        })
        .catch(function () { /* Sidebar stays usable even if refresh fails. */ });
    }

    function startNewChat() {
      if (busy) return Promise.resolve();
      confirmClearAll = false;
      confirmDeleteId = null;
      renamingId = null;
      return fetch('/api/session/reset', { method: 'POST', credentials: 'same-origin' })
        .then(function (r) { if (!r.ok) throw new Error('reset'); })
        .then(function () {
          destroyAllMaps();
          openMapKeys.clear();
          turns = [];
          activeSessionId = null;
          pendingMessage = null;
          feedback.textContent = '';
          render();
          loadSessionsList();
          if (narrowSidebar.matches && drawerOpenMobile) {
            drawerOpenMobile = false;
            syncSidebarLayout();
          }
          input.focus();
        })
        .catch(function () { feedback.textContent = t('error'); });
    }

    function selectSession(sessionId) {
      if (busy || !sessionId) return;
      confirmDeleteId = null;
      renamingId = null;
      confirmClearAll = false;
      if (sessionId === activeSessionId) {
        if (narrowSidebar.matches && drawerOpenMobile) {
          drawerOpenMobile = false;
          syncSidebarLayout();
        }
        return;
      }
      fetch('/api/sessions/' + encodeURIComponent(sessionId), {
        credentials: 'same-origin', cache: 'no-store'
      }).then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(data.error && data.error.message || t('error'));
          return data;
        });
      }).then(function (data) {
        destroyAllMaps();
        openMapKeys.clear();
        activeSessionId = data.session.id;
        turns = data.turns || [];
        pendingMessage = null;
        feedback.textContent = '';
        render({ scroll: true, smooth: false });
        renderSidebar();
        if (narrowSidebar.matches && drawerOpenMobile) {
          drawerOpenMobile = false;
          syncSidebarLayout();
        }
      }).catch(function (err) {
        feedback.textContent = err.message;
        loadSessionsList();
      });
    }

    function submitRename(sessionId, newTitle) {
      var clean = String(newTitle || '').trim();
      if (!clean) { renamingId = null; renderSidebar(); return; }
      fetch('/api/sessions/' + encodeURIComponent(sessionId), {
        method: 'PATCH',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: clean.slice(0, 120) })
      }).then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(data.error && data.error.message || t('error'));
          return data;
        });
      }).then(function (data) {
        renamingId = null;
        sessionsList = sessionsList.map(function (s) {
          return s.id === sessionId ? data.session : s;
        });
        renderSidebar();
      }).catch(function (err) {
        feedback.textContent = err.message;
        renamingId = null;
        renderSidebar();
      });
    }

    function deleteSession(sessionId) {
      if (busy) return;
      fetch('/api/sessions/' + encodeURIComponent(sessionId), {
        method: 'DELETE',
        credentials: 'same-origin'
      }).then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(data.error && data.error.message || t('error'));
          return data;
        });
      }).then(function () {
        confirmDeleteId = null;
        sessionsList = sessionsList.filter(function (s) { return s.id !== sessionId; });
        if (activeSessionId === sessionId) {
          destroyAllMaps();
          openMapKeys.clear();
          activeSessionId = null;
          turns = [];
          feedback.textContent = '';
          render();
        }
        renderSidebar();
      }).catch(function (err) {
        feedback.textContent = err.message;
        confirmDeleteId = null;
        renderSidebar();
      });
    }

    function clearAllSessions() {
      if (busy) return;
      fetch('/api/sessions', {
        method: 'DELETE',
        credentials: 'same-origin'
      }).then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(data.error && data.error.message || t('error'));
          return data;
        });
      }).then(function () {
        confirmClearAll = false;
        confirmDeleteId = null;
        renamingId = null;
        destroyAllMaps();
        openMapKeys.clear();
        activeSessionId = null;
        turns = [];
        sessionsList = [];
        historyQuery = '';
        historySearch.value = '';
        feedback.textContent = '';
        render();
        renderSidebar();
      }).catch(function (err) {
        feedback.textContent = err.message;
        confirmClearAll = false;
        renderSidebar();
      });
    }

    function renderSidebar() {
      sessionListEl.textContent = '';
      if (!sessionsList.length) {
        sessionListEl.appendChild(el('p', 'assistant-history-empty',
          historyQuery ? t('historyNoMatch') : t('historyEmpty')));
      } else {
        var buckets = { today: [], yesterday: [], prev7Days: [], older: [] };
        sessionsList.forEach(function (s) {
          buckets[dateBucket(s.updated_at || s.created_at)].push(s);
        });
        ['today', 'yesterday', 'prev7Days', 'older'].forEach(function (bucketKey) {
          var items = buckets[bucketKey];
          if (!items.length) return;
          var group = el('div', 'assistant-session-group');
          group.appendChild(el('div', 'assistant-session-group-label', t(bucketKey)));
          items.forEach(function (s) {
            group.appendChild(renderSessionRow(s));
          });
          sessionListEl.appendChild(group);
        });
      }

      // Sidebar footer: storage badge + clear all control
      sidebarFooter.textContent = '';
      var badge = el('span', 'assistant-storage-badge' + (persistentStorage ? ' is-persistent' : ''),
        persistentStorage ? t('savedLocally') : t('sessionOnly'));
      sidebarFooter.appendChild(badge);
      if (sessionsList.length) {
        if (confirmClearAll) {
          var bar = el('div', 'assistant-clear-confirm');
          bar.appendChild(el('span', '', t('confirmClear')));
          var yes = button(t('confirm'), function () { clearAllSessions(); }, 'assistant-danger-btn');
          yes.dataset.sessionAction = 'true';
          var no = button(t('cancel'), function () { confirmClearAll = false; renderSidebar(); }, 'assistant-ghost-btn');
          bar.appendChild(yes);
          bar.appendChild(no);
          sidebarFooter.appendChild(bar);
        } else {
          var clearBtn = button(t('clearAll'), function () {
            confirmClearAll = true;
            confirmDeleteId = null;
            renamingId = null;
            renderSidebar();
          }, 'assistant-clear-all-btn');
          clearBtn.dataset.sessionAction = 'true';
          sidebarFooter.appendChild(clearBtn);
        }
      }
      updateControls();
    }

    function renderSessionRow(s) {
      var isActive = s.id === activeSessionId;
      var rowEl = el('div', 'assistant-session-item' + (isActive ? ' is-active' : ''));
      rowEl.dataset.sessionId = s.id;

      if (renamingId === s.id) {
        var form = el('div', 'assistant-rename-form');
        var renameInput = el('input', 'assistant-rename-input');
        renameInput.type = 'text';
        renameInput.value = s.title || '';
        renameInput.maxLength = 120;
        renameInput.setAttribute('aria-label', t('rename'));
        renameInput.addEventListener('keydown', function (e) {
          if (e.key === 'Enter') { e.preventDefault(); submitRename(s.id, renameInput.value); }
          else if (e.key === 'Escape') { e.preventDefault(); renamingId = null; renderSidebar(); }
        });
        var formBtns = el('div', 'assistant-rename-btns');
        formBtns.appendChild(button(t('save'), function () { submitRename(s.id, renameInput.value); }, 'assistant-primary assistant-mini-btn'));
        formBtns.appendChild(button(t('cancel'), function () { renamingId = null; renderSidebar(); }, 'assistant-ghost-btn assistant-mini-btn'));
        form.appendChild(renameInput);
        form.appendChild(formBtns);
        rowEl.appendChild(form);
        requestAnimationFrame(function () { renameInput.focus(); renameInput.select(); });
        return rowEl;
      }

      if (confirmDeleteId === s.id) {
        var confirmBox = el('div', 'assistant-delete-confirm');
        confirmBox.appendChild(el('span', '', t('deleteConfirm')));
        var delYes = button(t('deleteBtn'), function () { deleteSession(s.id); }, 'assistant-danger-btn assistant-mini-btn');
        delYes.dataset.sessionAction = 'true';
        var delNo = button(t('cancel'), function () { confirmDeleteId = null; renderSidebar(); }, 'assistant-ghost-btn assistant-mini-btn');
        confirmBox.appendChild(delYes);
        confirmBox.appendChild(delNo);
        rowEl.appendChild(confirmBox);
        return rowEl;
      }

      var openBtn = el('button', 'assistant-session-btn');
      openBtn.type = 'button';
      openBtn.dataset.sessionAction = 'true';
      if (isActive) openBtn.setAttribute('aria-current', 'true');
      openBtn.addEventListener('click', function () { selectSession(s.id); });

      openBtn.appendChild(el('span', 'assistant-session-title', s.title || 'Untitled'));
      var turnLabel = s.turn_count === 1 ? t('turnOne') : t('turnMany').replace('{n}', String(s.turn_count || 0));
      openBtn.appendChild(el('span', 'assistant-session-meta', turnLabel + ' · ' + formatRelativeTime(s.updated_at || s.created_at)));
      rowEl.appendChild(openBtn);

      var actions = el('div', 'assistant-session-actions');
      var editBtn = el('button', 'assistant-session-icon-btn');
      editBtn.type = 'button';
      editBtn.dataset.sessionAction = 'true';
      editBtn.setAttribute('aria-label', t('rename'));
      editBtn.title = t('rename');
      editBtn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>';
      editBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        renamingId = s.id;
        confirmDeleteId = null;
        confirmClearAll = false;
        renderSidebar();
      });

      var delBtn = el('button', 'assistant-session-icon-btn is-danger');
      delBtn.type = 'button';
      delBtn.dataset.sessionAction = 'true';
      delBtn.setAttribute('aria-label', t('del'));
      delBtn.title = t('del');
      delBtn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>';
      delBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        confirmDeleteId = s.id;
        renamingId = null;
        confirmClearAll = false;
        renderSidebar();
      });

      actions.appendChild(editBtn);
      actions.appendChild(delBtn);
      rowEl.appendChild(actions);
      return rowEl;
    }

    // ---- inline map lifecycle ----------------------------------------------

    function destroyMapsForTurn(turnId) {
      var prefix = turnId + ':';
      Array.from(activeMaps.keys()).forEach(function (key) {
        if (key.indexOf(prefix) === 0) {
          var ctrl = activeMaps.get(key);
          if (ctrl && typeof ctrl.destroy === 'function') ctrl.destroy();
          activeMaps.delete(key);
        }
      });
    }

    function destroyAllMaps() {
      activeMaps.forEach(function (ctrl) {
        if (ctrl && typeof ctrl.destroy === 'function') ctrl.destroy();
      });
      activeMaps.clear();
    }

    function mountInlineAreaMap(mapKey, mountEl, block, toggleBtn) {
      if (!inlineMapApi) return;
      var existing = activeMaps.get(mapKey);
      if (existing) { existing.destroy(); activeMaps.delete(mapKey); }
      mountEl.hidden = false;
      mountEl.textContent = '';
      var ctrl = inlineMapApi.createAreaMap(mountEl, block, { language: language });
      if (ctrl) {
        activeMaps.set(mapKey, ctrl);
        openMapKeys.add(mapKey);
        if (toggleBtn) {
          toggleBtn.textContent = t('hideMap');
          toggleBtn.setAttribute('aria-expanded', 'true');
          toggleBtn.classList.remove('assistant-primary');
        }
      }
    }

    function unmountInlineAreaMap(mapKey, mountEl, toggleBtn) {
      var existing = activeMaps.get(mapKey);
      if (existing) { existing.destroy(); activeMaps.delete(mapKey); }
      openMapKeys.delete(mapKey);
      mountEl.textContent = '';
      mountEl.hidden = true;
      if (toggleBtn) {
        toggleBtn.textContent = t('showOnMap');
        toggleBtn.setAttribute('aria-expanded', 'false');
        toggleBtn.classList.add('assistant-primary');
      }
    }

    function scrollToBottom(smooth) {
      requestAnimationFrame(function () {
        scrollEl.scrollTo({
          top: scrollEl.scrollHeight,
          behavior: smooth ? 'smooth' : 'auto'
        });
      });
    }

    // ---- chat rendering ----------------------------------------------------

    function render(opts) {
      opts = opts || {};
      destroyAllMaps();
      threadEl.textContent = '';
      waiting = turns.some(function (turn) { return turn.status === 'waiting'; });

      if (!turns.length && !pendingMessage) {
        threadEl.appendChild(renderWelcome());
      } else {
        turns.forEach(function (turn) {
          threadEl.appendChild(renderTurn(turn));
        });
        if (pendingMessage) {
          threadEl.appendChild(renderPendingTurn(pendingMessage));
        }
      }

      if (waiting) feedback.textContent = t('pickAbove');
      updateControls();
      if (opts.scroll) scrollToBottom(!!opts.smooth);
    }

    function renderWelcome() {
      var wrap = el('section', 'assistant-welcome');
      wrap.appendChild(el('h2', '', t('emptyTitle')));
      wrap.appendChild(el('p', 'assistant-welcome-body', agentEnabled ? t('emptyBody') : t('noAgent')));
      if (agentEnabled) {
        var grid = el('div', 'assistant-starter-grid');
        t('starters').forEach(function (item) {
          var card = el('button', 'assistant-starter-card');
          card.type = 'button';
          card.dataset.starter = 'true';
          card.appendChild(el('span', 'assistant-starter-tag', item.tag));
          card.appendChild(el('span', 'assistant-starter-text', item.text));
          card.addEventListener('click', function () { send(item.text); });
          grid.appendChild(card);
        });
        wrap.appendChild(grid);
      }
      return wrap;
    }

    function renderPendingTurn(messageText) {
      var entry = el('article', 'assistant-chat-turn is-pending');
      var userRow = el('div', 'assistant-user-row');
      userRow.appendChild(el('div', 'assistant-user-bubble', messageText));
      entry.appendChild(userRow);

      var botRow = el('div', 'assistant-bot-row');
      var metaRow = el('div', 'assistant-bot-meta');
      metaRow.appendChild(el('span', 'assistant-agent-kicker', t('assistantLabel')));
      var badge = el('span', 'assistant-agent-badge', t('statuses').working);
      badge.dataset.status = 'working';
      metaRow.appendChild(badge);
      botRow.appendChild(metaRow);

      var card = el('div', 'assistant-agent-result-card assistant-working-card');
      var dots = el('div', 'assistant-working-dots');
      dots.setAttribute('aria-hidden', 'true');
      dots.appendChild(el('span'));
      dots.appendChild(el('span'));
      dots.appendChild(el('span'));
      card.appendChild(dots);
      card.appendChild(el('span', '', t('busy')));
      botRow.appendChild(card);
      entry.appendChild(botRow);
      return entry;
    }

    function renderTurn(turn) {
      var entry = el('article', 'assistant-chat-turn');
      entry.dataset.agentTurn = turn.id;

      var userRow = el('div', 'assistant-user-row');
      userRow.appendChild(el('div', 'assistant-user-bubble', turn.message));
      entry.appendChild(userRow);

      var botRow = el('div', 'assistant-bot-row');
      var metaRow = el('div', 'assistant-bot-meta');
      metaRow.appendChild(el('span', 'assistant-agent-kicker', t('assistantLabel')));
      var statuses = t('statuses');
      var badge = el('span', 'assistant-agent-badge', statuses[turn.status] || turn.status);
      badge.dataset.status = turn.status;
      metaRow.appendChild(badge);
      botRow.appendChild(metaRow);

      var card = el('div', 'assistant-agent-result-card');
      botRow.appendChild(card);

      var mapBlocks = mapBlocksOf(turn);
      var choosing = !!(turn.pending && turn.status === 'waiting');

      if (turn.answer && !choosing) {
        card.appendChild(renderAnswer(turn.answer));
      }

      mapBlocks.forEach(function (block, idx) {
        card.appendChild(renderMapResult(turn, block, idx));
      });

      if (choosing) {
        card.appendChild(el('h4', '', turn.pending.kind === 'place' ? t('choosePlace') : t('chooseDrawing')));
        if (turn.pending.kind === 'place' && inlineMapApi) {
          var choiceMapMount = el('div', 'inline-map-choice-mount');
          card.appendChild(choiceMapMount);
          var choiceCtrl = inlineMapApi.createChoiceMap(choiceMapMount, turn.pending.choices, function (choice) {
            if (!busy) resume(turn, choice);
          }, { language: language });
          if (choiceCtrl) activeMaps.set(turn.id + ':choice', choiceCtrl);
        }
        var list = el('ol', 'assistant-agent-choices');
        turn.pending.choices.forEach(function (choice) {
          var li = el('li', 'assistant-agent-choice');
          var text = el('div', 'assistant-agent-choice-text');
          var item = choice.item || {};
          text.appendChild(el('strong', '', turn.pending.kind === 'place' ? placeText(item, 'name') : choice.label));
          var extra = turn.pending.kind === 'place' ?
            [placeText(item, 'district'), placeText(item, 'address'), item.kind === 'district_center' ? t('centrePoint') : ''].filter(Boolean).join(' · ') :
            (item.metadata && placeText(item.metadata, 'name') || t('codeOnly'));
          if (extra) text.appendChild(el('span', '', extra));
          li.appendChild(text);
          var choose = button(t('select'), function () { resume(turn, choice); });
          choose.setAttribute('aria-label', t('select') + ': ' + choice.label);
          choose.dataset.agentChoice = 'true';
          choose.dataset.agentActive = 'true';
          li.appendChild(choose);
          list.appendChild(li);
        });
        card.appendChild(list);
        if (turn.pending.kind === 'place') {
          card.appendChild(placeSources(turn.pending.choices.map(function (c) { return c.item || {}; })));
        }
        var cancel = button(t('cancelSearch'), function () {
          request('cancel', { turn_id: turn.id, interrupt_id: turn.pending.interrupt_id });
        }, 'assistant-agent-cancel');
        cancel.dataset.agentChoice = 'true';
        cancel.dataset.agentActive = 'true';
        card.appendChild(cancel);
      }

      var seen = {};
      var tpdmWrap = el('div', 'assistant-agent-tpdm');
      var drawings = el('div', 'assistant-agent-drawings');
      (turn.blocks || []).forEach(function (block) {
        if (block.type === 'tpdm') {
          (block.items || []).forEach(function (item) {
            tpdmWrap.appendChild(renderTpdmItem(item));
          });
        } else if (block.type === 'signs') {
          block.items.forEach(function (sign) {
            if (seen[sign.code]) return;
            seen[sign.code] = true;
            showDrawing(sign, drawings);
          });
        } else if (block.type === 'notice') {
          card.appendChild(el('p', 'assistant-agent-warning', block.message));
        }
      });

      if (tpdmWrap.children.length) {
        var tpdmSection = el('div', 'assistant-agent-tpdm-section');
        tpdmSection.appendChild(el('div', 'assistant-agent-tpdm-heading', t('tpdmSources')));
        tpdmSection.appendChild(tpdmWrap);
        tpdmSection.appendChild(el('p', 'assistant-agent-tpdm-note', t('tpdmNote')));
        card.appendChild(tpdmSection);
      }
      if (drawings.children.length) card.appendChild(drawings);

      if (!choosing) {
        var more = el('div', 'assistant-agent-actions');
        renderActions(turn, more);
        if (more.children.length) card.appendChild(more);
      }

      if (mapBlocks.length) {
        var notes = el('details', 'assistant-agent-data-notes');
        notes.appendChild(el('summary', '', t('dataNotes')));
        notes.appendChild(el('p', '', t('dataNoteText')));
        if (mapBlocks.some(function (b) { return b.truncated; })) notes.appendChild(el('p', '', t('limits')));
        card.appendChild(notes);
      }

      if ((turn.trace || []).length) {
        var trace = el('details', 'assistant-agent-trace');
        var stepUnit = zh() ? ' 步' : (turn.trace.length === 1 ? ' step' : ' steps');
        trace.appendChild(el('summary', '', t('howItRan') + ' · ' + turn.trace.length + stepUnit));
        var steps = el('ol');
        turn.trace.forEach(function (step) {
          var li = el('li');
          li.appendChild(el('code', '', step.node));
          li.appendChild(el('span', '', step.detail));
          steps.appendChild(li);
        });
        trace.appendChild(steps);
        botRow.appendChild(trace);
      }

      entry.appendChild(botRow);
      return entry;
    }

    function mapBlocksOf(turn) {
      return (turn.blocks || []).filter(function (b) { return b.type === 'map'; });
    }

    function renderMapResult(turn, block, idx) {
      var mapKey = turn.id + ':' + idx;
      var box = el('div', 'assistant-agent-map-result');

      var header = el('div', 'assistant-map-result-head');
      var info = el('div', 'assistant-map-result-info');
      info.appendChild(el('h4', '', placeText(block.place || {}, 'name') || t('selected')));
      var scopeRow = el('div', 'assistant-agent-scope');
      scopeRow.appendChild(el('span', '', block.query_scope.radius_km + ' km'));
      scopeRow.appendChild(el('span', '', block.drawing ? block.drawing.code : t('allSigns')));
      info.appendChild(scopeRow);
      header.appendChild(info);

      var count = el('div', 'assistant-agent-count');
      count.appendChild(el('strong', '', block.matched_total.toLocaleString()));
      count.appendChild(el('span', '', t('records')));
      header.appendChild(count);
      box.appendChild(header);

      if (!block.data_complete) {
        box.appendChild(el('p', 'assistant-agent-warning', t('incomplete')));
      }

      var mountEl = el('div', 'inline-map-mount');
      mountEl.hidden = true;

      var actions = el('div', 'assistant-agent-actions');
      var isOpen = openMapKeys.has(mapKey);
      var mapBtn = button(isOpen ? t('hideMap') : t('showOnMap'), function () {
        if (openMapKeys.has(mapKey)) {
          unmountInlineAreaMap(mapKey, mountEl, mapBtn);
        } else {
          mountInlineAreaMap(mapKey, mountEl, block, mapBtn);
          mountEl.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        }
      }, isOpen ? '' : 'assistant-primary');
      mapBtn.dataset.inlineMapToggle = 'true';
      mapBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      actions.appendChild(mapBtn);
      box.appendChild(actions);
      box.appendChild(mountEl);

      if (isOpen) {
        mountInlineAreaMap(mapKey, mountEl, block, mapBtn);
      }

      return box;
    }

    function placeSources(items) {
      var note = el('p', 'assistant-agent-sources', t('placeGuide') + ' ' + t('source') + ': ');
      var added = {};
      items.forEach(function (place) {
        var url = place.source && place.source.url;
        var key = /^https:\/\/www\.map\.gov\.hk\/gs\/api\//.test(url) ? 'lands' :
          /^https:\/\/www\.had\.gov\.hk\//.test(url) ? 'had' : null;
        if (!key || added[key]) return;
        added[key] = true;
        if (Object.keys(added).length > 1) note.appendChild(document.createTextNode(' · '));
        var link = el('a', '', t(key));
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        note.appendChild(link);
      });
      return note;
    }

    function renderActions(turn, target) {
      (turn.actions || []).forEach(function (action) {
        if (action.type === 'show_gallery') {
          target.appendChild(button(t('viewDrawings'), function () {
            sessionStorage.setItem('svgcad_gallery_codes', JSON.stringify(action.codes));
            location.href = 'index.html';
          }));
        }
      });
    }

    function appendInlineBold(parent, text) {
      var parts = String(text || '').split(/(\*\*[^*\n]+\*\*)/g);
      parts.forEach(function (part) {
        if (part.length > 4 && part.slice(0, 2) === '**' && part.slice(-2) === '**') {
          parent.appendChild(el('strong', '', part.slice(2, -2)));
        } else if (part) {
          parent.appendChild(document.createTextNode(part));
        }
      });
    }

    function renderAnswer(text) {
      var wrap = el('div', 'assistant-agent-answer');
      var lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
      var list = null;
      lines.forEach(function (raw) {
        var line = raw.trim();
        if (!line) { list = null; return; }
        var bullet = /^[-•*]\s+(.*)$/.exec(line);
        if (bullet) {
          if (!list) {
            list = el('ul', 'assistant-agent-bullets');
            wrap.appendChild(list);
          }
          var li = document.createElement('li');
          appendInlineBold(li, bullet[1]);
          list.appendChild(li);
        } else {
          list = null;
          var p = document.createElement('p');
          appendInlineBold(p, line);
          wrap.appendChild(p);
        }
      });
      return wrap;
    }

    function renderTpdmItem(item) {
      var box = el('div', 'assistant-agent-tpdm-card');
      var head = el('div', 'assistant-agent-tpdm-head');
      var titleBox = el('div', 'assistant-agent-tpdm-title');
      var url = safeTpdmUrl(item.source_url);
      if (item.kind === 'table') {
        var pageText = item.pdf_page ? (zh() ? '第 ' + item.pdf_page + ' 頁' : 'p. ' + item.pdf_page) : '';
        titleBox.appendChild(el('strong', '', item.table_id + (pageText ? ' · ' + pageText : '')));
        if (item.title) titleBox.appendChild(el('span', '', item.title));
      } else {
        var p1 = item.pdf_page_start, p2 = item.pdf_page_end || p1;
        var pLabel = p1 ? (p1 === p2 ? (zh() ? '第 ' + p1 + ' 頁' : 'p. ' + p1) : (zh() ? '第 ' + p1 + '–' + p2 + ' 頁' : 'pp. ' + p1 + '–' + p2)) : '';
        titleBox.appendChild(el('strong', '', 'TPDM §' + (item.clause_range || item.clause_id) + (pLabel ? ' · ' + pLabel : '')));
        if (item.subsection_title) titleBox.appendChild(el('span', '', item.subsection_title));
      }
      head.appendChild(titleBox);
      if (url) {
        var link = el('a', 'assistant-link', t('openPdfPage'));
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        head.appendChild(link);
      }
      box.appendChild(head);

      if (item.kind === 'table') {
        var wrap = el('div', 'assistant-agent-tpdm-table-wrap');
        var table = el('table', 'assistant-agent-tpdm-table');
        if ((item.headers || []).length) {
          var thead = document.createElement('thead');
          var hr = document.createElement('tr');
          item.headers.forEach(function (h) { hr.appendChild(el('th', '', h)); });
          thead.appendChild(hr);
          table.appendChild(thead);
        }
        var tbody = document.createElement('tbody');
        (item.rows || []).forEach(function (row) {
          var tr = document.createElement('tr');
          row.forEach(function (cell) { tr.appendChild(el('td', '', cell)); });
          tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        wrap.appendChild(table);
        box.appendChild(wrap);
        if (item.remarks) box.appendChild(el('p', 'assistant-agent-tpdm-remarks', item.remarks));
      } else {
        if (item.snippet) box.appendChild(el('p', 'assistant-agent-tpdm-snippet', item.snippet));
        if (item.excerpt && item.excerpt.length > (item.snippet || '').length) {
          var det = el('details', 'assistant-agent-tpdm-excerpt');
          det.appendChild(el('summary', '', t('showExcerpt')));
          det.appendChild(el('pre', '', item.excerpt));
          box.appendChild(det);
        }
        if ((item.referenced_diagrams || []).length) {
          var drow = el('div', 'assistant-agent-tpdm-diagrams');
          drow.appendChild(el('span', '', t('diagrams') + ': '));
          item.referenced_diagrams.forEach(function (diag, idx) {
            if (idx > 0) drow.appendChild(document.createTextNode(' · '));
            var durl = safeTpdmUrl(diag.source_url);
            var dlabel = diag.diagram_id + (diag.pdf_page ? ' (p. ' + diag.pdf_page + ')' : '');
            if (durl) {
              var da = el('a', '', dlabel);
              da.href = durl;
              da.target = '_blank';
              da.rel = 'noopener noreferrer';
              drow.appendChild(da);
            } else {
              drow.appendChild(el('span', '', dlabel));
            }
          });
          box.appendChild(drow);
        }
      }
      return box;
    }

    function showDrawing(sign, target) {
      if (!sign || !/^(TS|RM)_\d+[A-Z]?$/.test(sign.code)) return;
      var card = el('div', 'assistant-agent-drawing');
      var svg = safeAsset(sign.downloads && sign.downloads.svg, sign.code, 'svg');
      var dxf = safeAsset(sign.downloads && sign.downloads.dxf, sign.code, 'dxf');
      if (svg) {
        var preview = el('div', 'assistant-agent-thumbnail');
        if (sign.category === 'RM') preview.classList.add('is-marking');
        var img = el('img');
        img.src = svg;
        img.alt = sign.code;
        preview.appendChild(img);
        card.appendChild(preview);
      }
      var detail = el('div', 'assistant-agent-drawing-detail');
      detail.appendChild(el('strong', '', sign.metadata ? placeText(sign.metadata, 'name') : sign.code));
      detail.appendChild(el('span', '', sign.metadata ? sign.code : t('codeOnly')));
      var links = el('div', 'assistant-agent-downloads');
      [['SVG', svg], ['DXF', dxf]].forEach(function (pair) {
        if (!pair[1]) return;
        var a = el('a', 'assistant-link', pair[0]);
        a.href = pair[1];
        a.download = '';
        links.appendChild(a);
      });
      if (sign.metadata && sign.metadata.source && /^https:\/\//.test(sign.metadata.source.url)) {
        var src = el('a', 'assistant-agent-source', t('source'));
        src.href = sign.metadata.source.url;
        src.target = '_blank';
        src.rel = 'noopener noreferrer';
        links.appendChild(src);
      }
      detail.appendChild(links);
      card.appendChild(detail);
      target.appendChild(card);
    }

    // ---- requests ----------------------------------------------------------

    function send(text) {
      var message = String(text || '').trim();
      if (!message || busy || waiting || !agentEnabled) return;
      pendingMessage = message;
      input.value = '';
      autoSizeInput();
      request('search', {
        message: message,
        language: language,
        context: { page: 'assistant' }
      });
    }

    function resume(turn, choice) {
      request('resume', {
        turn_id: turn.id,
        interrupt_id: turn.pending.interrupt_id,
        choice_id: choice.id
      });
    }

    function removePendingNodes() {
      threadEl.querySelectorAll('.assistant-chat-turn.is-pending').forEach(function (n) { n.remove(); });
    }

    function showPending(messageText) {
      var welcome = threadEl.querySelector('.assistant-welcome');
      if (welcome) welcome.remove();
      removePendingNodes();
      threadEl.appendChild(renderPendingTurn(messageText));
      updateControls();
      scrollToBottom(true);
    }

    function upsertTurnDom(turn) {
      var welcome = threadEl.querySelector('.assistant-welcome');
      if (welcome) welcome.remove();
      removePendingNodes();
      var existing = null;
      threadEl.querySelectorAll('[data-agent-turn]').forEach(function (node) {
        if (node.dataset.agentTurn === turn.id) existing = node;
      });
      if (existing) {
        destroyMapsForTurn(turn.id);
        existing.replaceWith(renderTurn(turn));
      } else {
        threadEl.appendChild(renderTurn(turn));
      }
      var allNodes = threadEl.querySelectorAll('[data-agent-turn]');
      for (var i = 0; i < allNodes.length - 20; i++) {
        destroyMapsForTurn(allNodes[i].dataset.agentTurn);
        allNodes[i].remove();
      }
      waiting = turns.some(function (item) { return item.status === 'waiting'; });
      if (waiting) feedback.textContent = t('pickAbove');
      updateControls();
      scrollToBottom(true);
    }

    function request(operation, payload) {
      if (busy) return;
      busy = true;
      feedback.textContent = t('busy');
      if (operation === 'search') showPending(pendingMessage);
      else updateControls();
      payload.request_id = crypto.randomUUID();
      fetch('/api/agent/' + operation, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }).then(function (r) {
        return r.json().then(function (data) {
          if (!r.ok) throw new Error(data.error && data.error.message || t('error'));
          return data;
        });
      }).then(function (data) {
        var index = turns.findIndex(function (turn) { return turn.id === data.turn.id; });
        if (index < 0) turns.push(data.turn); else turns[index] = data.turn;
        turns = turns.slice(-20);
        if (data.session && data.session.id) {
          activeSessionId = data.session.id;
        }
        pendingMessage = null;
        feedback.textContent = data.turn.status === 'waiting' ? t('pickAbove') : '';
        busy = false;
        upsertTurnDom(data.turn);
        loadSessionsList();
        if (data.turn.status !== 'waiting') input.focus();
      }).catch(function (error) {
        pendingMessage = null;
        busy = false;
        removePendingNodes();
        if (!turns.length && !threadEl.querySelector('.assistant-welcome')) render();
        if (operation === 'search' && !input.value && payload.message) {
          input.value = payload.message;
          autoSizeInput();
        }
        feedback.textContent = error.message;
      }).finally(function () {
        busy = false;
        updateControls();
      });
    }

    // ---- initialization ----------------------------------------------------

    applyWords();
    syncSidebarLayout();
    render();
    renderSidebar();

    var params = new URLSearchParams(location.search);
    var askParam = params.get('ask');
    if (askParam) {
      params.delete('ask');
      var cleanQuery = params.toString();
      window.history.replaceState(
        window.history.state,
        '',
        location.pathname + (cleanQuery ? '?' + cleanQuery : '') + location.hash
      );
    }

    Promise.all([
      fetch('/api/agent/history', { credentials: 'same-origin', cache: 'no-store' })
        .then(function (r) { if (!r.ok) throw new Error('history'); return r.json(); })
        .catch(function () { return { turns: [] }; }),
      loadSessionsList()
    ]).then(function (results) {
      var historyData = results[0] || { turns: [] };
      var sessionsData = results[1] || {};
      turns = historyData.turns || [];
      activeSessionId = (turns.length && sessionsData.active_id) ? sessionsData.active_id : null;
      render({ scroll: turns.length > 0, smooth: false });
      renderSidebar();

      if (askParam) {
        // Gallery / Map hand-offs start a fresh conversation while keeping previous chats in sidebar.
        var ready = activeSessionId
          ? startNewChat()
          : Promise.resolve();
        ready.then(function () { send(askParam); });
      } else if (agentEnabled && !waiting) {
        input.focus();
      }
    });
  }
})();
