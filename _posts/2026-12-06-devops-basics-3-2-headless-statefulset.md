---
title: "DevOps 기본기 다시 쓰기 (3-2) Headless와 StatefulSet — 출동 번호 대신 직통 연락처 목록을 준다"
date: 2026-12-06 09:10:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

"Headless Service가 뭔가요, 언제 쓰나요"에 장면 하나로 답할 수 있게 된다. 답의 뼈대는 이렇다. **가상 IP 없이 파드 IP를 그대로 주는 Service**이고, 쓰는 경우는 두 가지다. **정해진 파드에 붙어야 할 때**(StatefulSet), 그리고 **모든 파드를 하나씩 봐야 할 때**(모니터링 수집)다.

**앞 편 복습 한 줄:** Service는 "어벤져스" 같은 팀 이름과 출동 번호(ClusterIP)다. 출동 번호의 주인은 없고, 요청자 근처 지부(kube-proxy)가 가능한 멤버(파드) 아무에게나 이어 준다.

장면은 3-1편의 **어벤져스**를 이어 간다.

---

## 먼저 알아 둘 것

### "아무 파드나"가 안 되는 경우

3-1편의 평소 출동은 **어느 멤버가 와도 같았다.** 모두 같은 일을 하고, 따로 기억해 둔 것이 없기 때문이다. 웹 서버나 API 서버 대부분이 이렇다. 이런 걸 **상태가 없다(stateless)**고 한다.

그런데 **데이터를 들고 있는** 것들은 다르다.

- DB는 보통 **원본(주) 하나와 사본(복제본) 여럿**으로 돈다. 쓰기는 **원본에만** 해야 한다
- Git 저장소 서버는 **저장소가 있는 그 서버**에 가야 그 저장소를 읽을 수 있다

이런 걸 **상태가 있다(stateful)**고 한다. 아무 파드에게나 돌려 주는 출동 번호로는 부를 수 없다.

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **stateless / stateful** | 따로 기억해 둔 데이터가 없다 / 있다 |
| **Headless Service** | `clusterIP: None`인 Service. 출동 번호(가상 IP) 없이 **파드 IP 목록**을 준다 |
| **StatefulSet** | 파드마다 **고정된 이름(-0, -1…)과 자기 저장소**를 주는 워크로드. Deployment의 stateful 버전 |
| **PVC** | 파드가 쓰는 저장소 요청서. StatefulSet은 파드마다 하나씩 만든다 |

---

## 한 줄

> **Headless Service는 출동 번호 없이 파드별 직통 번호 목록을 준다. 그래서 고르는 건 부르는 쪽이다. StatefulSet과 함께 쓰면 파드마다 고정 이름이 생겨, IP가 바뀌어도 "그 파드"를 이름으로 찾을 수 있다.**
{: .prompt-tip }

---

## 장면 — 아무 멤버나 되는 출동과, "그 멤버"를 불러야 하는 출동

![아무 멤버나 되는 출동과 그 멤버를 불러야 하는 출동](/assets/img/posts/devops-basics/32-avengers-direct.svg){: w="1000" h="680" }
_①은 3-1편의 평소 출동, ②~④가 이번 편이다. 보라색 글씨가 실제 이름이다_

### ① 평소 출동은 아무 멤버나 와도 된다 — 일반 Service

3-1편의 어벤져스다. 평소 출동은 멤버 A, B, C 누가 와도 같은 일을 한다. 그래서 **출동 번호** 하나로 요청하고, 누가 갈지는 **지부**(kube-proxy)가 정한다.

### ② 스톤 담당은 "그 멤버"에게 직접 연락한다 — Headless

어벤져스에는 **스톤을 지키는 멤버들**도 있다. stone-0은 **진짜 스톤**을, stone-1은 **복제본**을 들고 있다. 스톤을 써야 하는 일이라면 반드시 **진짜를 가진 stone-0**에게 가야 한다.

> 요청자: "스톤 담당 팀 연락처 주세요."
>
> 안내: "이 팀은 **출동 번호가 없습니다.** 대신 직통 연락처 목록을 드리죠. stone-0은 10.244.1.9, stone-1은 10.244.3.4입니다."
>
> 요청자: "진짜 스톤이 필요하니까 **stone-0**에게 직접 연락하자."

출동 번호로 아무에게나 연결되면, 복제본을 든 멤버가 올 수 있다. 그래서 이 팀은 **직통 연락처 목록**만 주고, **누구에게 연락할지는 요청자가 고른다.**

**실제로는:** 출동 번호(가상 IP)가 없는 Service가 **Headless Service**(`clusterIP: None`)다. DNS를 물으면 ClusterIP 하나가 아니라 **파드 IP 목록**이 돌아온다. kube-proxy 규칙(지부의 연결)도 만들지 않는다. 파드를 고르는 건 **클라이언트**다.

### ③ 사람이 바뀌어도 이름과 방패는 이어진다 — StatefulSet

"캡틴 아메리카"는 사람 이름이라기보다 **자리 이름**이다. 영화에서도 그 자리를 다른 사람이 이어받았다. 사람이 바뀌어도 **"캡틴 아메리카"라는 이름은 그대로**이고, **그 방패를 물려받는다.**

> 새 캡틴: "연락처는 바뀌었지만, 저를 찾을 땐 여전히 **captain-0**으로 부르면 됩니다. 방패도 제가 이어받았고요."

**실제로는:** **StatefulSet**은 파드에 `이름-0`, `이름-1`처럼 **순서 있는 고정 이름**을 주고, 파드마다 **자기 PVC**(방패)를 붙인다. 파드가 다시 떠서 IP가 바뀌어도 같은 이름, 같은 PVC를 받는다. Headless Service와 연결하면 `captain-0.captain.app` 같은 **파드별 DNS 이름**이 생긴다(아래 "자세히"에서는 같은 구조를 `archive`라는 이름으로 쓴다).

### ④ 국장은 모든 멤버에게 한 명씩 연락한다 — 두 번째 쓰임

국장이 모든 멤버의 상태를 점검한다. 출동 번호로 걸면 매번 **그중 한 명**만 온다. 그러면 나머지 멤버는 점검을 못 받는다.

> 국장: "출동 번호 말고 **직통 연락처 목록**을 줘. 한 명씩 빠짐없이 확인하겠다."

**실제로는:** Prometheus 같은 모니터링 도구는 **모든 대상을 하나씩** 수집해야 한다. 가상 IP로 묶으면 한 곳만 수집된다. 그래서 수집 대상 목록을 얻는 데 Headless Service를 쓴다.

---

## 눈 감고 떠올리기

1. 평소 출동은 **아무 멤버나** 와도 되니 출동 번호 하나 (일반 Service, stateless)
2. 스톤 담당은 **진짜를 가진 멤버를 골라** 연락해야 하니 **직통 연락처 목록** (Headless, 고르는 건 부르는 쪽)
3. 사람이 바뀌어도 **"captain-0" 이름과 방패는 이어진다** (StatefulSet, 고정 이름 + 파드별 PVC)
4. 국장은 **모든 멤버에게 한 명씩** 연락해야 하니 직통 연락처 목록 (모니터링 수집)

---

## 자세히 — 실제 이름으로 다시 보기

![DNS 결과로 보는 차이](/assets/img/posts/devops-basics/32-dns-results.svg){: w="1000" h="440" }
_같은 질문에 대답이 다르다_

### ① 일반 Service와 Headless의 차이

**한 줄:** 차이는 **가상 IP가 있느냐**이고, 거기서 **누가 파드를 고르느냐**가 갈린다.

| | 일반 Service | Headless Service |
|---|---|---|
| 장면 | 출동 번호 | 직통 연락처 목록 |
| 설정 | `clusterIP`가 자동으로 붙는다 | `clusterIP: None` |
| DNS 결과 | ClusterIP 하나 | 파드 IP 목록 |
| 파드를 고르는 것 | 노드의 kube-proxy 규칙 | **클라이언트** |
| kube-proxy 규칙 | 만든다 | 만들지 않는다 |
| 쓰는 곳 | 상태 없는 웹·API | DB 복제 구성, 서로를 찾아야 하는 클러스터형 시스템, 모니터링 수집, 클라이언트가 직접 분산하는 gRPC |

```yaml
apiVersion: v1
kind: Service
metadata:
  name: archive
  namespace: app
spec:
  clusterIP: None           # 이 한 줄이 Headless를 만든다
  selector:
    app: archive
  ports:
    - port: 5432
```

### ② StatefulSet이 주는 세 가지

**한 줄:** StatefulSet은 **이름, 저장소, 순서**를 파드마다 고정해 준다.

| 고정되는 것 | 내용 | 왜 필요한가 |
|---|---|---|
| **이름** | `archive-0`, `archive-1`… 다시 떠도 같은 이름 | "원본은 0번"처럼 역할을 이름으로 정할 수 있다 |
| **저장소** | 파드마다 자기 PVC(`volumeClaimTemplates`). 파드가 다시 떠도 같은 PVC | 데이터가 파드를 따라간다 |
| **순서** | 0번부터 차례로 띄우고, 거꾸로 내린다 | 원본이 먼저 떠야 사본이 붙을 수 있다 |
| **DNS 이름** (Headless와 함께) | `archive-0.archive.app.svc.cluster.local` | IP가 바뀌어도 이름으로 그 파드를 찾는다 |

| | Deployment | StatefulSet |
|---|---|---|
| 파드 이름 | 무작위 접미사 (`api-7c9f-x2k`) | 순서 번호 (`archive-0`) |
| 저장소 | 보통 공유하거나 없다 | 파드마다 자기 것 |
| 뜨는 순서 | 한꺼번에 | 하나씩 차례로 |
| 어울리는 것 | 상태 없는 앱 | DB, 메시지 큐, 클러스터형 시스템 |

> **헷갈리기 쉬운 것:** Headless Service가 **로드밸런싱을 안 하는** 게 아니다. **쿠버네티스가 대신 해 주지 않을 뿐**이다. DNS가 IP 목록을 주면 클라이언트(또는 그 라이브러리)가 고른다. 그리고 Headless라고 꼭 StatefulSet과 써야 하는 것도 아니다. 모니터링 수집처럼 "목록이 필요할 뿐"인 경우에도 쓴다.
{: .prompt-warning }

```bash
kubectl get svc -A | grep None                       # 클러스터의 Headless Service 찾기
kubectl get statefulset -n app
kubectl get pvc -n app                               # data-archive-0, data-archive-1 처럼 파드마다 하나
kubectl run -it --rm dns --image=busybox -- nslookup archive-0.archive.app.svc.cluster.local
```

---

> **겪은 일**
>
> - **지금 회사 — 이미 쓰고 있었다.** Headless를 정리하면서 운영 클러스터에서 `kubectl get svc -A | grep None`을 쳐 봤다. 내가 Helm으로 운영하는 GitLab에 **Gitaly, PostgreSQL, Redis** 세 개가 Headless로 떠 있었다. Gitaly는 Git 저장소를 디스크에 들고 있고, PostgreSQL과 Redis는 파드마다 고정 이름이 필요하다. 모두 **스톤 담당**처럼 "그 멤버"에게 가야 하는 구성요소였다. 이름을 몰랐을 뿐, 매일 운영하던 것이었다.
> - **지금 회사 — 모니터링 수집용 Headless.** 같은 명령에서 `kube-system`의 kubelet, CoreDNS, 스케줄러 같은 컴포넌트용 Headless Service들도 보였다. kube-prometheus-stack이 만든 **국장의 점검용 직통 연락처 목록**이다. 다만 Service가 남아 있다고 그 모니터링이 지금 돌고 있다는 뜻은 아니다. 실제로 도는지는 파드를 따로 봐야 한다.
{: .prompt-info }

---

## 3-2편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| Headless Service란 | 출동 번호 없이 직통 연락처 목록 | `clusterIP: None`. DNS가 파드 IP 목록을 준다 |
| 누가 파드를 고르나 | 요청자가 직접 | 일반 Service는 kube-proxy, Headless는 클라이언트 |
| 언제 쓰나 ① | 진짜 스톤을 가진 멤버를 골라야 할 때 | 상태 있는 시스템. StatefulSet과 함께 파드별 고정 이름 |
| 언제 쓰나 ② | 국장의 전원 점검 | 모든 대상을 하나씩 수집해야 할 때 |
| StatefulSet | 이름과 방패는 이어진다 | 고정 이름(-0, -1), 파드별 PVC, 순서 있는 기동 |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 네 줄을 말해 보라</summary>

평소 출동은 아무나 와도 되니 출동 번호(일반 Service) → 스톤 담당은 진짜를 가진 멤버를 골라야 하니 직통 연락처 목록(Headless) → 사람이 바뀌어도 이름과 방패는 이어진다(StatefulSet) → 국장은 모두에게 한 명씩 연락해야 하니 직통 연락처 목록(모니터링).

</details>

<details markdown="1">
<summary>2. Headless Service를 한 문장으로</summary>

ClusterIP가 None인 Service. 가상 IP 없이 DNS가 파드 IP 목록을 그대로 주고, 파드를 고르는 건 클라이언트다.

</details>

<details markdown="1">
<summary>3. Headless Service를 써 본 적 있나요? (30초)</summary>

Helm으로 운영하는 GitLab에 Gitaly, PostgreSQL, Redis가 Headless로 떠 있다. 상태를 가진 구성요소라 아무 파드가 아니라 정해진 파드에 붙어야 하기 때문이다. 또 모니터링 쪽에서 kubelet이나 CoreDNS 같은 수집 대상을 Headless로 둔다. 하나씩 빠짐없이 수집해야 해서 가상 IP로 묶으면 안 되기 때문이다.

</details>

<details markdown="1">
<summary>4. StatefulSet 파드가 재시작해 IP가 바뀌면 클라이언트는 어떻게 찾나?</summary>

IP는 바뀌어도 `이름-0.서비스이름` 같은 DNS 이름은 그대로라, 이름으로 계속 찾는다. 저장소(PVC)도 같은 것을 다시 붙인다.

</details>

<details markdown="1">
<summary>5. StatefulSet과 Deployment의 차이 세 가지는?</summary>

파드 이름(순서 번호 vs 무작위), 저장소(파드마다 자기 PVC vs 없거나 공유), 기동 순서(차례대로 vs 한꺼번에).

</details>

**다음 편:** (3-3) 메시 — 본부는 작전 지도만 나눠 주고, 무전은 통신기끼리 한다
