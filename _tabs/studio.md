---
title: 스튜디오
icon: fas fa-palette
order: 6
permalink: /studio/
# 예전 게임 탭 주소. 외부에 공유된 /game/#city-rush 같은 링크도 살리기 위해
# _layouts/redirect.html에서 # 뒷부분을 그대로 붙여 이동시킨다
redirect_from:
  - /game/
---

{% comment %}
  화면 구성: [게임] / [제작 노트] 두 개의 화면 탭.
  - 게임: _data/games.yml의 카드 목록 + 플레이어
  - 제작 노트: categories가 [스튜디오, 게임 제작, 시리즈명] / [스튜디오, 영상 제작, 시리즈명]인 글을 시리즈 폴더로 묶어 자동으로 모은다 (_includes/studio-post-list.html)
  - 주소의 # 으로 탭을 고른다. #notes → 제작 노트, #게임id → 게임 탭에서 해당 게임을 바로 연다, 그 외 → 게임 탭
  - JS가 없으면 탭 버튼을 숨긴 채 두 영역을 위아래로 모두 보여준다(점진적 향상)

  카드를 누르면 페이지를 떠나지 않고 이 탭 안의 플레이어(dialog)에서 게임을 연다.
  - 카드는 게임 주소를 가리키는 <a>라서 JS가 없거나 Ctrl/⌘+클릭하면 새 탭으로 그대로 열린다(점진적 향상)
  - /studio/#city-rush 처럼 id를 붙이면 해당 게임이 바로 열린다(id가 없으면 url의 마지막 경로). 블로그 글에서는 게임을 임베드하지 않고 이 주소로 링크한다
  - 플레이어를 닫으면 iframe을 제거한다. WebGL 게임은 떠 있는 동안 계속 GPU를 쓰기 때문이다
  - 아래 HTML 전체를 {::nomarkdown}으로 감싼다. kramdown은 빈 줄이 없거나 들여쓴 HTML을 마크다운 문단으로 해석해
    태그가 글자로 노출되므로, 마크다운 변환에서 통째로 제외하는 편이 확실하다.
    같은 이유로 Liquid 공백 제거 문법(태그 괄호 안쪽의 하이픈)은 블록 경계의 빈 줄을 지울 수 있어 쓰지 않는다
{% endcomment %}

{::nomarkdown}

{% assign game_notes = site.categories["스튜디오"] | where_exp: "p", "p.categories[1] == '게임 제작'" %}
{% assign video_notes = site.categories["스튜디오"] | where_exp: "p", "p.categories[1] == '영상 제작'" %}
{% assign note_count = game_notes.size | plus: video_notes.size %}

<p class="st-intro">업무 밖에서 직접 기획하고 만든 게임과 영상, 그리고 그 제작 노트를 모아둔 곳이다.</p>

<div class="st-tabs" role="tablist" aria-label="스튜디오 메뉴" hidden>
  <button type="button" role="tab" id="st-tab-games" aria-controls="games" data-panel="games">게임 <span class="st-count">{{ site.data.games.size }}</span></button>
  <button type="button" role="tab" id="st-tab-notes" aria-controls="notes" data-panel="notes">제작 노트 <span class="st-count">{{ note_count }}</span></button>
</div>

<section id="games" class="st-panel" role="tabpanel" aria-labelledby="st-tab-games">
<h2 class="st-heading">게임</h2>
<div class="game-grid">
{% for game in site.data.games %}
  {% comment %} id가 없는 기존 항목은 url의 마지막 경로를 id로 쓴다(…/world-bomb-war-game/ → world-bomb-war-game) {% endcomment %}
  {% comment %} split 결과 끝의 빈 문자열 처리가 Liquid 구현마다 달라, 비어 있지 않은 마지막 조각을 직접 찾는다 {% endcomment %}
  {% assign gid = "" %}
  {% assign parts = game.url | split: "/" %}
  {% for part in parts %}{% if part != "" %}{% assign gid = part %}{% endif %}{% endfor %}
  {% if game.id %}{% assign gid = game.id %}{% endif %}
  <a class="game-card" id="{{ gid }}" href="{{ game.url }}" target="_blank" rel="noopener"
     data-game-id="{{ gid }}" data-game-title="{{ game.title }}" data-game-source="{{ game.source }}">
    {% if game.thumbnail %}
    {% comment %}
      썸네일은 img 태그가 아닌 배경 이미지로 넣는다. Chirpy(_includes/refactor-content.html)는 본문의 모든 img를
      이미지 확대용 a 태그로 감싸고 class를 떼어낸다. 카드(a) 안에 a가 또 생기면 브라우저가 카드를 둘로 쪼개
      썸네일만 따로 눌리고(이미지 확대) 카드 영역이 어긋난다
    {% endcomment %}
    <div class="game-thumb" role="img" aria-label="{{ game.title }} 플레이 화면" style="background-image: url('{{ game.thumbnail | relative_url }}')"></div>
    {% else %}
    {% comment %} 썸네일이 없어도 카드 높이·모양이 맞도록 같은 비율의 기본 커버를 둔다 {% endcomment %}
    <div class="game-thumb game-cover" aria-hidden="true">{{ game.icon | default: "🎮" }}</div>
    {% endif %}
    <div class="game-body">
      <div class="game-category">{{ game.category | default: "Web Game" }}</div>
      <div class="game-title">{{ game.icon | default: "🎮" }} {{ game.title }}</div>
      <div class="game-desc">{{ game.description }}</div>
      {% if game.controls %}
      <div class="game-controls">{{ game.controls }}</div>
      {% endif %}
      <div class="game-play">▶ 플레이</div>
    </div>
  </a>
{% endfor %}
</div>
</section>

<section id="notes" class="st-panel" role="tabpanel" aria-labelledby="st-tab-notes">
<h2 class="st-heading">제작 노트</h2>
{% comment %} 새 종류(예: 음악)를 추가하려면 아래처럼 include 한 줄과 [스튜디오, 음악 제작, 시리즈명] 카테고리만 쓰면 된다 {% endcomment %}
{% include studio-post-list.html heading="게임" posts=game_notes empty="아직 올린 게임 제작 노트가 없다." %}
{% include studio-post-list.html heading="영상" posts=video_notes empty="AI 단편 드라마 「푸른 빛이 끝나는 곳」 제작 노트를 준비하고 있다." %}
</section>

<dialog id="game-player" aria-labelledby="game-player-title">
  <div class="gp-bar">
    <strong id="game-player-title" class="gp-title"></strong>
    <span class="gp-actions">
      <button type="button" class="gp-full">전체 화면</button>
      <a class="gp-source" href="#" target="_blank" rel="noopener">소스</a>
      <a class="gp-newtab" href="#" target="_blank" rel="noopener">새 탭</a>
      <button type="button" class="gp-close" aria-label="닫기">✕</button>
    </span>
  </div>
  <div class="gp-frame"></div>
</dialog>

<style>
  /* 화면 탭·제작 노트 목록은 Chirpy 색 변수(--text-color 등)만 쓴다.
     변수 값이 라이트/다크 모드에 따라 바뀌므로 다크 모드 규칙을 따로 둘 필요가 없다 */
  .st-intro { color: var(--text-muted-color); }
  .st-tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--btn-border-color); margin: 1.25rem 0 .5rem; }
  .st-tabs[hidden] { display: none; }
  .st-tabs button {
    font: inherit; font-weight: 600; color: var(--text-muted-color); background: none;
    border: 0; border-bottom: 3px solid transparent; margin-bottom: -1px; padding: 10px 16px; cursor: pointer;
  }
  .st-tabs button:hover { color: var(--text-color); }
  .st-tabs button[aria-selected="true"] { color: var(--text-color); border-bottom-color: var(--link-color); }
  .st-tabs button:focus-visible { outline: 2px solid var(--link-color); outline-offset: -2px; }
  .st-count { font-size: .8em; font-weight: 400; color: var(--text-muted-color); }
  .st-panel[hidden] { display: none; }
  .st-heading { margin-top: 1.5rem; }
  .st-subheading { font-size: 1.15rem; margin-top: 1.75rem; }
  .st-post-list { list-style: none; padding-left: 0; }
  .st-post-list li {
    display: flex; justify-content: space-between; align-items: baseline; gap: 12px;
    padding: 10px 0; border-bottom: 1px solid var(--main-border-color);
  }
  .st-post-list time { flex-shrink: 0; font-size: .85rem; color: var(--text-muted-color); }
  .st-empty { color: var(--text-muted-color); }
  /* 제작 노트 디렉터리: 묶음(h3) 아래에 시리즈 폴더(<details>)를 들여 쓴다 */
  .st-tree { margin-left: .4rem; padding-left: 1rem; border-left: 1px solid var(--btn-border-color); }
  .st-folder > summary {
    list-style: none; cursor: pointer; padding: 8px 0; font-weight: 600; color: var(--text-color);
  }
  .st-folder > summary::-webkit-details-marker { display: none; } /* Safari 기본 삼각형 숨김 */
  .st-folder > summary:hover { color: var(--link-color); }
  .st-folder > summary:focus-visible { outline: 2px solid var(--link-color); outline-offset: 2px; }
  .st-folder .st-icon-open, .st-folder[open] .st-icon-closed { display: none; }
  .st-folder[open] .st-icon-open { display: inline-block; }
  .st-folder > .st-post-list { margin: 0 0 .5rem 1.6rem; }
  .st-standalone { margin-top: .25rem; }
  /* 모바일은 날짜를 제목 아래로 내린다. 긴 제목 옆에 날짜가 붙으면 제목이 세로로 찌그러진다 */
  @media (max-width: 576px) {
    .st-post-list li { flex-direction: column; gap: 2px; }
  }

  .game-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; margin-top: 1rem; }
  .game-card {
    display: flex; flex-direction: column; border-radius: 16px; overflow: hidden;
    border: 1px solid #e2e8f0 !important; /* Chirpy 본문 링크 밑줄(border-bottom)을 덮어쓴다 */
    background: linear-gradient(135deg, #f0f4ff 0%, #fafafa 100%);
    text-decoration: none !important;
    transition: transform .15s, box-shadow .15s;
  }
  .game-card:hover { transform: translateY(-2px); box-shadow: 0 8px 24px rgba(99, 102, 241, .18); }
  .game-card:focus-visible { outline: 3px solid #6366f1; outline-offset: 2px; }
  .game-thumb { display: block; width: 100%; aspect-ratio: 16 / 10; background-size: cover; background-position: center; }
  .game-body { padding: 18px 20px 20px; display: flex; flex-direction: column; flex: 1; }
  .game-cover {
    display: flex; align-items: center; justify-content: center; font-size: 56px;
    background: radial-gradient(circle at 50% 40%, #e0e7ff, #c7d2fe);
  }
  .game-category { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .1em; color: #6366f1; margin-bottom: 6px; }
  .game-title { font-size: 17px; font-weight: 700; color: #1e293b; margin-bottom: 4px; }
  .game-desc { font-size: 13px; color: #64748b; line-height: 1.55; }
  .game-controls { font-size: 12px; color: #94a3b8; margin-top: 8px; }
  .game-play { margin-top: auto; padding-top: 14px; font-size: 13px; font-weight: 700; color: #6366f1; }

  /* 다크 모드: Chirpy는 토글하면 html[data-mode]를 쓰고, 토글 전에는 시스템 설정을 따른다.
     기존 카드는 밝은 색이 고정이라 다크 모드에서 카드만 하얗게 튀었다 */
  html[data-mode="dark"] .game-card { border-color: #2d3348 !important; background: linear-gradient(135deg, #1e2233 0%, #171a26 100%); }
  html[data-mode="dark"] .game-title { color: #e2e8f0; }
  html[data-mode="dark"] .game-cover { background: radial-gradient(circle at 50% 40%, #2b3150, #1a1e30); }
  html[data-mode="dark"] .game-desc { color: #a0aec0; }
  html[data-mode="dark"] .game-category, html[data-mode="dark"] .game-play { color: #a5b4fc; }
  @media (prefers-color-scheme: dark) {
    html:not([data-mode]) .game-card { border-color: #2d3348 !important; background: linear-gradient(135deg, #1e2233 0%, #171a26 100%); }
    html:not([data-mode]) .game-title { color: #e2e8f0; }
    html:not([data-mode]) .game-cover { background: radial-gradient(circle at 50% 40%, #2b3150, #1a1e30); }
    html:not([data-mode]) .game-desc { color: #a0aec0; }
    html:not([data-mode]) .game-category, html:not([data-mode]) .game-play { color: #a5b4fc; }
  }

  #game-player {
    width: min(1100px, 96vw); max-width: none; height: min(720px, 90vh); max-height: none;
    padding: 0; border: 0; border-radius: 14px; overflow: hidden; background: #0f1220; color: #e8eaf6;
  }
  #game-player[open] { display: flex; flex-direction: column; }
  #game-player::backdrop { background: rgba(5, 8, 20, .72); backdrop-filter: blur(3px); }
  .gp-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 14px; }
  .gp-actions { display: flex; align-items: center; gap: 8px; }
  .gp-actions button, .gp-actions a {
    font: inherit; font-size: .85rem; color: inherit !important; background: rgba(255, 255, 255, .08);
    border: 0 !important; border-radius: 8px; padding: 6px 10px; cursor: pointer; text-decoration: none !important;
  }
  .gp-actions button:hover, .gp-actions a:hover { background: rgba(255, 255, 255, .16); }
  .gp-actions [hidden] { display: none; }
  .gp-frame { flex: 1; min-height: 0; }
  .gp-frame iframe { display: block; width: 100%; height: 100%; border: 0; }
  /* 모바일은 화면 전체를 쓴다. 게임 영역이 작아지면 터치 조향이 불편하다 */
  @media (max-width: 576px) {
    #game-player { width: 100vw; height: 100dvh; border-radius: 0; }
  }
</style>

<script>
  /* 화면 탭. 아래 게임 플레이어 스크립트는 dialog 미지원 브라우저에서 일찍 끝나므로 별도 블록으로 둔다 */
  (() => {
    const tablist = document.querySelector('.st-tabs');
    if (!tablist) return;
    const tabs = [...tablist.querySelectorAll('[role="tab"]')];
    const panels = tabs.map(t => document.getElementById(t.dataset.panel));

    function select(name, { updateHash = false, focus = false } = {}) {
      tabs.forEach((tab, i) => {
        const on = tab.dataset.panel === name;
        tab.setAttribute('aria-selected', on);
        tab.tabIndex = on ? 0 : -1;
        panels[i].hidden = !on;
        if (on && focus) tab.focus();
      });
      /* 제작 노트는 #notes로 남겨 공유·새로고침해도 같은 탭이 열리게 한다. 게임 탭은 기본값이라 #을 지운다 */
      if (updateHash) history.replaceState(null, '', name === 'notes' ? '#notes' : location.pathname + location.search);
    }

    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => select(tab.dataset.panel, { updateHash: true }));
      /* WAI-ARIA 탭 패턴: 좌우 방향키로 탭 이동 */
      tab.addEventListener('keydown', e => {
        if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
        const next = tabs[(i + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
        select(next.dataset.panel, { updateHash: true, focus: true });
      });
    });

    /* 탭이 켜지면 탭 이름과 겹치는 영역 제목은 숨긴다(JS가 없을 때는 제목이 영역을 구분해 준다) */
    document.querySelectorAll('.st-heading').forEach(h => { h.hidden = true; });
    tablist.hidden = false;
    /* #notes면 제작 노트, 그 밖의 #(게임 id 포함)이나 # 없음은 게임 탭 */
    select(location.hash === '#notes' ? 'notes' : 'games');
  })();
</script>

<script>
  (() => {
    const dialog = document.getElementById('game-player');
    if (!dialog || typeof dialog.showModal !== 'function') return; /* dialog 미지원 브라우저는 카드 링크(새 탭)로 동작한다 */
    const frame = dialog.querySelector('.gp-frame');
    const title = dialog.querySelector('.gp-title');
    const newTab = dialog.querySelector('.gp-newtab');
    const source = dialog.querySelector('.gp-source');
    const cards = [...document.querySelectorAll('.game-card')];

    function open(card) {
      const iframe = document.createElement('iframe');
      iframe.src = card.href;
      iframe.title = card.dataset.gameTitle;
      iframe.allow = 'fullscreen; gamepad';
      frame.replaceChildren(iframe);
      title.textContent = card.dataset.gameTitle;
      newTab.href = card.href;
      source.hidden = !card.dataset.gameSource;
      if (card.dataset.gameSource) source.href = card.dataset.gameSource;
      dialog.showModal();
      iframe.focus(); /* 키보드 입력이 바로 게임으로 가도록 */
      /* 주소에 게임 id를 남겨 그대로 공유·새로고침해도 같은 게임이 열리게 한다 */
      history.replaceState(null, '', `#${card.dataset.gameId}`);
    }

    /* 정리는 닫는 즉시 동기로 한다. close 이벤트는 비동기로 전달돼, 무거운 게임이 메인 스레드를 잡고 있으면 늦게 처리된다 */
    function cleanup() {
      if (!frame.firstChild) return;
      frame.replaceChildren(); /* iframe을 지워 게임 루프와 GPU 사용을 멈춘다 */
      history.replaceState(null, '', location.pathname + location.search);
    }
    function close() {
      dialog.close();
      cleanup();
    }
    dialog.addEventListener('close', cleanup); /* ESC로 닫는 경우 */
    dialog.addEventListener('click', e => { if (e.target === dialog) close(); }); /* 바깥(backdrop) 클릭으로 닫기 */
    dialog.querySelector('.gp-close').addEventListener('click', close);
    dialog.querySelector('.gp-full').addEventListener('click', () => frame.querySelector('iframe')?.requestFullscreen?.());

    for (const card of cards) {
      card.addEventListener('click', e => {
        if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return; /* 새 탭 열기 동작은 그대로 둔다 */
        e.preventDefault();
        open(card);
      });
    }

    const initial = cards.find(c => `#${c.dataset.gameId}` === location.hash);
    if (initial) open(initial);
  })();
</script>
{:/nomarkdown}