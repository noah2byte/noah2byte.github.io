---
title: "DevOps 기본기 다시 쓰기 (5-2) Helm — release 기록은 클러스터 안에 남는다"
date: 2026-12-08 09:10:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

Helm이 **무엇을 하고, 무엇을 하지 않는지** 장면 하나로 떠올릴 수 있게 된다. 핵심은 둘이다.

- **Helm은 조립과 기록을 한다.** 차트(설계도)에 values(사양)를 넣어 평범한 YAML을 조립하고, 설치할 때마다 기록을 남긴다. 클러스터에 넣는 건 4편까지 본 그대로다.
- **그 기록(release, revision)은 내 노트북이 아니라 클러스터 안에 Secret으로 남는다.** 그래서 누가 어디서 `helm history`를 쳐도 같은 기록이 보인다.

이걸 알면 "values를 여러 개 넣으면 누가 이기나요", "rollback 했더니 왜 revision이 늘었나요", "helm은 성공인데 왜 파드가 죽어 있나요", "다른 release 이름으로 설치하니 왜 소유권 에러가 나나요"에 답할 수 있다.

장면은 **아이언맨 수트 공장**이다. 수트는 같은 설계도로 여러 벌을 만들 수 있고, 만들 때마다 마크 번호가 붙는다. Helm이 딱 그렇다.

**앞 편 복습 한 줄:** 선언형은 원하는 상태를 파일로 적고, 도구가 차이만 메운다. 그래서 멱등하고, 원하는 상태가 기록으로 남는다(5-1).

---

## 먼저 알아 둘 것

### 왜 Helm이 필요한가

서비스 하나를 쿠버네티스에 올리려면 Deployment, Service, ConfigMap, HPA, Ingress… YAML 파일이 여러 개 필요하다. 그런데 같은 서비스를 스테이징과 운영에, 수학과 영어 네임스페이스에 올리려면, **거의 같은 YAML을 조금씩 바꿔 여러 벌** 만들어야 한다. 복사해 두면 하나 고칠 때 전부 찾아 고쳐야 한다.

그래서 **YAML을 빈칸이 있는 설계도로 만들고, 빈칸에 넣을 값만 따로 관리**하자는 게 Helm이다. 덤으로 "언제 무엇을 설치했나"를 기록하고, 이전 상태로 되돌리는 기능도 준다.

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **chart** | 빈칸(`{{ }}`)이 뚫린 YAML 묶음. **설계도** |
| **values** | 그 빈칸에 넣을 값. **사양서** |
| **release** | 차트를 클러스터에 설치한 **한 벌**에 붙인 이름. 같은 차트로 이름만 바꿔 여러 벌 설치할 수 있다 |
| **revision** | 한 release가 설치·업그레이드·롤백될 때마다 붙는 **일련번호**. 1, 2, 3… |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **렌더링** | 차트의 빈칸에 values를 채워 평범한 YAML로 만드는 일. `helm template`이 이것만 한다 |
| **템플릿 문법** | Go 템플릿. `{{ .Values.image.tag }}`, `{{ if }}`, `{{ include }}` 등 |
| **_helpers.tpl** | 여러 템플릿이 같이 쓰는 조각(이름, 라벨 등)을 모아 둔 파일 |
| **release Secret** | revision 하나의 기록. 이름은 `sh.helm.release.v1.<release>.v<번호>`, release의 네임스페이스에 생긴다 |
| **superseded / deployed / failed** | revision 상태. 새 것이 뜨면 이전 deployed는 superseded가 된다 |
| **소유 꼬리표** | Helm이 만든 리소스에 붙는 `meta.helm.sh/release-name`과 `release-namespace` 주석, `app.kubernetes.io/managed-by: Helm` 라벨 |

---

## 한 줄

> **Helm은 chart(빈칸 있는 설계도)에 values(사양)를 넣어 평범한 YAML로 렌더링하고, 그걸 클러스터에 적용한 뒤 그 회차를 revision으로 기록한다. 기록은 release의 네임스페이스에 Secret으로 남는다. rollback은 과거 revision의 내용을 새 revision으로 다시 적용하는 것이다. Helm의 "deployed"는 API 서버가 받아 줬다는 뜻이지, 파드가 잘 떴다는 뜻이 아니다.**
{: .prompt-tip }

---

## 장면 — 수트 공장

![수트 공장](/assets/img/posts/devops-basics/52-avengers-suits.svg){: w="1000" h="640" }
_위는 조립(렌더링), 가운데는 같은 설계도의 두 벌(release), 아래는 출고 기록부(revision)다. 보라색 글씨가 실제 이름이다_

### ① 설계도에 사양을 넣어 조립한다 — chart, values, 렌더링

수트 공장에는 **설계도**가 있다. 설계도에는 빈칸이 뚫려 있다.

> 설계도: "팔 개수: {{ 사양.팔 }}, 색: {{ 사양.색 }}"
>
> 이번 사양서: "팔: 2, 색: 은색"
>
> 조립 라인: "빈칸을 채웠습니다. 팔 개수: 2, 색: 은색."

조립이 끝난 수트에는 빈칸이 하나도 없다. 그냥 **평범한 수트**다.

**실제로는:** 설계도가 **chart**의 `templates/`, 사양서가 **values**, 조립이 **렌더링**이다. 렌더링 결과는 **평범한 YAML 매니페스트**다. 클러스터는 Helm을 모른다. 받은 YAML을 4편까지 본 그대로 처리할 뿐이다.

### ② 같은 설계도로 두 벌 — release

같은 설계도로 수트를 두 벌 만들었다. 하나는 빨강·금색 사양으로 **"아이언맨"**, 하나는 회색에 어깨 포를 단 사양으로 **"워머신"**. 설계 계열은 같지만 **이름이 다르니 다른 수트**다. 따로 고치고, 따로 기록한다.

**실제로는:** 이름 붙은 한 벌이 **release**다. `helm install iron-man ./suit-chart`와 `helm install war-machine ./suit-chart -f war-machine.yaml`은 같은 차트로 만든 서로 다른 release다. 같은 네임스페이스에서 release 이름은 겹칠 수 없다.

### ③ 출고할 때마다 마크 번호가 붙는다 — revision

아이언맨 수트는 처음 출고된 뒤 사양이 바뀔 때마다 다시 출고된다. 출고할 때마다 **마크 번호**가 하나씩 올라가고, **출고 기록부**에 한 줄씩 쌓인다.

> 기록부: 마크 1 처음 출고 → 마크 2 사양 변경 → 마크 3 사양 변경(고장)

그리고 이 기록부는 **공장 사무실이 아니라 수트 보관함 안**에 있다. 그래서 어느 엔지니어가 어느 컴퓨터에서 기록부를 펼쳐도 같은 내용이 보인다.

**실제로는:** 마크 번호가 **revision**이다. `helm install`이 1번, `helm upgrade`마다 하나씩 올라간다. 기록은 **release의 네임스페이스에 Secret으로** 저장된다. 그 안에 그 회차의 렌더링 결과(매니페스트)와 values가 들어 있다. 기본으로 최근 10개만 남긴다.

### ④ 되돌리기도 새 번호로 남는다 — rollback

마크 3이 고장 났다. 마크 2로 돌아가고 싶다.

> 공장장: "마크 2 사양으로 **다시 출고해.** 기록부에는 **마크 4**로 적고."

마크 3을 지우고 마크 2로 "돌아가는" 게 아니다. **마크 2의 사양을 꺼내 새로 출고**하고, 새 번호를 붙인다. 그래서 "언제 고장 났고, 언제 무엇으로 되돌렸는지"가 기록에 다 남는다.

**실제로는:** `helm rollback iron-man 2`는 revision 2에 저장된 매니페스트를 다시 적용하고, 그 결과를 **revision 4**로 기록한다. 기록이 클러스터 안에 있으니, 롤백하려고 옛 values 파일을 찾을 필요가 없다.

### ⑤ 부품마다 소유 도장이 찍혀 있다 — 소유 꼬리표

수트의 부품 하나하나에는 **"이 부품은 iron-man 것"** 도장이 찍혀 있다.

> 공장: "워머신 조립하다 보니 같은 이름의 부품이 이미 있네. 그런데 도장이 **iron-man**이야. 남의 부품은 못 가져간다. **조립 거부.**"

이 도장 덕분에 다른 수트의 부품을 실수로 덮어쓰지 않는다.

**실제로는:** Helm은 만든 리소스에 `meta.helm.sh/release-name` 주석을 단다. 다른 release가 같은 이름의 리소스를 만들려 하면 `invalid ownership metadata` 같은 에러로 멈춘다. 그래서 **이미 떠 있는 리소스를 이어받을 때는 release 이름을 정확히 맞춰야 한다.**

---

## 눈 감고 떠올리기

1. 설계도의 빈칸에 사양을 채워 **평범한 수트**로 조립한다 (chart + values → 렌더링 → 평범한 YAML)
2. 같은 설계도라도 **이름이 다르면 다른 수트**다 (release)
3. 출고마다 **마크 번호**가 붙고, 기록부는 **수트 보관함 안**에 있다 (revision, 네임스페이스의 Secret)
4. 되돌리기도 **과거 사양으로 새로 출고**해서 새 번호로 남는다 (rollback → 새 revision)
5. 부품마다 **소유 도장**이 있어 남의 부품은 못 가져간다 (meta.helm.sh/release-name)

---

## 자세히 — 실제 이름으로 다시 보기

![values 우선순위와 upgrade의 안쪽](/assets/img/posts/devops-basics/52-helm-upgrade.svg){: w="1000" h="520" }
_values는 아래에서 위로 덮이고, upgrade는 렌더링 → 기록 읽기 → 적용 → 기록 쓰기 순서로 일어난다_

### ① 차트의 생김새

**한 줄:** `Chart.yaml`(이름표), `values.yaml`(기본 사양), `templates/`(설계도)가 전부다.

```
suit-chart/
├── Chart.yaml          # 차트 이름, 버전(version), 앱 버전(appVersion)
├── values.yaml         # 기본값
├── templates/
│   ├── _helpers.tpl    # 공통 조각 (이름, 라벨)
│   ├── deployment.yaml
│   ├── service.yaml
│   └── hpa.yaml
└── charts/             # 의존 차트 (subchart)
```

```yaml
# templates/deployment.yaml 일부
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  template:
    spec:
      containers:
        - name: {{ .Chart.Name }}
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

- `{{- }}`의 `-`는 앞뒤 공백·줄바꿈을 지운다. YAML 들여쓰기가 깨지는 흔한 원인이다
- `.Values`(values), `.Release.Name`(release 이름), `.Chart`(Chart.yaml) 세 가지를 가장 많이 쓴다
- **values.yaml에 적었다고 쓰이는 게 아니다.** 템플릿이 그 경로를 실제로 읽어야 쓰인다. 오타가 나면 조용히 무시된다

### ② values는 누가 이기나

**한 줄:** 차트 기본값 < 앞의 `-f` < 뒤의 `-f` < `--set`. 뒤에 올수록 이긴다.

```bash
helm upgrade --install aidt-lm-service ./chart \
  -f values-stg-common.yaml \     # 환경 공통
  -f values-math.yaml \           # 도메인별
  -f values-image.yaml \          # 이미지 태그 (CI가 바꾸는 유일한 파일)
  --set deploy.replicas=2         # 가장 세다. 하지만 기록이 Git에 안 남는다
```

- 맵(map)은 **키 단위로 섞인다.** 리스트(list)는 **통째로 바뀐다.** 기본값의 env 리스트에 하나만 추가하려고 `-f`에 리스트를 적으면, 기본 리스트가 통째로 사라진다
- `--set`은 편하지만 5-1에서 본 "원하는 상태가 파일로 남지 않는" 문제가 생긴다. 가능하면 파일로 넘긴다
- `helm upgrade`는 기본으로 **이번에 준 values만** 쓴다. 지난번 `--set`은 따라오지 않는다. 이전 값을 이어 쓰는 `--reuse-values`는 편하지만, 차트 기본값이 바뀐 걸 놓치기 쉬워 조심해서 쓴다

### ③ 렌더링 결과를 먼저 본다

**한 줄:** 클러스터에 넣기 전에 "무엇이 조립되는지"를 눈으로 확인한다.

```bash
helm template aidt-lm-service ./chart -f values-stg-common.yaml -f values-math.yaml > out.yaml
helm upgrade --install ... --dry-run          # 클러스터와 대조까지 하되 적용은 안 한다
helm get values aidt-lm-service -n math       # 지금 release에 들어간 values
helm get manifest aidt-lm-service -n math     # 지금 release가 적용한 매니페스트
helm diff upgrade ...                         # (helm-diff 플러그인) 바뀔 부분만
```

### ④ release와 revision 다루기

**한 줄:** 기록은 Secret에 있고, rollback은 새 revision이다.

```bash
helm list -n math                             # release 목록과 상태
helm history aidt-lm-service -n math          # revision 목록
# REVISION  STATUS      DESCRIPTION
# 1         superseded  Install complete
# 2         superseded  Upgrade complete
# 3         failed      Upgrade "aidt-lm-service" failed: ...
# 4         deployed    Rollback to 2

kubectl get secret -n math -l owner=helm      # 기록의 실체
helm rollback aidt-lm-service 2 -n math       # revision 2의 내용으로 revision 5를 만든다
```

| 상태 | 뜻 | 할 일 |
|---|---|---|
| `deployed` | 지금 적용된 revision | 정상 |
| `superseded` | 새 revision에 밀려난 과거 | 롤백 대상으로 쓸 수 있다 |
| `failed` | 적용 중 실패 | 원인을 고쳐 다시 upgrade, 또는 rollback |
| `pending-install` / `pending-upgrade` | 작업 중에 끊겼다 | 다음 upgrade가 "다른 작업 진행 중"으로 막힌다. rollback으로 정리한다 |

### ⑤ helm upgrade의 안쪽과 "deployed"의 뜻

**한 줄:** 렌더링 → 지난 기록 읽기 → 클러스터에 반영 → 새 기록 쓰기. 옵션 없이는 파드가 뜨는 걸 기다리지 않는다.

- 반영 방식은 Helm 3이 **3-way merge**(지난 매니페스트·지금 클러스터·새 매니페스트, 5-1의 apply와 같은 생각), Helm 4는 기본으로 **server-side apply**를 쓴다
- **옵션 없이** `helm upgrade`를 하면 API 서버가 리소스를 받아 주는 순간 성공(`deployed`)이다. 새 파드가 CrashLoopBackOff여도 Helm은 성공이라고 기록한다
- `--wait`를 붙이면 리소스가 준비될 때까지 기다린다. `--atomic`(Helm 4에서는 `--rollback-on-failure`로 이름이 바뀌었다)은 실패하면 직전 revision으로 자동 롤백한다
- 그래서 배포 파이프라인은 helm 뒤에 `kubectl rollout status deploy/<이름>`으로 한 번 더 확인하기도 한다

> **헷갈리기 쉬운 것:** **ArgoCD는 Helm 차트를 써도 `helm install`을 하지 않는다.** 차트를 렌더링만 하고(`helm template`과 같다) 그 결과를 직접 적용한다. 그래서 ArgoCD로 배포한 서비스는 `helm list`에 안 나오고, release Secret도, revision 기록도, `helm rollback`도 없다. 기록과 되돌리기는 ArgoCD가 Git 커밋 단위로 대신한다(5-3).
{: .prompt-warning }

### ⑥ Helm도 멱등한가

**한 줄:** 클러스터 상태로는 멱등하고, 기록으로는 아니다.

- `helm upgrade --install`은 release가 없으면 설치, 있으면 업그레이드한다. 같은 값으로 몇 번 해도 클러스터 결과는 같다. 그래서 배포 파이프라인이 이 명령을 즐겨 쓴다
- 다만 실행할 때마다 **revision은 하나씩 늘어난다**(5-1 ⑤의 "부수 기록")
- 그리고 Helm은 **배포하는 순간에만** 맞춘다. 배포 뒤에 누가 손으로 바꾼 것(drift)은 다음 upgrade 때까지 모른다. 계속 감시하며 맞추는 건 ArgoCD의 몫이다(5-3)

---

> **겪은 일**
>
> - **지금 회사 — 사양서가 젠킨스 안에 있었다.** ArgoCD로 옮기기 전 백엔드 배포는 젠킨스가 `helm upgrade --install`을 직접 실행했다. 문제는 Vault 사용 여부, 메시 설정, replica 수, 리소스 같은 값 대부분이 차트의 values 파일이 아니라 **젠킨스 groovy 스크립트의 조건 분기로 조립**되고 있었다는 것이다. 세어 보니 30개 가까이 됐다. 이 값들은 배포 순간에만 임시 파일로 만들어졌다가 사라졌다. 그래서 값을 **환경 공통 / 도메인별 / 이미지 태그** 파일로 나눠 Git에 두었다. 공통값을 도메인마다 반복하지 않기 위해서, 그리고 CI가 배포마다 손대는 파일을 이미지 태그 파일 하나로 좁히기 위해서다. 장면으로 치면 **사양서를 조립 라인 작업자의 머릿속에서 꺼내 서류함에 넣은 것**이다.
> - **지금 회사 — 아무도 읽지 않는 사양.** 값을 옮기며 하나씩 추적해 보니 죽은 값이 여럿 나왔다. 차트의 `values.yaml`에는 `deploy.image.tag`가 정의돼 있었지만, 템플릿은 `.Values.deploy.tag`를 읽고 있었다. 기본값 파일의 그 필드는 **설계도의 어느 빈칸에도 들어가지 않는 사양**이었다. 젠킨스가 매번 계산해 넘기던 LimitRange 값 10개는 그 리소스를 만드는 템플릿 자체가 없었다. 프록시 이미지 값도 템플릿이 다른 경로를 읽고 있었다. values에 적었다고 쓰이는 게 아니라는 것, 그래서 렌더링 결과로 확인해야 한다는 것을 이때 배웠다.
> - **지금 회사 — 소유 도장의 이름을 맞췄다.** 기존 리소스에는 `meta.helm.sh/release-name: aidt-lm-service`가 붙어 있었다. 옛 젠킨스가 도메인과 상관없이 release 이름을 고정값으로 썼기 때문이다. 그런데 ArgoCD Application 이름은 도메인별로 다르게 지었고, release 이름을 따로 안 적으면 ArgoCD는 Application 이름을 release 이름으로 쓴다. 그대로 두면 전환 과도기에 옛 젠킨스 잡이 한 번만 돌아도 **"이 부품은 다른 release 것"이라는 소유권 충돌**이 날 수 있었다. 그래서 Application에 `helm.releaseName: aidt-lm-service`를 명시해 기존 이름을 그대로 이어받게 했다. 장면으로 치면 **새 공장장이 와도 수트 이름을 "아이언맨"으로 그대로 불러서, 부품 도장과 어긋나지 않게 한 것**이다.
{: .prompt-info }

---

## 5-2편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| Helm이 하는 일 | 설계도에 사양을 넣어 조립하고 기록한다 | chart + values → 렌더링 → 평범한 YAML 적용 → revision 기록 |
| release란 | 같은 설계도로 만든 이름 붙은 한 벌 | 설치 단위의 이름. 같은 차트로 여러 release 가능 |
| revision과 기록 위치 | 마크 번호, 기록부는 수트 보관함 안 | 업그레이드마다 +1. 네임스페이스의 Secret `sh.helm.release.v1.<이름>.v<N>` |
| rollback | 과거 사양으로 새로 출고 | 과거 revision 내용을 다시 적용하고 새 revision으로 기록 |
| values 우선순위 | 뒤에 온 사양서가 이긴다 | 기본 < 앞 -f < 뒤 -f < --set. 맵은 섞이고 리스트는 통째로 |
| "deployed"의 뜻 | 출고 서류가 통과됐다 | API 서버가 받았다는 뜻. 파드 상태는 --wait나 rollout status로 |
| 소유 꼬리표 | 부품마다 소유 도장 | meta.helm.sh/release-name. 다른 release면 충돌. 이어받을 땐 이름을 맞춘다 |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 다섯 줄을 말해 보라</summary>

설계도의 빈칸에 사양을 채워 평범한 수트로 조립한다(chart + values → 렌더링) → 같은 설계도라도 이름이 다르면 다른 수트다(release) → 출고마다 마크 번호, 기록부는 보관함 안(revision, 네임스페이스의 Secret) → 되돌리기도 과거 사양으로 새로 출고(rollback → 새 revision) → 부품마다 소유 도장(meta.helm.sh/release-name).

</details>

<details markdown="1">
<summary>2. revision 3이 실패해서 `helm rollback myapp 2`를 했다. `helm history`에는 무엇이 생기나?</summary>

revision 4가 새로 생기고, 내용은 revision 2와 같으며 설명은 "Rollback to 2", 상태는 deployed다. revision 3은 지워지지 않고 failed로 남는다. rollback은 과거로 돌아가는 게 아니라 과거 내용으로 새 회차를 만드는 것이다.

</details>

<details markdown="1">
<summary>3. `-f a.yaml -f b.yaml --set x=3`에서 a, b, --set에 모두 x가 있다. x는?</summary>

3. --set이 가장 세다. --set이 없으면 뒤에 온 b.yaml의 값이 이긴다. 단 x가 리스트라면 섞이지 않고 통째로 바뀐다.

</details>

<details markdown="1">
<summary>4. `helm upgrade`는 성공(deployed)인데 새 파드가 CrashLoopBackOff다. 왜 가능한가?</summary>

옵션 없는 helm upgrade는 API 서버가 리소스를 받아 주면 성공으로 기록한다. 파드가 Ready가 되는지는 기다리지 않는다. `--wait`(필요하면 `--atomic`/`--rollback-on-failure`)를 쓰거나, 배포 뒤에 `kubectl rollout status`로 확인해야 한다.

</details>

<details markdown="1">
<summary>5. ArgoCD로 배포한 Helm 차트 서비스에서 `helm list`가 비어 있다. 고장인가?</summary>

아니다. ArgoCD는 차트를 렌더링만 하고 결과를 직접 적용한다. helm install을 하지 않으니 release Secret과 revision 기록이 없다. 기록과 되돌리기는 ArgoCD가 Git 커밋과 자기 히스토리로 맡는다.

</details>

**다음 편:** (5-3) ArgoCD — Git이 원하는 상태, 클러스터가 실제 상태다
