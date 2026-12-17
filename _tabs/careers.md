---
title: 경력 & 업무 히스토리
icon: fas fa-briefcase
order: 2
permalink: /careers/
---

{% comment %}
  화면 구성
  1. 회사별 타임라인: _data/careers.yml의 회사 → 역할 → 주요 업무 → 관련 블로그 글
  2. 전체 글 연대기: 모든 글을 연도별 폴더로 묶어 접어 둔다. 한 해에 글이 90편 가까이 되는 해도 있어 펼쳐 두면 다시 긴 목록이 된다

  예전에는 Chirpy archives 레이아웃으로 모든 글을 날짜순 한 줄씩 나열했다. 글이 100편을 넘자 시리즈 한 편 한 편이
  줄을 차지해 경력의 흐름이 묻혔다. 그래서 회사·업무 단위로 먼저 보여주고, 날짜순 목록은 아래로 내려 접어 두었다.

  가독성 원칙 (첫 버전에서 업무 아래에 폴더와 긴 글 제목을 세로로 쌓았더니 업무보다 글이 더 눈에 띄었다)
  - 업무 제목을 가장 진하게 둔다. 관련 글은 작은 칩 한 줄로만 보여주고, 칩을 누를 때만 글 목록을 펼친다
  - 시리즈가 아닌 단독 글은 "관련 글" 칩 하나로 묶는다
  - 연결된 글이 없는 업무는 아래에 작은 글씨 목록("그 밖의 업무")으로 모은다. 한 줄로 이어 붙이면 긴 문장끼리 붙어 오히려 읽기 어렵다
  - 선은 회사를 잇는 타임라인 하나만 남긴다

  시리즈는 글 파일 이름의 앞머리(prefix)로 모은다. 기존 글 front matter를 고치지 않아도 되고,
  같은 앞머리로 새 글을 쓰면 자동으로 들어간다.

  {::nomarkdown}으로 감싸는 이유와 Liquid 공백 제거 문법을 쓰지 않는 이유는 _tabs/studio.md 주석과 같다.
{% endcomment %}

{::nomarkdown}

{% assign oldest_first = site.posts | reverse %}
{% assign panel_n = 0 %}

<p class="cr-intro">회사별로 맡은 역할과 주요 업무, 그리고 그 업무를 다룬 블로그 글을 모아둔 곳이다.</p>

<div class="cr-timeline">
{% for career in site.data.careers %}
  <section class="cr-company">
    <div class="cr-head">
      <h2 class="cr-name">{{ career.company }}</h2>
      <span class="cr-period">{{ career.period }}</span>
    </div>
    <p class="cr-meta">{{ career.team }} · {{ career.position }}</p>
    <p class="cr-role">{{ career.role }}</p>

    {% assign other_duties = "" | split: "" %}
    {% for duty in career.duties %}
      {% unless duty.series or duty.posts %}
        {% assign other_duties = other_duties | push: duty.title %}
        {% continue %}
      {% endunless %}
      <div class="cr-duty">
        <p class="cr-duty-title">{{ duty.title }}</p>
        {% comment %} 칩과 패널을 순서대로 모은 뒤, 칩 한 줄 → 패널들 순서로 출력한다 {% endcomment %}
        {% capture chips %}{% endcapture %}
        {% capture panels %}{% endcapture %}
        {% for series in duty.series %}
          {% comment %} prefix는 문자열 하나 또는 목록이다. join → split으로 항상 목록으로 맞춘다 {% endcomment %}
          {% assign prefixes = series.prefix | join: "," | split: "," %}
          {% assign matched = "" | split: "" %}
          {% for post in oldest_first %}
            {% for prefix in prefixes %}
              {% assign head = post.slug | slice: 0, prefix.size %}
              {% if head == prefix %}
                {% assign matched = matched | push: post %}
                {% break %}
              {% endif %}
            {% endfor %}
          {% endfor %}
          {% assign panel_n = panel_n | plus: 1 %}
          {% capture chip %}<button type="button" class="cr-chip" aria-expanded="true" aria-controls="cr-panel-{{ panel_n }}"><i class="far fa-folder fa-fw" aria-hidden="true"></i> {{ series.name }} <span class="post-count">{{ matched.size }}</span></button>{% endcapture %}
          {% capture panel %}<div class="cr-panel" id="cr-panel-{{ panel_n }}"><ul class="post-rows">{% for post in matched %}{% include post-row.html post=post %}{% endfor %}</ul></div>{% endcapture %}
          {% assign chips = chips | append: chip %}
          {% assign panels = panels | append: panel %}
        {% endfor %}
        {% if duty.posts %}
          {% assign singles = "" | split: "" %}
          {% for slug in duty.posts %}
            {% assign single = site.posts | where: "slug", slug | first %}
            {% if single %}{% assign singles = singles | push: single %}{% endif %}
          {% endfor %}
          {% assign panel_n = panel_n | plus: 1 %}
          {% capture chip %}<button type="button" class="cr-chip" aria-expanded="true" aria-controls="cr-panel-{{ panel_n }}"><i class="far fa-file-lines fa-fw" aria-hidden="true"></i> 관련 글 <span class="post-count">{{ singles.size }}</span></button>{% endcapture %}
          {% capture panel %}<div class="cr-panel" id="cr-panel-{{ panel_n }}"><ul class="post-rows">{% for post in singles %}{% include post-row.html post=post %}{% endfor %}</ul></div>{% endcapture %}
          {% assign chips = chips | append: chip %}
          {% assign panels = panels | append: panel %}
        {% endif %}
        <div class="cr-chips">{{ chips }}</div>
        {{ panels }}
      </div>
    {% endfor %}

    {% if other_duties.size > 0 %}
    {% comment %} 글이 연결된 업무가 하나도 없는 회사는 "그 밖의"가 어색하므로 "주요 업무"로 부른다 {% endcomment %}
    {% if other_duties.size == career.duties.size %}{% assign others_label = "주요 업무" %}{% else %}{% assign others_label = "그 밖의 업무" %}{% endif %}
    <div class="cr-others">
      <p class="cr-others-label">{{ others_label }}</p>
      <ul>{% for title in other_duties %}<li>{{ title }}</li>{% endfor %}</ul>
    </div>
    {% endif %}
  </section>
{% endfor %}
</div>

<h2 class="cr-archive-title">전체 글 연대기</h2>
<p class="cr-archive-desc">블로그에 올린 모든 글을 연도별로 모았다.</p>
<div class="post-tree">
{% assign by_year = site.posts | group_by_exp: "post", "post.date | date: '%Y'" %}
{% for year in by_year %}
  {% include series-folder.html name=year.name posts=year.items %}
{% endfor %}
</div>

<style>
  /* 색은 Chirpy CSS 변수만 쓴다. 라이트/다크 모드에 따라 값이 바뀌므로 다크 모드 규칙이 따로 필요 없다 */
  .cr-intro, .cr-archive-desc { color: var(--text-muted-color); }
  /* 회사 사이를 세로선과 점으로 잇는 타임라인. 화면의 선은 이것 하나만 둔다 */
  .cr-timeline { border-left: 2px solid var(--btn-border-color); margin: 1.5rem 0 2.5rem .5rem; padding-left: 1.5rem; }
  .cr-company { position: relative; padding-bottom: 2.25rem; }
  .cr-company::before {
    content: ""; position: absolute; left: calc(-1.5rem - 7px); top: .55rem;
    width: 12px; height: 12px; border-radius: 50%; background: var(--link-color);
    box-shadow: 0 0 0 4px var(--main-bg);
  }
  .cr-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 12px; }
  .cr-name { font-size: 1.4rem; margin: 0; }
  .cr-period { font-size: .9rem; color: var(--text-muted-color); }
  .cr-meta { margin: .2rem 0 0; font-size: .9rem; color: var(--text-muted-color); }
  .cr-role { margin: .6rem 0 1.25rem; color: var(--text-color); }

  .cr-duty { margin-bottom: 1.1rem; }
  .cr-duty-title { margin: 0 0 .4rem; font-weight: 700; color: var(--text-color); }
  .cr-chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .cr-chip {
    display: inline-flex; align-items: center; gap: 4px;
    font: inherit; font-size: .82rem; color: var(--text-muted-color); background: none; cursor: pointer;
    border: 1px solid var(--btn-border-color); border-radius: 999px; padding: 3px 12px;
  }
  .cr-chip:hover { color: var(--text-color); border-color: var(--text-muted-color); }
  .cr-chip[aria-expanded="true"] { color: var(--link-color); border-color: var(--link-color); }
  .cr-chip:focus-visible { outline: 2px solid var(--link-color); outline-offset: 2px; }
  .cr-panel { margin: .5rem 0 0 .25rem; }
  .cr-panel[hidden] { display: none; }
  .cr-panel .post-rows { margin: 0; }
  .cr-panel .post-rows li { padding: 7px 0; font-size: .92rem; }

  .cr-others { margin-top: .25rem; font-size: .92rem; color: var(--text-muted-color); }
  .cr-others-label { margin: 0 0 .25rem; font-weight: 700; color: var(--text-color); }
  .cr-others ul { margin: 0; padding-left: 1.1rem; }
  .cr-others li { margin: .15rem 0; }
  .cr-archive-title { margin-top: 1rem; }
</style>

<script>
  /* 칩을 누르면 그 업무의 글 목록을 펼친다. 한 업무 안에서는 하나만 펼친다.
     HTML에는 패널을 모두 펼친 채로 두고 여기서 접는다. JS가 없으면 글 목록이 그대로 다 보인다(점진적 향상) */
  (() => {
    document.querySelectorAll('.cr-duty').forEach(duty => {
      const chips = [...duty.querySelectorAll('.cr-chip')];
      const panelOf = chip => document.getElementById(chip.getAttribute('aria-controls'));
      const setOpen = (chip, open) => { chip.setAttribute('aria-expanded', open); panelOf(chip).hidden = !open; };
      chips.forEach(chip => {
        setOpen(chip, false);
        chip.addEventListener('click', () => {
          const willOpen = chip.getAttribute('aria-expanded') !== 'true';
          chips.forEach(c => setOpen(c, false));
          setOpen(chip, willOpen);
        });
      });
    });
  })();
</script>

{:/nomarkdown}
