import re
import time
from pathlib import Path
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup
from dateutil import parser
import urllib.robotparser as robotparser

# -----------------------------
# 설정
# -----------------------------
SITEMAP_URL = "https://yozm.wishket.com/magazine/sitemap-news.xml"
BASE_URL = "https://yozm.wishket.com"
DAYS_BACK = 7               # 최근 며칠치를 모을지
DEFAULT_REQUEST_DELAY = 5   # robots.txt에 Crawl-delay가 없을 때 쓸 기본값(초)
TIMEOUT = 30
# 제목을 가져온 비율이 이보다 낮으면 차단된 것으로 보고 발행하지 않는다.
# (링크만 나열된 페이지는 큐레이션으로서 가치가 없다)
MIN_TITLE_RATIO = 0.5

today = datetime.now()
today_str = today.strftime("%Y-%m-%d")

output_dir = Path("_weekly")
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / f"yozmit-{today_str}.md"

headers = {
    # 큐레이션 봇임을 정직하게 밝힘 (예의 + 문제 발생 시 식별 가능)
    "User-Agent": "noah2byte-weekly-digest/1.0 (personal tech blog curation)"
}

# 카테고리 분류 규칙 (순서 = 우선순위)
# 제목에만 적용하며 단어 경계로 매칭한다. URL까지 포함해 부분 문자열로 매칭하면
# 모든 URL의 "magazine/detail"이 "ai"에 걸려 전부 AI / LLM으로 분류된다.
CATEGORY_RULES = [
    ("AI / LLM",         ["ai", "gpt", "llm", "prompt", "rag", "agent", "mcp",
                          "프롬프트", "에이전트", "클로드", "챗gpt", "생성형", "인공지능"]),
    ("DevOps / Infra",   ["kubernetes", "docker", "devops", "ci/cd", "terraform",
                          "쿠버네티스", "도커", "데브옵스", "인프라", "클라우드", "배포"]),
    ("Backend / System", ["api", "server", "backend", "database", "architecture",
                          "서버", "백엔드", "데이터베이스", "아키텍처"]),
    ("Security",         ["security", "oauth", "auth", "attack",
                          "보안", "해킹", "인증", "취약점"]),
    ("Frontend / UX",    ["ui", "ux", "frontend", "design",
                          "프론트엔드", "디자인", "사용자 경험"]),
]


# -----------------------------
# robots.txt
# -----------------------------
rp = robotparser.RobotFileParser()
rp.set_url(f"{BASE_URL}/robots.txt")
try:
    rp.read()
except Exception as e:
    print(f"[WARN] robots.txt load failed: {e}")

# robots.txt에 명시된 Crawl-delay를 실제로 지킨다. 없으면 기본값 사용.
REQUEST_DELAY = rp.crawl_delay(headers["User-Agent"]) or DEFAULT_REQUEST_DELAY
REQUEST_DELAY = float(REQUEST_DELAY)
print(f"[INFO] request delay: {REQUEST_DELAY}s")


def allowed(url: str) -> bool:
    try:
        return rp.can_fetch(headers["User-Agent"], url)
    except Exception:
        return True


# -----------------------------
# 중복 방지: 이미 발행한 URL
# -----------------------------
# 별도 캐시 파일 대신 발행된 마크다운 자체를 기준으로 삼는다.
# 파일을 지우거나 고치면 그대로 반영되므로 캐시와 발행물이 어긋날 일이 없다.
URL_PATTERN = re.compile(r"https://yozm\.wishket\.com/magazine/detail/\d+/?")


def load_published_urls() -> set:
    published = set()
    for md in output_dir.glob("yozmit-*.md"):
        if md == output_file:
            continue  # 같은 날 재실행 시 자기 자신은 제외
        published.update(URL_PATTERN.findall(md.read_text(encoding="utf-8")))
    return published


# -----------------------------
# sitemap 수집
# -----------------------------
# [참고] 로컬에서는 항상 200이 오는데 GitHub Actions(CI)에서는 종종 405가 발생한다.
# UA/헤더를 바꿔도 로컬은 재현되지 않고 CI에서만 발생하는 걸로 봐서,
# 요청 내용이 아니라 "요청이 오는 IP" 자체가 걸리는 것으로 보인다.
#
# - GitHub 호스티드 러너(Ubuntu/Windows)는 Microsoft Azure 데이터센터 IP를 공유해서 쓴다.
#   (공식 문서: https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
# - 이 IP 대역은 api.github.com/meta로 공개되어 있고 매주 바뀐다. GitHub 스스로도
#   "IP가 너무 많고 자주 바뀌니 allowlist 용도로 쓰지 말라"고 안내한다.
# - Cloudflare/AWS WAF 같은 서비스는 이런 클라우드/데이터센터 출신 IP를 자동으로
#   걸러내는 IP 평판 기반 룰(예: Amazon IP reputation list, Bot Control)을 기본 제공한다.
#   실제로 "GitHub Actions 요청이 WAF에 막힌다"는 사례와, 이를 우회하기 위해
#   러너 IP를 임시로 WAF 허용목록에 등록해주는 GitHub Marketplace 액션들도 여럿 있다.
#   (예: Cloudflare 커뮤니티 https://community.cloudflare.com/t/415086,
#        Marketplace "Bypass Cloudflare for Github Action", "waf2-allow-action")
# - 이 사이트(yozm.wishket.com)는 sitemap 응답 헤더가 Server: AmazonS3라 AWS 인프라 위에
#   있는 것으로 보이고, robots.txt에도 봇을 전면 차단하는 조항은 없다(Crawl-delay만 명시).
#
# 종합하면 "요즘IT가 이 스크립트를 콕 집어 차단한다"기보다는, GitHub Actions IP가
# 클라우드 IP 평판 룰에 자동으로 걸리는 것일 가능성이 높다는 정황이다. 다만 요즘IT의
# 실제 WAF 설정을 직접 확인할 방법은 없어 100% 단정할 수는 없다.
#
# 그래서 이 스크립트/워크플로는 이 실패를 전제로 방어적으로 설계했다:
#   - fetch_sitemap() 실패 시 그 주는 발행하지 않고 실패 처리한다(raise SystemExit).
#     [2026-12 교훈] 예전에는 지난 URL 캐시로 폴백했는데, 그 결과 2026-07 ~ 11월
#     약 4개월 동안 같은 13건이 매주 "이번 주 기사"로 재발행됐다. 낡은 데이터를
#     새 데이터처럼 내보내는 것보다 발행하지 않는 쪽이 낫다.
#   - 개별 기사 요청도 막혀 제목 확보율이 MIN_TITLE_RATIO 미만이면 파일을 쓰지 않고 실패 처리
#   - weekly-news.yml의 "Generate YozmIT" 스텝은 continue-on-error로 걸어서,
#     이 스크립트가 실패해도 GeekNews 수집과 커밋/배포는 계속 진행되게 했다.
def fetch_sitemap():
    try:
        r = requests.get(SITEMAP_URL, headers=headers, timeout=TIMEOUT)
        if r.status_code == 200:
            return r
        print(f"[WARN] sitemap status: {r.status_code}")
    except Exception as e:
        print(f"[WARN] sitemap request failed: {e}")
    return None


def collect_urls():
    """sitemap에서 최근 DAYS_BACK일 이내 + 아직 발행하지 않은 URL 목록을 수집."""
    response = fetch_sitemap()
    if not response:
        print("[FATAL] sitemap unavailable - skip this week (no stale fallback)")
        raise SystemExit(1)

    published = load_published_urls()

    soup = BeautifulSoup(response.content, "lxml-xml")
    items = soup.find_all("url")
    week_ago = today.date() - timedelta(days=DAYS_BACK)

    urls = []
    for item in items:
        loc = item.find("loc")
        lastmod = item.find("lastmod")
        if not loc or not lastmod:
            continue

        url = loc.text.strip()
        if not allowed(url):
            continue

        try:
            modified = parser.parse(lastmod.text.strip()).date()
        except Exception:
            continue

        if modified < week_ago:
            continue
        if url in published or url.rstrip("/") + "/" in published:
            continue  # lastmod만 갱신된 옛 글 재수집 방지
        urls.append(url)

    return urls


# -----------------------------
# 제목 가져오기 + 카테고리 분류
# -----------------------------
def classify(title: str) -> str:
    text = title.lower()
    for category, keywords in CATEGORY_RULES:
        for k in keywords:
            # 영문 키워드 앞뒤가 영문자가 아닐 때만 매칭 ("ai"가 "detail"/"email"에 걸리지 않게)
            if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", text):
                return category
    return "General"


def clean_title(title: str) -> str:
    """
    og:title 끝에 붙는 사이트명 접미사(예: ' | 요즘IT')를 제거하고,
    남은 '|'는 이스케이프한다.
    kramdown은 '|'가 포함된 줄을 GFM 테이블로 오인해 [텍스트](링크)
    구문 자체를 깨뜨리므로(테이블 셀로 분해되어 <a> 태그가 아예 생성되지 않음),
    반드시 이스케이프해야 링크가 정상 동작한다.
    """
    title = re.sub(r"\s*\|\s*요즘IT\s*$", "", title).strip()
    return title.replace("|", "\\|")


def fetch_title(url: str) -> str:
    """og:title만 추출. 본문은 저장하지 않는다 (링크 큐레이션 원칙)."""
    try:
        r = requests.get(url, headers=headers, timeout=TIMEOUT)
        if r.status_code != 200:
            print(f"[WARN] article status {r.status_code}: {url}")
            return ""
        page = BeautifulSoup(r.text, "html.parser")
        meta = page.find("meta", property="og:title")
        if meta and meta.get("content"):
            return clean_title(meta["content"])
    except Exception:
        pass
    return ""


# -----------------------------
# 마크다운 생성
# -----------------------------
def write_markdown(grouped: dict):
    with open(output_file, "w", encoding="utf-8") as f:
        # front matter (고정)
        f.write("---\n")
        f.write("layout: page\n")
        f.write(f"title: 요즘IT Weekly - {today_str}\n")
        f.write(f"permalink: /weekly/yozmit/{today_str}/\n")
        f.write("---\n\n")

        f.write(f"# 요즘IT Weekly - {today_str}\n\n")

        # 출처 명시 (저작권 존중 + 큐레이션 성격 명확화)
        f.write(
            "> 본 페이지는 [요즘IT](https://yozm.wishket.com) 매거진의 "
            "공개 아티클을 제목·링크 형태로 큐레이션한 것입니다. "
            "각 글의 저작권은 원저작자 및 요즘IT에 있으며, "
            "제목을 클릭하면 원문으로 이동합니다.\n\n"
        )

        total = sum(len(v) for v in grouped.values())
        f.write(f"이번 주 수집된 아티클: 총 {total}건\n\n")

        # 카테고리 순서를 규칙 순서대로 고정 (General은 맨 뒤)
        ordered = [name for name, _ in CATEGORY_RULES] + ["General"]
        for category in ordered:
            items = grouped.get(category)
            if not items:
                continue
            f.write(f"## {category}\n\n")
            for title, link in items:
                if title:
                    f.write(f"- [{title}]({link})\n")
                else:
                    f.write(f"- <{link}>\n")
            f.write("\n")


# -----------------------------
# main
# -----------------------------
def main():
    urls = collect_urls()
    print(f"[INFO] collected urls: {len(urls)}")

    if not urls:
        print("[WARN] no new articles - nothing to write")
        return

    grouped = {}
    titled = 0
    for url in urls:
        time.sleep(REQUEST_DELAY)
        title = fetch_title(url)
        if title:
            titled += 1
        category = classify(title)
        grouped.setdefault(category, []).append((title, url))

    ratio = titled / len(urls)
    print(f"[INFO] titles fetched: {titled}/{len(urls)}")
    if ratio < MIN_TITLE_RATIO:
        print(f"[FATAL] title ratio {ratio:.0%} < {MIN_TITLE_RATIO:.0%} - likely blocked, not writing")
        raise SystemExit(1)

    write_markdown(grouped)
    print(f"[DONE] created: {output_file}")


if __name__ == "__main__":
    main()