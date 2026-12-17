---
title: "DevOps 기본기 다시 쓰기 (5-3) ArgoCD — Git이 원하는 상태, 클러스터가 실제 상태다"
date: 2026-12-16 09:00:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

ArgoCD가 **무엇을 비교하고, 무엇을 맞추고, 무엇을 맞추지 않는지** 장면 하나로 떠올릴 수 있게 된다. 핵심은 하나다. **Git에 적힌 것이 원하는 상태, 클러스터에 떠 있는 것이 실제 상태다. ArgoCD는 둘을 계속 비교해서, 다르면 실제를 원하는 쪽으로 맞춘다.** 나머지는 전부 이 한 문장에서 나온다.

이걸 알면 "ArgoCD와 젠킨스 배포는 뭐가 다른가요", "Synced인데 왜 Degraded인가요", "kubectl로 고친 게 왜 되돌아가나요", "ArgoCD에서 롤백은 어떻게 하나요", "HPA를 쓰면 왜 계속 OutOfSync가 뜨나요"에 답할 수 있다.

이 편은 ArgoCD를 **처음 배운다는 마음으로** 개념부터 다시 쌓는다. 전환 작업 자체의 기록은 [「배포 자동화 리팩토링, 젠킨스에서 ArgoCD로」](/posts/argocd-migration-1/) 시리즈에 따로 있다. 여기서는 그때 손으로 겪은 것을 개념의 자리에 다시 놓는다.

장면은 5편의 **어벤져스**를 이어 간다. 이번 무대는 기지의 **작전실**이다.

**앞 편 복습 한 줄:** Helm은 차트에 values를 넣어 YAML을 조립하고, 설치한 회차를 클러스터 안에 기록한다. 하지만 **배포하는 순간에만** 맞추고, 그 뒤에 바뀐 것은 모른다(5-2).

---

## 먼저 알아 둘 것

### 왜 ArgoCD가 필요한가

5-1에서 선언형은 "원하는 상태를 파일로 적고, 도구가 차이만 메운다"고 했다. 5-2의 Helm도 선언형이다. 그런데 두 가지가 비어 있다.

1. **누가, 언제 맞추나.** `kubectl apply`도 `helm upgrade`도 **사람이나 CI가 실행하는 순간에만** 맞춘다. 배포 뒤에 누가 `kubectl edit`로 레플리카를 바꾸면, 다음 배포 전까지 아무도 모른다.
2. **원하는 상태가 어디에 있나.** 젠킨스가 `--set`이나 스크립트로 값을 조립하면, 원하는 상태는 **실행 순간 젠킨스 메모리 안에만** 있다가 사라진다(5-2 「겪은 일」).

ArgoCD는 이 둘을 채운다. 원하는 상태를 **Git에만** 두게 하고, 클러스터 안에서 **계속** 비교해 맞춘다. 이 방식을 **GitOps**라고 부른다.

### GitOps의 네 가지 원칙

OpenGitOps가 정리한 원칙이다. 외울 필요는 없지만, ArgoCD의 기능이 왜 그렇게 생겼는지가 여기서 나온다.

| 원칙 | 뜻 | ArgoCD에서는 |
|---|---|---|
| **선언형** | 원하는 상태를 "어떻게"가 아니라 "무엇"으로 적는다 | YAML, Helm 차트, Kustomize |
| **버전이 남고 바꿀 수 없다** | 원하는 상태가 이력과 함께 저장되고, 지난 판은 고쳐 쓰지 않는다 | Git 커밋 |
| **자동으로 당겨 간다** | 에이전트가 저장소에서 원하는 상태를 스스로 가져간다 | ArgoCD가 Git을 읽는다 (pull) |
| **계속 맞춘다** | 실제 상태를 계속 관찰하고, 원하는 상태로 되돌린다 | 비교 주기마다 diff, sync, selfHeal |

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **원하는 상태 (desired state)** | Git에 적힌 것. ArgoCD가 Git을 가져와 **렌더링한 결과**다 |
| **실제 상태 (live state)** | 지금 클러스터에 떠 있는 것. API 서버가 돌려주는 그대로다 |
| **sync** | 실제 상태를 원하는 상태에 맞추는 일. 결국 하는 일은 `kubectl apply`와 같다 |
| **drift** | 원하는 상태와 실제 상태가 **어긋난 것**. 누가 손으로 고쳤거나, 무언가가 지워졌거나, 다른 컨트롤러가 바꿨다 |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **Application** | "이 Git 경로의 내용을, 이 클러스터의 이 네임스페이스에 둔다"는 약속 하나. ArgoCD가 관리하는 단위 |
| **AppProject** | Application 여러 개를 묶어 **어디서 가져와 어디에 둘 수 있는지** 제한하는 울타리 |
| **Sync 상태** | Git과 클러스터가 같은가. `Synced` / `OutOfSync` |
| **Health 상태** | 그 리소스가 일을 할 수 있는가. `Healthy` / `Progressing` / `Degraded` / `Missing` / `Suspended` / `Unknown` |
| **syncPolicy** | sync를 사람이 누를지, 자동으로 할지, 지우기(prune)와 되돌리기(selfHeal)를 할지 정하는 설정 |
| **refresh** | Git과 클러스터를 다시 읽어 비교만 하는 것. 적용은 하지 않는다 |
| **ApplicationSet** | Application을 틀 하나로 여러 개 찍어 내는 생성기 |

---

## 한 줄

> **ArgoCD는 Git에 적힌 원하는 상태를 가져와 렌더링하고, 클러스터의 실제 상태와 계속 비교한다. 다르면 OutOfSync이고, sync로 실제를 Git에 맞춘다. 자동 sync, 지우기(prune), 되돌리기(selfHeal)는 각각 켜야 동작한다. Sync 상태(같은가)와 Health 상태(일할 수 있는가)는 따로다. 되돌릴 때는 클러스터가 아니라 Git을 되돌린다. CI는 Git까지만 쓰고, 클러스터에는 ArgoCD가 손을 댄다.**
{: .prompt-tip }

---

## 장면 — 작전실의 배치표

![작전실의 배치표](/assets/img/posts/devops-basics/53-avengers-board.svg){: w="1000" h="660" }
_왼쪽이 원하는 상태(Git), 오른쪽이 실제 상태(클러스터), 가운데가 둘을 계속 비교하는 관제 요원(ArgoCD)이다. 보라색 글씨가 실제 이름이다_

어벤져스 기지 작전실에는 **공식 배치표**가 금고에 보관돼 있다. 누가 어느 도시에 가 있어야 하는지가 적혀 있다. 그리고 관제 요원 한 명이 현장 CCTV를 보며 배치표와 계속 대조한다.

### ① 배치표가 기준이다 — 원하는 상태는 Git에 있다

> 배치표: "뉴욕 — 아이언맨, 캡틴. 와칸다 — 블랙팬서. 런던 — 없음."
>
> 캡틴: "런던에 한 명 보내야겠어."
>
> 관제 요원: "그럼 **배치표를 고쳐서** 금고에 넣어 주세요. 배치표에 없는 배치는 인정하지 않습니다."

배치를 바꾸고 싶으면 사람을 직접 옮기는 게 아니라 **배치표를 고친다.** 배치표에는 "언제, 누가, 왜 고쳤는지"가 개정 이력으로 남는다.

**실제로는:** 배치표가 **Git 저장소**이고, 거기 적힌 YAML·차트·values를 렌더링한 결과가 **원하는 상태**다. 개정 이력이 **커밋**이다. 배포를 바꾸고 싶으면 클러스터가 아니라 Git에 커밋한다. 그래서 "지금 무엇이 떠 있어야 하나"는 언제나 Git을 보면 알 수 있다.

### ② 관제 요원이 계속 비교한다 — Synced와 OutOfSync

> 관제 요원(3분마다 CCTV를 확인하며): "뉴욕 맞음, 와칸다 맞음. 그런데 **런던에 헐크가 있네요.** 배치표에는 없는데요."
>
> 국장: "누가 보냈지?"
>
> 관제 요원: "모르겠습니다. 어쨌든 **배치표와 현장이 다릅니다.**"

관제 요원은 누가 바꿨는지를 따지지 않는다. **배치표와 현장이 같은지**만 본다. 같으면 "이상 없음", 다르면 "어긋남"이다.

**실제로는:** 관제 요원이 **ArgoCD**다. 기본으로 **3분마다**(그리고 Git 웹훅을 받으면 바로) Git을 다시 읽어 렌더링하고, 클러스터의 실제 상태와 비교한다. 같으면 **Synced**, 다르면 **OutOfSync**다. 누가 `kubectl edit`로 바꿨든, 무언가가 지웠든, Git에 새 커밋이 올라왔든, 결과는 똑같이 "다르다"다. 이렇게 어긋난 것을 **drift**라고 부른다.

중요한 점이 하나 있다. 관제 요원은 **스스로 와서** 본다. 누가 배치표를 들고 현장에 밀어 넣는 게 아니다. 이게 뒤에서 볼 **pull 방식**이다.

### ③ 현장을 배치표에 맞춘다 — sync, automated, prune, selfHeal

> 국장: "어긋났으면 맞춰."
>
> 관제 요원: "몇 가지를 정해 주셔야 합니다. ① 제가 맞출까요, 국장님이 버튼을 누르실 때만 맞출까요? ② 배치표에 **없는** 헐크는 철수시킬까요? ③ 배치표는 그대로인데 누가 현장에서 몰래 바꾸면, 그때도 되돌릴까요?"

현장을 배치표에 맞추는 일이 **sync**다. 그런데 "얼마나 적극적으로 맞출지"는 따로 정해야 한다.

**실제로는:** `syncPolicy`가 이 세 질문의 답이다.

| 질문 | 옵션 | 켜지 않으면 |
|---|---|---|
| ① 누가 맞추나 | `automated` | 사람이 UI나 CLI에서 Sync를 눌러야 맞춘다 |
| ② 배치표에 없는 것은 | `automated.prune: true` | Git에서 지운 리소스가 클러스터에 **그대로 남는다** (OutOfSync로 표시만) |
| ③ 몰래 바꾼 것은 | `automated.selfHeal: true` | Git이 바뀔 때만 맞춘다. 손으로 바꾼 drift는 **표시만 하고 그대로 둔다** |

prune과 selfHeal은 **기본이 꺼져 있다.** 둘 다 켜면 "Git에 없는 것은 클러스터에 남지 못한다"가 된다. 강력한 만큼, 켜기 전에 "지금 클러스터에 손으로만 만들어 둔 것이 없는가"를 먼저 확인해야 한다.

### ④ 도착했다고 임무가 성공한 건 아니다 — Sync와 Health

> 관제 요원: "와칸다, 배치표대로 블랙팬서 도착. **배치는 맞습니다.**"
>
> 국장: "그래서 임무는?"
>
> 관제 요원: "…블랙팬서가 **부상 중**입니다. 자리는 지키고 있는데 싸울 수는 없습니다."

배치가 맞는지(누가 어디에 있나)와 임무를 수행할 수 있는지(그 사람이 멀쩡한가)는 **다른 질문**이다.

**실제로는:** ArgoCD는 두 상태를 **따로** 보여 준다.

- **Sync 상태:** Git과 클러스터가 같은가. `Synced` / `OutOfSync`
- **Health 상태:** 그 리소스가 일을 할 수 있는가. Deployment라면 원하는 수의 파드가 Ready인가, HPA라면 지표를 읽고 있는가. `Healthy` / `Progressing`(준비 중) / `Degraded`(실패) / `Missing`(없음)

그래서 **Synced인데 Degraded**가 얼마든지 나온다. Git대로 Deployment가 깔렸지만 이미지가 깨져 파드가 CrashLoopBackOff이거나, HPA가 CPU 지표를 못 읽고 있는 경우다. 5-2에서 "Helm의 deployed는 API 서버가 받았다는 뜻일 뿐"이라고 했는데, ArgoCD는 그 뒤를 Health로 따로 본다.

### ⑤ 되돌리기는 배치표를 되돌린다 — rollback은 Git에서

> 캡틴: "어제 배치가 나았어. 현장에서 어제처럼 다시 옮겨."
>
> 관제 요원: "현장에서만 옮기시면, 3분 뒤 제가 **다시 오늘 배치표대로** 돌려놓습니다. 배치표를 어제 판으로 고쳐 주세요."

배치표가 기준이니, 되돌리기도 배치표에서 한다. 어제 판으로 고친 것도 **개정 이력에 새 줄로** 남는다. 5-2의 `helm rollback`이 새 revision을 남기던 것과 같은 생각이다.

**실제로는:** ArgoCD에서 되돌리는 정석은 **`git revert`**(또는 이전 이미지 태그로 커밋)다. 커밋이 올라가면 ArgoCD가 그걸 원하는 상태로 보고 sync한다.

ArgoCD에도 `argocd app rollback`(UI의 History and Rollback)이 있다. 하지만 이건 **자동 sync가 켜진 Application에는 쓸 수 없다.** 켜 둔 채 클러스터만 옛날로 돌리면, 다음 비교에서 Git과 다르니 곧바로 다시 앞으로 맞춰 버리기 때문이다. 그래서 자동 sync를 끄고 쓰는 **급한 불 끄기용**이고, 그 뒤에는 Git도 같은 상태로 맞춰 놓아야 한다.

### ⑥ 누가 어디에 배치될 수 있나 — AppProject

> 신입 요원: "제가 배치표를 하나 새로 만들어서, 우주 정거장에 헐크를 보내려고요."
>
> 관제 요원: "당신 팀 배치표는 **지구 안**, 그리고 **팀 금고에 있는 배치표**만 인정됩니다. 우주는 안 됩니다."

배치표가 아무리 정확해도, 아무 데나 아무나 보낼 수 있으면 위험하다. 그래서 **팀마다 울타리**를 친다.

**실제로는:** 그 울타리가 **AppProject**다. Application은 반드시 하나의 Project에 속하고, Project가 정한다.

- `sourceRepos` — 어느 Git 저장소에서 가져올 수 있나
- `destinations` — 어느 클러스터의 어느 네임스페이스에 둘 수 있나
- `clusterResourceWhitelist` — 네임스페이스 바깥 리소스(Namespace, ClusterRole 등) 중 무엇을 만들 수 있나
- `roles` — 이 Project 안에서 누가(또는 어느 토큰이) sync할 수 있나

---

## 눈 감고 떠올리기

1. 배치를 바꾸려면 **배치표를 고친다** (원하는 상태 = Git, 개정 이력 = 커밋)
2. 관제 요원이 **3분마다** 배치표와 현장을 대조한다. 누가 바꿨는지는 따지지 않는다 (Synced / OutOfSync, drift)
3. 맞추는 일은 sync. **자동으로 할지, 없는 걸 철수시킬지, 몰래 바꾼 걸 되돌릴지**는 따로 정한다 (automated, prune, selfHeal)
4. **도착했다 ≠ 임무 성공** (Sync 상태와 Health 상태는 따로)
5. 되돌리기는 **배치표를 어제 판으로** 고친다 (git revert. rollback 버튼은 자동 sync를 끄고 쓰는 임시 수단)
6. 팀마다 **배치 가능한 곳과 배치표 출처**가 정해져 있다 (AppProject)

---

## 자세히 — 실제 이름으로 다시 보기

### ① Application 하나의 생김새

**한 줄:** "어디서 가져와(source), 어디에 두고(destination), 어떻게 맞출지(syncPolicy)" 세 덩어리다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aidt-lm-service-math-stg
  namespace: argocd                     # Application 자체는 ArgoCD 네임스페이스에 산다
  finalizers:
    - resources-finalizer.argocd.argoproj.io   # Application을 지우면 만든 리소스도 지운다
spec:
  project: lms                          # 울타리 (⑥)
  source:                               # 어디서 가져오나 = 원하는 상태
    repoURL: https://gitlab.example.com/infra/helm-charts.git
    targetRevision: main                # 브랜치·태그·커밋
    path: services/aidt-lm-service
    helm:
      releaseName: aidt-lm-service      # 렌더링할 때 쓸 이름 (5-2 소유 도장)
      valueFiles:                       # 5-2의 -f와 같다. 뒤에 올수록 이긴다
        - values-stg-common.yaml
        - values-math.yaml
        - values-stg-image-math.yaml
  destination:                          # 어디에 두나 = 실제 상태가 있는 곳
    server: https://stg-cluster.example.com
    namespace: math
  syncPolicy:                           # 어떻게 맞추나 (③)
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - ApplyOutOfSyncOnly=true         # 다른 것만 적용
```

- `source`가 Helm 차트여도 ArgoCD는 **`helm install`을 하지 않는다.** `helm template`처럼 렌더링만 하고 그 결과를 직접 적용한다. 그래서 `helm list`에 안 나온다(5-2 헷갈리기 쉬운 것)
- `targetRevision`을 브랜치로 두면 그 브랜치의 **최신 커밋**을 따라간다. 태그나 커밋 해시로 두면 거기 고정된다
- `finalizers`가 있으면 Application을 지울 때 만든 리소스도 같이 지운다. 리소스는 남기고 Application만 지우려면 `argocd app delete <이름> --cascade=false`

### ② ArgoCD 안쪽 — 누가 무엇을 하나

![push 배포와 pull 배포](/assets/img/posts/devops-basics/53-argocd-loop.svg){: w="1000" h="590" }
_CI는 Git까지만 쓰고, 클러스터 쪽 ArgoCD가 당겨 가서 비교하고 맞춘다_

**한 줄:** 가져와 렌더링하는 쪽(repo-server)과 비교·적용하는 쪽(application-controller)이 나뉘어 있다.

| 구성 요소 | 하는 일 | 장면으로 치면 |
|---|---|---|
| **repo-server** | Git을 가져와 Helm·Kustomize로 **렌더링**해 원하는 상태를 만든다 | 금고에서 배치표를 꺼내 읽기 좋게 정리하는 사람 |
| **application-controller** | 원하는 상태와 실제 상태를 **비교**하고, sync 때 **적용**한다. Health도 여기서 판정한다 | 관제 요원 본인 |
| **argocd-server** | UI, CLI, API 창구. 로그인·권한 확인 | 작전실 상황판과 출입구 |
| **redis** | 렌더링 결과와 클러스터 상태를 잠깐 담아 두는 캐시 | 관제 요원의 메모장 |
| **applicationset-controller** | ApplicationSet을 보고 Application을 찍어 낸다(⑥) | 배치표 양식을 복사해 주는 사람 |
| **notifications-controller** | 상태 변화(sync 실패, Degraded 등)를 Slack·Jira 등으로 알린다 | 무전병 |
| **dex** (선택) | 외부 로그인(SSO) 연결 | 출입증 발급처 |

- 비교 주기는 기본 **3분**(`timeout.reconciliation`)이다. 더 빨리 반영하고 싶으면 Git **웹훅**을 걸어 커밋이 오자마자 refresh하게 한다
- UI의 **Refresh**는 다시 읽어 비교만 한다. **Hard Refresh**는 렌더링 캐시까지 버리고 다시 만든다. 둘 다 적용은 하지 않는다. 적용은 **Sync**다
- ArgoCD는 자기가 만든 리소스에 **추적 표시**를 단다. 최근 버전(3.x)은 기본으로 `argocd.argoproj.io/tracking-id` 주석을 쓴다. 이 표시로 "이 리소스는 이 Application 것"을 안다

### ③ push 배포와 pull 배포

**한 줄:** 누가 클러스터 열쇠를 들고 있느냐의 차이다.

| | push (CI가 직접 배포) | pull (GitOps) |
|---|---|---|
| 클러스터에 적용하는 주체 | CI(젠킨스 등) | 클러스터 쪽 ArgoCD |
| CI가 가진 권한 | **클러스터 접근 권한**(kubeconfig, 토큰) | Git 쓰기 권한 |
| 원하는 상태가 있는 곳 | CI 스크립트 + 실행 순간 | Git |
| 배포 뒤 drift | 다음 배포까지 모른다 | 비교 주기마다 보인다(selfHeal이면 되돌린다) |
| 배포 이력 | CI 빌드 기록 | Git 커밋 |
| 대가 | 단순하다. 도구 하나로 끝난다 | ArgoCD 자체를 운영해야 한다. Git에 적을 수 없는 것은 맡길 수 없다 |

pull 방식에서 CI의 역할은 **빌드하고, 이미지를 올리고, 이미지 태그를 Git에 커밋**하는 데서 끝난다. 이 마지막 커밋을 사람 대신 해 주는 도구(Argo CD Image Updater)도 있다.

### ④ Sync 상태와 Health 상태를 함께 읽기

**한 줄:** 두 상태의 조합이 다음 행동을 정한다.

| Sync | Health | 뜻 | 할 일 |
|---|---|---|---|
| Synced | Healthy | Git대로 깔렸고 잘 돈다 | 정상 |
| OutOfSync | Healthy | 잘 돌지만 Git과 다르다 | 새 커밋을 아직 안 맞췄거나, 누가 손으로 바꿨다. diff를 본다 |
| Synced | Progressing | Git대로 깔렸고 파드가 뜨는 중 | 기다린다. 오래가면 이벤트를 본다 |
| Synced | **Degraded** | Git대로 깔렸지만 **일을 못 한다** | Git과는 맞으니 sync로는 안 고쳐진다. 리소스 자체를 본다(파드 로그, HPA 상태) |
| OutOfSync | Missing | Git에는 있는데 클러스터에 없다 | sync가 안 됐거나 누가 지웠다 |

- Health 판정은 리소스 종류마다 규칙이 있다. Deployment는 롤아웃 진행과 Ready 파드 수, HPA는 `ScalingActive` 같은 조건을 본다. 규칙이 없는 커스텀 리소스는 Lua 스크립트로 직접 정해 줄 수 있다
- **Degraded는 sync로 고쳐지지 않는다.** 이미 Git과 같기 때문이다. Git의 내용 자체(이미지, 리소스 설정)를 고쳐 커밋해야 한다

### ⑤ syncPolicy와 sync 옵션

**한 줄:** 자동화는 하나씩 켠다. 켜기 전에 "손으로만 있는 것"을 확인한다.

```yaml
syncPolicy:
  automated:
    prune: true        # Git에서 지운 리소스를 클러스터에서도 지운다
    selfHeal: true     # 손으로 바꾼 drift를 되돌린다
  syncOptions:
    - CreateNamespace=true          # 대상 네임스페이스가 없으면 만든다
    - ServerSideApply=true          # 서버 쪽 apply(5-1, 5-2)로 적용
    - PruneLast=true                # 지우기는 맨 마지막에
  retry:
    limit: 3                        # 실패하면 다시 시도
```

- `automated`만 켜고 selfHeal을 안 켜면, ArgoCD는 **Git에 새 커밋이 올라왔을 때만** 자동으로 맞춘다. 손으로 바꾼 것은 OutOfSync로 표시만 된다
- **순서가 필요하면 sync-wave.** 리소스에 `argocd.argoproj.io/sync-wave: "-1"`을 달면 숫자가 작은 것부터 적용한다. 네임스페이스나 CRD처럼 먼저 있어야 하는 것에 쓴다
- **적용 전후에 할 일은 hook.** `PreSync`(DB 마이그레이션 Job 등), `PostSync`(점검 Job 등), `SyncFail`

### ⑥ 일부러 비교에서 빼야 하는 것 — HPA와 replicas

**한 줄:** 다른 컨트롤러가 바꾸는 필드는 Git에 적지 않거나, 비교에서 뺀다.

HPA는 부하에 따라 Deployment의 `spec.replicas`를 바꾼다(4-2). 그런데 Git의 Deployment에 `replicas: 2`가 적혀 있으면, HPA가 5로 늘리는 순간 ArgoCD 눈에는 **drift**다. selfHeal이 켜져 있으면 ArgoCD는 2로 되돌리고, HPA는 다시 5로 올린다. **두 관제 요원이 서로 반대로 맞추는 싸움**이 난다.

```yaml
# 방법 1: HPA를 쓸 때는 템플릿에서 replicas를 아예 빼 둔다 (5-2 ① 차트 예시가 이 방식)
{{- if not .Values.autoscaling.enabled }}
replicas: {{ .Values.replicaCount }}
{{- end }}

# 방법 2: Application에서 그 필드를 비교에서 뺀다
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      jsonPointers:
        - /spec/replicas
```

같은 이유로, 웹훅 설정의 `caBundle`처럼 **다른 컨트롤러가 채워 넣는 필드**도 비교에서 빼는 경우가 많다.

### ⑦ 많아지면 — AppProject, ApplicationSet, App of Apps

**한 줄:** 울타리는 Project, 찍어 내기는 ApplicationSet, 묶어 관리하기는 App of Apps.

```yaml
# ApplicationSet: 도메인 목록 하나로 Application 여러 개를 찍어 낸다
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: aidt-lm-service-stg
spec:
  generators:
    - list:
        elements:
          - domain: math
            cluster: https://stg-a.example.com
          - domain: eng
            cluster: https://stg-b.example.com
  template:
    metadata:
      name: 'aidt-lm-service-{{domain}}-stg'
    spec:
      project: lms
      source:
        repoURL: https://gitlab.example.com/infra/helm-charts.git
        targetRevision: main
        path: services/aidt-lm-service
        helm:
          releaseName: aidt-lm-service
          valueFiles:
            - values-stg-common.yaml
            - 'values-{{domain}}.yaml'
            - 'values-stg-image-{{domain}}.yaml'
      destination:
        server: '{{cluster}}'
        namespace: '{{domain}}'
```

| 방식 | 언제 | 대가 |
|---|---|---|
| Application 하나씩 | 서비스가 몇 개 안 될 때 | 늘어나면 같은 내용을 복사하게 된다 |
| **ApplicationSet** | 같은 서비스를 여러 클러스터·도메인에 둘 때 | 템플릿이 하나라, 하나만 예외를 두기가 번거롭다 |
| **App of Apps** | Application 파일들 자체를 Git으로 관리하고 싶을 때. "Application을 만드는 Application" | 한 단계가 더 생겨 처음 보는 사람이 따라가기 어렵다 |

- ApplicationSet이 만든 Application을 손으로 고치면, 컨트롤러가 다시 템플릿대로 덮어쓴다. **고칠 곳은 ApplicationSet**이다
- 이미 떠 있는 리소스를 이어받을 때는 5-2의 소유 도장(`releaseName`)과 이름·네임스페이스를 기존과 똑같이 맞춰야, 새로 만드는 게 아니라 **그대로 편입**된다

> **헷갈리기 쉬운 것:** **ArgoCD는 "배포 도구"라기보다 "비교 도구"다.** 배포 버튼을 누르는 순간에만 일하는 게 아니라, 아무도 배포하지 않을 때도 3분마다 Git과 클러스터를 대조한다. 그래서 ArgoCD를 쓰면 "누가 kubectl로 고친 것"이 숨을 곳이 없다. 반대로, **Git에 적을 수 없는 상태는 ArgoCD가 맡을 수 없다.** 파드 안에 파일을 복사해 넣는 배포, 배포 순간 스크립트가 계산하는 값처럼 Git 밖에서 정해지는 것은 ArgoCD가 비교할 기준이 없다.
{: .prompt-warning }

### ⑧ 5-1, 5-2와 이어 보기

| | 원하는 상태가 있는 곳 | 언제 맞추나 | 기록 |
|---|---|---|---|
| `kubectl apply` (5-1) | 내 손의 파일 | 실행할 때 | last-applied 주석 |
| `helm upgrade` (5-2) | 차트 + values(+ CI가 넘긴 값) | 실행할 때 | 클러스터 안 release Secret |
| **ArgoCD (5-3)** | **Git** | **계속** (비교 주기마다) | **Git 커밋** + ArgoCD 히스토리 |

세 개 모두 "원하는 상태를 적고, 차이를 메운다"는 선언형이다. 차이는 **원하는 상태를 어디에 두고, 얼마나 자주 맞추느냐**다. ArgoCD는 그 둘을 Git과 "계속"으로 정한 것이다.

---

> **겪은 일**
>
> - **지금 회사 — CI의 일을 Git 커밋까지로 줄였다.** 예전에는 젠킨스가 빌드부터 `helm upgrade --install`까지 다 했다. 원하는 상태는 젠킨스 스크립트 안에서 조립됐다(5-2). ArgoCD로 옮기면서 값을 Git의 values 파일로 꺼내고, 젠킨스는 **이미지를 빌드해 올린 뒤 이미지 태그 파일 한 줄을 고쳐 커밋**하는 데서 멈추게 했다. 그 뒤는 ArgoCD가 Git을 보고 맞춘다. push에서 pull로 바뀐 것이다(③).
> - **지금 회사 — selfHeal은 아직 켜지 않았다.** 자동 sync와 prune까지만 켜 두었다. 팀에서는 아직 클러스터에 직접 접속해 `kubectl`로 고치는 일이 잦다. 이 상태에서 selfHeal을 켜면, 누군가 급하게 손으로 고친 것을 ArgoCD가 3분 안에 말없이 Git 상태로 되돌린다. 고친 사람은 이유를 모른 채 같은 수정을 반복하게 된다. 스테이징의 배포 전략이 `Recreate`라, 예상하지 못한 순간에 되돌리기가 일어나면 짧은 중단이 생길 수도 있었다. 그래서 selfHeal은 "손으로 고치지 않고 Git으로 고친다"가 팀의 습관이 된 뒤에 켜기로 했다. 그전까지는 손으로 고친 것이 OutOfSync로 **보이기만** 하게 두었다(③, ⑤).
> - **지금 회사 — "원하는 상태"는 파일 단위로 정해진다.** 두 도메인을 따로 배포하고 싶었는데, 한쪽 이미지만 바꿔도 두 Application이 같이 움직였다. 처음엔 ApplicationSet 구조 탓으로 짐작했다. 실제 원인은 두 Application이 **이미지 태그 파일 하나를 같이 보고 있었던 것**이었다. Git의 그 파일이 바뀌면 둘 다 "원하는 상태가 바뀌었다"가 되는 게 당연했다. 이미지 태그 파일을 도메인별로 나누니 각자 따로 움직였다(⑦의 `values-stg-image-{{domain}}.yaml`).
> - **지금 회사 — Synced인데 Degraded.** ArgoCD 알림에 "Degraded가 되면 울리는" 트리거를 두었는데, 이 알림이 Git과는 완벽히 맞는 상태에서 넉 달 동안 CPU 지표를 못 읽던 HPA를 잡아냈다(4-2, 7-3). 배포 성공(Sync)과 서비스가 건강한지(Health)가 다른 질문이라는 걸 알림 하나로 겪었다(④).
> - **지금 회사 — Git에 적을 수 없어서 미뤘다.** 프론트엔드는 빌드한 정적 파일을 공유 볼륨에 복사해 웹서버가 읽는 방식이었다. "어떤 파일이 떠 있어야 하나"가 Git의 매니페스트가 아니라 **복사라는 행동**에 있어서, ArgoCD가 비교할 기준이 없었다. 그래서 프론트엔드 전환은 렌더링 방식이 바뀐 뒤로 미루고, 백엔드와 함께 옮기기로 했다. 한쪽만 먼저 옮기면 배포 경로가 두 갈래가 돼 팀이 따라오기 어렵다고 봤기 때문이다.
{: .prompt-info }

---

## 왜 이 방식인가 — 세 줄

| | |
|---|---|
| **장점** | 원하는 상태가 Git 한 곳에 모이고, 모든 변경이 커밋으로 남는다. 배포 뒤의 drift가 계속 보이고, 원하면 자동으로 되돌린다. CI가 클러스터 열쇠를 들고 있지 않아도 된다. Sync와 Health를 따로 보여 줘 "배포는 됐는데 서비스가 아프다"를 놓치지 않는다 |
| **대가** | ArgoCD 자체를 운영해야 한다(업그레이드, 권한, 장애). Git에 적을 수 없는 것은 맡길 수 없다. 손으로 고치는 습관이 있는 팀은 selfHeal에 당황한다. HPA처럼 다른 컨트롤러가 바꾸는 필드는 따로 다뤄야 한다. 되돌리기가 Git을 거치니, 급할 때 한 단계가 더 있다 |
| **다른 선택지** | CI에서 `helm upgrade`를 그대로 쓰는 push 방식(단순하고 도구가 하나). 같은 pull 방식의 Flux(UI 없이 더 가볍다). 서비스가 몇 개 안 되고 손 수정이 거의 없다면 push로도 충분하다 |

---

## 5-3편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| ArgoCD가 하는 일 | 관제 요원이 배치표와 현장을 계속 대조한다 | Git(원하는 상태)과 클러스터(실제 상태)를 계속 비교하고 맞춘다 |
| 원하는 상태는 어디에 | 금고의 공식 배치표 | Git. 렌더링 결과가 원하는 상태. 변경은 커밋으로 |
| Synced / OutOfSync | 배치표와 현장이 같은가 | 기본 3분마다(웹훅이면 바로) 비교. 다르면 OutOfSync = drift |
| sync 옵션 | 자동으로? 없는 건 철수? 몰래 바꾼 건? | automated, prune, selfHeal. prune·selfHeal은 기본 꺼짐 |
| Sync vs Health | 도착했다 ≠ 임무 성공 | Synced인데 Degraded 가능. Degraded는 sync로 안 고쳐진다 |
| 되돌리기 | 배치표를 어제 판으로 | git revert. app rollback은 자동 sync를 끄고 쓰는 임시 수단 |
| 울타리 | 팀마다 배치 가능한 곳 | AppProject: sourceRepos, destinations, whitelist, roles |
| push vs pull | 누가 현장에 들어가나 | push는 CI가 클러스터 권한, pull은 CI는 Git까지·ArgoCD가 적용 |
| HPA와 replicas | 두 관제 요원의 싸움 | replicas를 템플릿에서 빼거나 ignoreDifferences |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 여섯 줄을 말해 보라</summary>

배치를 바꾸려면 배치표를 고친다(Git, 커밋) → 관제 요원이 3분마다 배치표와 현장을 대조한다(Synced / OutOfSync, drift) → 맞추는 건 sync이고 자동·철수·되돌리기는 따로 정한다(automated, prune, selfHeal) → 도착했다고 임무 성공은 아니다(Sync와 Health는 따로) → 되돌리기는 배치표를 어제 판으로(git revert) → 팀마다 배치 가능한 곳이 정해져 있다(AppProject).

</details>

<details markdown="1">
<summary>2. 누가 `kubectl scale`로 레플리카를 3에서 1로 줄였다. ArgoCD는 어떻게 반응하나?</summary>

다음 비교 때 Git(3)과 클러스터(1)가 다르니 OutOfSync로 표시한다. selfHeal이 켜져 있으면 곧바로 3으로 되돌린다. 꺼져 있으면 표시만 하고, 다음에 Git에 새 커밋이 올라와 sync될 때 3으로 맞춘다. 단 HPA가 replicas를 관리하고 템플릿에서 replicas를 뺐거나 ignoreDifferences로 뺐다면, 그 필드는 비교 대상이 아니다.

</details>

<details markdown="1">
<summary>3. Application이 Synced인데 Degraded다. Sync 버튼을 누르면 고쳐지나?</summary>

안 고쳐진다. Synced는 이미 Git과 클러스터가 같다는 뜻이라, sync해도 같은 것을 다시 적용할 뿐이다. Degraded는 리소스가 일을 못 한다는 뜻이니 파드 로그, 이벤트, HPA 조건 같은 리소스 자체를 보고, 원인이 Git의 내용(이미지, 리소스 설정)이면 고쳐서 커밋한다.

</details>

<details markdown="1">
<summary>4. 방금 배포가 잘못돼서 되돌리고 싶다. 자동 sync가 켜져 있다. 어떻게 하나?</summary>

Git에서 되돌린다. 문제 커밋을 `git revert`하거나 이미지 태그를 이전 값으로 커밋하면, ArgoCD가 그걸 원하는 상태로 보고 sync한다. `argocd app rollback`은 자동 sync가 켜진 Application에는 쓸 수 없다. 급하면 자동 sync를 끄고 rollback한 뒤, Git도 같은 상태로 맞추고 자동 sync를 다시 켠다.

</details>

<details markdown="1">
<summary>5. 젠킨스가 `helm upgrade`로 배포하는 방식과 ArgoCD 방식의 차이를 권한과 drift 관점에서 말해 보라</summary>

젠킨스 방식(push)은 CI가 클러스터 접근 권한을 들고 배포 순간에만 맞추고, 배포 뒤의 drift는 다음 배포까지 모른다. ArgoCD 방식(pull)은 CI는 Git 쓰기 권한만 있으면 되고, 클러스터 쪽 ArgoCD가 Git을 당겨 와 계속 비교하니 drift가 비교 주기마다 보이고 selfHeal이면 되돌린다. 원하는 상태와 이력도 Git 커밋에 다 남는다.

</details>

<details markdown="1">
<summary>6. HPA를 쓰는 Deployment가 ArgoCD에서 계속 OutOfSync와 Synced를 오간다. 왜이고 어떻게 고치나?</summary>

Git의 Deployment에 replicas가 적혀 있어서, HPA가 replicas를 바꿀 때마다 ArgoCD가 drift로 본다. selfHeal이면 서로 되돌리는 싸움까지 난다. HPA를 쓸 때는 템플릿에서 replicas를 빼거나, Application의 ignoreDifferences로 `/spec/replicas`를 비교에서 뺀다.

</details>

**다음 편:** (5-4) Terraform — 멱등성은 state 안에서만 성립한다 (정리 예정). 그 전까지는 [(6-1) Pull과 Push](/posts/devops-basics-6-1-pull-push/)로 이어진다
