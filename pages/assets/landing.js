/* Bilingual (EN / 简体中文) product landing page interactions, animations & Docker probe. */
(function () {
  'use strict';

  var STRINGS = {
    en: {
      brandTitle: 'HK Traffic Signs Assistant',
      brandSubtitle: 'Grounded AI engineering assistant for Hong Kong TPDM Volume 3',
      homeLinkAria: 'Hong Kong Traffic Signs & Road Markings Assistant',
      navAria: 'Page sections',
      docsPortalAria: 'Open Engineering Documentation portal',
      langToggleAria: 'Switch language to Simplified Chinese',
      githubAria: 'GitHub repository',
      toTopAria: 'Back to top',
      showcaseTabsAria: 'Assistant preview modes',
      diagramTabsAria: 'Architecture diagrams',
      metricsAria: 'Verified system benchmarks',
      altSpatial: 'Full-page Assistant tab showing persistent session history sidebar, Mong Kok 1 km Stop sign follow-up, embedded inline Leaflet mini-map, and TS_101 CAD downloads',
      altRag: 'Assistant answering a TPDM visibility design rule question with verified citations, clause card, and structured Table 2.3.2.1',
      altLoop: 'LangGraph Agent Loop flowchart: Start to AI Thinks, Tool Lookup, Human Choice, Deterministic Verify Gate with 1x repair, and Finish',
      altPipeline: 'Two-stage SQLite FTS5 RAG pipeline: offline PDF indexing into tpdm.sqlite and read-only runtime retrieval',
      diagramScrollHint: 'Swipe horizontally to inspect diagram ↔',
      navOverview: 'Overview',
      navArch: 'Architecture',
      navQuickstart: 'Quick Start',
      navAssistant: 'Assistant',
      navDocs: 'Docs',
      heroKicker: 'LangGraph Agent · SQLite FTS5 RAG · Hong Kong TPDM Vol. 3',
      heroTitle: 'Grounded AI Assistant for Hong Kong Traffic Signs & Road Markings',
      heroLead: 'Ask design-rule, siting, or spatial sign-audit questions in English, Traditional Chinese, or Cantonese. Every reply runs through a bounded LangGraph control loop with opaque session handles, deterministic numeric verification, inline Leaflet mini-maps, and AutoCAD-ready DXF drawings.',
      ctaDocs: 'Read Engineering Docs →',
      ctaOpenAssistant: 'Open Local Assistant →',
      ctaQuickstart: 'Run Locally (Docker)',
      ctaGithub: 'GitHub Repository ↗',
      tabSpatial: 'Spatial Queries & Inline Map',
      tabRag: 'TPDM Design Rules Q&A',
      capSpatial: 'Multi-turn follow-up in a persisted session: expands Mong Kok Stop signs to 1 km (36 records), renders an interactive Leaflet mini-map inline, and attaches TS_101 SVG/DXF downloads.',
      capRag: 'Answering “When is a Stop sign justified over Give Way?” with verified citations expanded to [TPDM §2.3.2.6–2.3.2.18, pp. 20–22] and the full 5-row Table 2.3.2.1.',
      mIndex: 'Indexed TPDM Vol. 3 clauses & structured tables (Aug 2026)',
      mRecall: 'Layer 3 agentic clause recall & table recall (68-case v2.0)',
      mSafety: 'Near-miss abstention accuracy & vital contradiction rate',
      mData: 'Surveyed HK sign records & downloadable SVG/DXF drawings',
      ovEyebrow: 'Core Capabilities',
      ovTitle: 'Three Local Data Planes Behind One Grounded Agent',
      ovDesc: 'No vector server, no external database, and no unverified prose. Every tool call is schema-validated, bounded, and audited before reaching the UI.',
      p1Title: 'Citation-Backed TPDM Volume 3 RAG',
      p1Body: 'Parses all 764 pages of Hong Kong Transport Department\'s TPDM Volume 3 into numbered clauses, normalized borderless tables, diagram pages, and cross-references. Combines exact code boosts, a 50+ entry Hong Kong Cantonese glossary, and weighted BM25 in immutable read-only SQLite.',
      p1Link: 'Explore RAG internals →',
      p2Title: 'Spatial Analytics & Inline Mini-Maps',
      p2Body: 'Resolves Hong Kong places via local gazetteer + Lands Department API, queries ~157,372 surveyed traffic signs across adaptive split cells inside any 0.01–5 km radius, compares districts, and expands interactive Leaflet mini-maps directly inside chat responses.',
      p2Link: 'Explore spatial engine →',
      p3Title: 'Deterministic Verification & Persistent History',
      p3Body: 'Opaque session handles (`p1`, `c1`, `t1`) prevent coordinate and page-number hallucination. A deterministic verify gate checks every handle and digit with at most 1 bounded repair, while SQLite WAL persistence keeps full sessions and agent memory across restarts.',
      p3Link: 'Explore guardrails →',
      archEyebrow: 'Engineering Deep-Dive',
      archTitle: 'Deterministic Control Loop, Transparent Benchmarks',
      archDesc: 'The LLM acts strictly as a bounded planner inside a verifiable state machine, audited continuously by a 4-layer RAG benchmark and 106 offline tests.',
      dTabLoop: 'LangGraph Agent Loop',
      dTabRag: 'Two-Stage FTS5 RAG Pipeline',
      dc1Title: 'System Architecture',
      dc1Desc: 'Dual-edition topology, container hardening, security boundary, and data planes.',
      dc2Title: 'Agent Control Loop',
      dc2Desc: 'StateGraph transitions, budgets (10 calls / 90 s), HITL interrupt & resume.',
      dc3Title: '4-Layer RAG Benchmark',
      dc3Desc: 'Index audit, IR metrics, agentic recall, TREC/CRAG judge & human calibration.',
      dc4Title: 'API & Tool Reference',
      dc4Desc: 'Complete HTTP contracts, JSON Schemas, rate limits, and SQLite DDLs.',
      dc5Title: 'Architecture Decisions',
      dc5Desc: 'Why FTS5 over vector DB, opaque handles, split storage, and data-only cards.',
      dc6Title: 'Companion Modules & CAD',
      dc6Desc: 'SVG-to-DXF geometric reconstruction, map tiling, and indexing runbooks.',
      qsEyebrow: 'Local Deployment',
      qsTitle: 'Launch the Full Assistant Locally with Docker',
      qsDesc: 'Runs hardened read-only containers bound to `127.0.0.1:8517` with persistent SQLite history. Bring your own DeepSeek, OpenAI, Vercel AI Gateway, or OpenAI-compatible API key.',
      qs1Title: 'Clone & configure `.env`',
      qs2Title: 'Build & start the stack',
      qs3Title: 'Open the local Assistant, Gallery & Map',
      qs3Body: 'Visit `http://localhost:8517/assistant.html` for multi-turn RAG & map chat, or `http://localhost:8517/` for the local Drawing Gallery and Interactive Map.',
      qsGuideLink: 'Full setup & provider guide →',
      copy: 'Copy',
      copied: 'Copied',
      footerAttr: 'Built on Hong Kong Transport Department\'s **TPDM Volume 3 (August 2026)** and **Digitized Traffic Aids Drawings** open data. Provided as a technical reference and drafting aid — always verify against the official PDF and legislation before works submissions.',
      footerDocs: 'Engineering Documentation',
      footerBench: 'RAG Benchmark v2.0',
      drawerSummary: 'Companion Tools & Static Previews',
      drawerNote: 'Standalone static browser tools shipped alongside the Assistant for direct lookup without Docker:',
      drawerGallery: 'Drawing Gallery (1,327 SVG/DXF) →',
      drawerMap: 'Interactive Survey Map (~157k Signs) →',
      drawerCli: 'svg2dxf CAD Converter →',
      toggleLabel: '简体中文',
      pageTitle: 'Hong Kong Traffic Signs & Road Markings Assistant'
    },
    zh: {
      brandTitle: '香港交通标志与道路标记助手',
      brandSubtitle: '面向香港《运输策划及设计手册》第三卷的可验证 AI 工程助手',
      homeLinkAria: '香港交通标志与道路标记助手',
      navAria: '页面章节导航',
      docsPortalAria: '打开工程技术文档站点',
      langToggleAria: '切换界面语言为英文',
      githubAria: 'GitHub 代码仓库',
      toTopAria: '返回顶部',
      showcaseTabsAria: '助手交互演示模式',
      diagramTabsAria: '系统架构流程图',
      metricsAria: '已验证的系统评测指标',
      altSpatial: '智能助手全页界面：展示持久化会话历史侧边栏、旺角 1 公里停车标志多轮追问、内嵌 Leaflet 交互小地图及 TS_101 CAD 图纸下载',
      altRag: '智能助手回答 TPDM 视距设计规范问题：附带经校验的条文引用卡片及结构化 Table 2.3.2.1 表格',
      altLoop: 'LangGraph 智能体循环流程图：从开始到 AI 思考、工具检索、人机确认、确定性校验门（最多 1 次自修复）与完成输出',
      altPipeline: '两阶段 SQLite FTS5 RAG 管线图：离线 PDF 结构化解析至 tpdm.sqlite 与运行时只读检索',
      diagramScrollHint: '左右滑动查看完整架构图 ↔',
      navOverview: '核心能力',
      navArch: '架构设计',
      navQuickstart: '快速部署',
      navAssistant: '智能助手',
      navDocs: '技术文档',
      heroKicker: 'LangGraph 智能体 · SQLite FTS5 RAG · 香港 TPDM 第三卷',
      heroTitle: '可验证的香港交通标志与道路标记 AI 工程助手',
      heroLead: '支持英文、繁体中文及香港粤语工程术语提问。每次回答均在有界 LangGraph 状态机中运行，结合不透明会话句柄、确定性数值校验门、内嵌 Leaflet 交互小地图及 AutoCAD 可直接使用的 DXF 图纸。',
      ctaDocs: '阅读技术文档 →',
      ctaOpenAssistant: '打开本地助手 →',
      ctaQuickstart: '本地部署 (Docker)',
      ctaGithub: 'GitHub 仓库 ↗',
      tabSpatial: '空间统计与内嵌地图',
      tabRag: 'TPDM 规范条文问答',
      capSpatial: '持久化会话中的多轮追问：自动记忆旺角与 TS_101 上下文，将半径扩展至 1 公里（36 条实测记录），在回复内展开交互小地图并附带 SVG/DXF 下载。',
      capRag: '回答“何时设置停车标志而非让路标志”：经校验的句柄自动展开为 [TPDM §2.3.2.6–2.3.2.18, pp. 20–22]，并附带完整 5 行 Table 2.3.2.1。',
      mIndex: '已索引 TPDM 第三卷条文与结构化表格（2026 年 8 月版）',
      mRecall: '第三层智能体条文召回率与表格召回率（68 用例 v2.0）',
      mSafety: '越界拒答准确率与核心事实矛盾率',
      mData: '香港实测交通标志记录与可下载 SVG/DXF 标准图纸',
      ovEyebrow: '核心能力',
      ovTitle: '三大本地数据平面驱动的可验证智能体',
      ovDesc: '零向量数据库依赖、零外部数据库、杜绝无依据编造。每次工具调用在进入界面前均经过严格 Schema 校验与确定性核查。',
      p1Title: '带页码引用的 TPDM 第三卷 RAG',
      p1Body: '离线解析香港运输署 TPDM 第三卷全部 764 页，结构化提取编号条文、无框多行表格、图号页码与交叉引用；运行时在只读不可变 SQLite 中融合精确编码加权、50+ 粤语工程词表与 FTS5 BM25 检索。',
      p1Link: '深入 RAG 引擎 →',
      p2Title: '实测标志空间统计与内嵌小地图',
      p2Body: '结合本地地名库与地政总署 API（HK1980 转 WGS84）解析香港地点，在自适应网格分片上执行 0.01–5 公里半径查询与跨区对比，并直接在对话卡片内展开多缩放层级 Leaflet 小地图。',
      p2Link: '深入空间引擎 →',
      p3Title: '四层护栏校验与持久化会话历史',
      p3Body: '不透明会话句柄（`p1`、`c1`、`t1`）杜绝模型编造坐标与页码；确定性校验门核查每个引用与数字并支持最多 1 次有界自修复；独立 SQLite WAL 会话库跨重启保留对话与推理上下文。',
      p3Link: '深入护栏设计 →',
      archEyebrow: '工程架构深潜',
      archTitle: '确定性控制闭环与透明的四层评测体系',
      archDesc: '大语言模型仅在受控状态机内担任规划器，全程受 4 层 RAG 基准测试与 106 项离线自动化测试持续验证。',
      dTabLoop: 'LangGraph 智能体循环',
      dTabRag: '两阶段 SQLite FTS5 RAG 管线',
      dc1Title: '系统总体架构',
      dc1Desc: '双版本部署拓扑、容器只读加固、安全边界与三大数据平面。',
      dc2Title: '智能体控制循环',
      dc2Desc: 'StateGraph 状态转移、预算控制（10 次调用 / 90 秒）、人机协同中断恢复。',
      dc3Title: '四层 RAG 评测报告',
      dc3Desc: '解析审计、纯检索 IR、智能体召回、TREC/CRAG 评审与人工校准。',
      dc4Title: 'API 与工具契约参考',
      dc4Desc: '18 个 HTTP 接口、8 个工具 JSON Schema、限流策略与 SQLite 表结构。',
      dc5Title: '架构决策记录 (ADR)',
      dc5Desc: '为何选用 FTS5 而非向量库、不透明句柄、双库隔离与数据驱动卡片。',
      dc6Title: '配套模块与 CAD 引擎',
      dc6Desc: 'SVG 转 DXF 几何重构、地图自适应网格切分与离线索引维护指南。',
      qsEyebrow: '本地部署',
      qsTitle: '使用 Docker 一键启动完整智能助手',
      qsDesc: '以只读加固容器运行于 `127.0.0.1:8517`，并持久化 SQLite 会话历史。支持 DeepSeek、OpenAI、Vercel AI Gateway 及任意 OpenAI 兼容接口。',
      qs1Title: '克隆仓库并配置 `.env`',
      qs2Title: '构建并启动容器栈',
      qs3Title: '访问本地智能助手、画廊与地图',
      qs3Body: '打开 `http://localhost:8517/assistant.html` 开始多轮规范与地图问答，或访问 `http://localhost:8517/` 使用本地图纸画廊与交互地图。',
      qsGuideLink: '查看完整部署与模型配置指南 →',
      copy: '复制',
      copied: '已复制',
      footerAttr: '基于香港运输署 **《运输策划及设计手册》第三卷（2026 年 8 月版）** 及 **「数码化交通辅助设施图纸」** 开放数据构建。仅供工程参考与绘图辅助——正式工程呈交前请以官方 PDF 及现行法例为准。',
      footerDocs: '工程技术文档',
      footerBench: 'RAG 评测报告 v2.0',
      drawerSummary: '配套工具与静态预览',
      drawerNote: '随助手附带的独立静态浏览器工具（无需启动 Docker 即可直接访问）：',
      drawerGallery: '标准图纸画廊（1,327 份 SVG/DXF）→',
      drawerMap: '香港实测标志交互地图（约 15.7 万条）→',
      drawerCli: 'svg2dxf CAD 转换引擎 →',
      toggleLabel: 'English',
      pageTitle: '香港交通标志与道路标记助手'
    }
  };

  // Safe pure-DOM inline renderer for `code` and **strong** markers (no innerHTML).
  function renderRichText(node, text) {
    node.textContent = '';
    var parts = String(text).split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
    parts.forEach(function (part) {
      if (!part) return;
      if (part.charAt(0) === '`' && part.charAt(part.length - 1) === '`') {
        var code = document.createElement('code');
        code.textContent = part.slice(1, -1);
        node.appendChild(code);
      } else if (part.slice(0, 2) === '**' && part.slice(-2) === '**') {
        var strong = document.createElement('strong');
        strong.textContent = part.slice(2, -2);
        node.appendChild(strong);
      } else {
        node.appendChild(document.createTextNode(part));
      }
    });
  }

  function loadLang() {
    try {
      var saved = localStorage.getItem('svgcad_landing_lang');
      if (saved === 'en' || saved === 'zh') return saved;
    } catch (e) {}
    return 'en';
  }

  var lang = loadLang();
  var tabUpdaters = [];

  function applyLang(next) {
    lang = next === 'zh' ? 'zh' : 'en';
    var dict = STRINGS[lang];
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';
    document.title = dict.pageTitle;

    document.querySelectorAll('[data-i18n]').forEach(function (node) {
      var key = node.getAttribute('data-i18n');
      if (dict[key] != null) node.textContent = dict[key];
    });

    document.querySelectorAll('[data-i18n-rich]').forEach(function (node) {
      var key = node.getAttribute('data-i18n-rich');
      if (dict[key] != null) renderRichText(node, dict[key]);
    });

    document.querySelectorAll('[data-i18n-aria]').forEach(function (node) {
      var key = node.getAttribute('data-i18n-aria');
      if (dict[key] == null) return;
      node.setAttribute('aria-label', dict[key]);
      if (node.hasAttribute('title')) node.setAttribute('title', dict[key]);
    });

    document.querySelectorAll('[data-i18n-alt]').forEach(function (node) {
      var key = node.getAttribute('data-i18n-alt');
      if (dict[key] != null) node.setAttribute('alt', dict[key]);
    });

    var prefix = lang === 'zh' ? 'docs/zh/' : 'docs/';
    document.querySelectorAll('[data-doc-path]').forEach(function (link) {
      link.setAttribute('href', prefix + (link.getAttribute('data-doc-path') || ''));
    });

    var toggle = document.getElementById('lang-toggle');
    if (toggle) toggle.textContent = dict.toggleLabel;

    try { localStorage.setItem('svgcad_landing_lang', lang); } catch (e) {}

    window.dispatchEvent(new CustomEvent('svgcad:langchange', { detail: { lang: lang } }));
    requestAnimationFrame(function () {
      tabUpdaters.forEach(function (fn) { fn(); });
    });
  }

  var langToggle = document.getElementById('lang-toggle');
  if (langToggle) {
    langToggle.addEventListener('click', function () {
      applyLang(lang === 'en' ? 'zh' : 'en');
    });
  }

  // ---- Sliding tabs with WAI-ARIA keyboard support & zero-CLS panels -------

  function wireTabs(attr, prefix) {
    var buttons = Array.prototype.slice.call(document.querySelectorAll('[' + attr + ']'));
    if (!buttons.length) return;
    var tablist = buttons[0].closest('.showcase-tabs');
    var indicator = tablist ? tablist.querySelector('.tab-indicator') : null;

    function moveIndicator() {
      if (!tablist || !indicator) return;
      var active = tablist.querySelector('.showcase-tab.active');
      if (!active) return;
      indicator.style.width = active.offsetWidth + 'px';
      indicator.style.height = active.offsetHeight + 'px';
      indicator.style.transform = 'translate3d(' + active.offsetLeft + 'px, ' + active.offsetTop + 'px, 0)';
      tablist.classList.add('is-ready');
    }

    function activate(btn, moveFocus) {
      buttons.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('active', on);
        b.setAttribute('aria-selected', String(on));
        b.setAttribute('tabindex', on ? '0' : '-1');
        var panel = document.getElementById(prefix + b.getAttribute(attr));
        if (panel) {
          panel.classList.toggle('is-active', on);
          panel.setAttribute('aria-hidden', String(!on));
          if (on) panel.removeAttribute('inert');
          else panel.setAttribute('inert', '');
        }
      });
      moveIndicator();
      if (moveFocus) btn.focus();
    }

    buttons.forEach(function (btn, idx) {
      btn.addEventListener('click', function () {
        activate(btn, false);
      });
      btn.addEventListener('keydown', function (e) {
        var nextIdx = null;
        if (e.key === 'ArrowRight') nextIdx = (idx + 1) % buttons.length;
        else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + buttons.length) % buttons.length;
        else if (e.key === 'Home') nextIdx = 0;
        else if (e.key === 'End') nextIdx = buttons.length - 1;
        if (nextIdx != null) {
          e.preventDefault();
          activate(buttons[nextIdx], true);
        }
      });
    });

    tabUpdaters.push(moveIndicator);
    moveIndicator();
    requestAnimationFrame(function () {
      if (tablist) tablist.classList.remove('no-anim');
    });

    if (tablist) {
      if ('ResizeObserver' in window) {
        new ResizeObserver(moveIndicator).observe(tablist);
      } else {
        window.addEventListener('resize', moveIndicator);
      }
    }
  }

  wireTabs('data-showcase', 'showcase-panel-');
  wireTabs('data-diagram', 'diagram-panel-');
  applyLang(lang);

  // ---- Header scroll condensing, back-to-top & section scroll-spy ----------

  var hasIO = 'IntersectionObserver' in window;
  var header = document.querySelector('.site-header');
  var topSentinel = document.querySelector('.top-sentinel');
  var toTop = document.getElementById('to-top');

  if (hasIO && header && topSentinel) {
    new IntersectionObserver(function (entries) {
      header.classList.toggle('scrolled', !entries[0].isIntersecting);
    }).observe(topSentinel);
  }

  if (toTop) {
    var TO_TOP_AT = 560;
    var ticking = false;
    window.addEventListener('scroll', function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        toTop.classList.toggle('show', window.scrollY > TO_TOP_AT);
        ticking = false;
      });
    }, { passive: true });

    toTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  var sectionLinks = Array.prototype.slice.call(document.querySelectorAll('[data-section-link]'));
  if (hasIO && sectionLinks.length) {
    var visibleSections = new Map();
    var sectionObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        visibleSections.set(entry.target.id, entry.isIntersecting ? entry.boundingClientRect.top : Infinity);
      });
      var activeId = null;
      var bestTop = Infinity;
      visibleSections.forEach(function (top, id) {
        if (top !== Infinity && Math.abs(top) < bestTop) {
          bestTop = Math.abs(top);
          activeId = id;
        }
      });
      sectionLinks.forEach(function (link) {
        var on = activeId && link.getAttribute('data-section-link') === activeId;
        if (on) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
    }, { rootMargin: '-18% 0px -62% 0px', threshold: 0 });

    sectionLinks.forEach(function (link) {
      var sec = document.getElementById(link.getAttribute('data-section-link'));
      if (sec) sectionObserver.observe(sec);
    });
  }

  // ---- Subtle scroll reveal (progressive, honours reduced motion) ----------

  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var revealNodes = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
  if (hasIO && !reduceMotion && revealNodes.length) {
    document.documentElement.classList.add('js-reveal');
    var revealObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('in');
        revealObserver.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px 40px 0px', threshold: 0.04 });

    revealNodes.forEach(function (el) {
      revealObserver.observe(el);
    });

    // Safety fallback so no element can remain hidden if observer is throttled.
    setTimeout(function () {
      revealNodes.forEach(function (el) { el.classList.add('in'); });
    }, 1200);
  }

  // ---- Clipboard copy with fallback & visual feedback ----------------------

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.top = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        if (ok) resolve();
        else reject(new Error('copy failed'));
      } catch (err) {
        reject(err);
      }
    });
  }

  document.querySelectorAll('.copy-btn').forEach(function (btn) {
    var timer = null;
    btn.addEventListener('click', function () {
      var text = btn.getAttribute('data-copy') || '';
      copyText(text).then(function () {
        if (timer) clearTimeout(timer);
        btn.classList.add('is-copied');
        btn.textContent = STRINGS[lang].copied;
        timer = setTimeout(function () {
          btn.classList.remove('is-copied');
          btn.textContent = STRINGS[lang].copy;
          timer = null;
        }, 1600);
      }).catch(function () {});
    });
  });

  // ---- Reveal local Docker Assistant links only when api_enabled is true ---

  fetch('runtime-config.json', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (cfg) {
      if (cfg && cfg.api_enabled === true && cfg.api_version === 1) {
        document.querySelectorAll('[data-assistant-nav]').forEach(function (el) {
          el.hidden = false;
        });
      }
    })
    .catch(function () {});
})();
