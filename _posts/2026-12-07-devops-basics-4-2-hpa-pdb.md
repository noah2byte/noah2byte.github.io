---
title: "DevOps 기본기 다시 쓰기 (4-2) 늘리고 지키기 — HPA는 requests 대비 사용률로 계산한다"
date: 2026-12-07 09:10:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

파드 수를 **자동으로 늘리고 줄이는 HPA**와, 노드를 비울 때 파드가 **한꺼번에 빠지지 않게 지키는 PDB**를 장면 하나로 떠올릴 수 있게 된다. 핵심은 둘이다.

- **HPA는 "requests 대비 몇 %를 쓰나"로 계산한다.** 그래서 requests가 없으면 계산 자체를 못 한다.
- **PDB는 계획된 이동(노드 비우기)만 막는다.** 파드가 갑자기 죽는 건 못 막는다.

이걸 알면 "HPA가 왜 안 늘어나요", "HPA 목표 70%는 무엇의 70%인가요", "노드 drain이 왜 안 끝나요"에 답할 수 있다.

장면은 4-1편의 **스탯 카드와 퀸젯**을 이어 간다.

**앞 편 복습 한 줄:** requests는 노드에 들어갈 때 쓰는 예약이고, limits는 들어간 뒤의 상한이다. 스케줄러는 requests 합계만 본다(4-1).

---

## 먼저 알아 둘 것

### 왜 자동으로 늘리고, 왜 지켜야 하나

요청은 시간대마다 다르다. 수업이 몰리는 시간에는 파드가 많이 필요하고, 새벽에는 적게 필요하다. 사람이 그때마다 파드 수를 바꿀 수는 없다. 그래서 **사용량을 보고 파드 수를 자동으로 바꾸는 장치**가 HPA다.

반대로 파드를 **일부러 줄여야** 할 때도 있다. 노드를 점검하거나 업그레이드하려면 그 노드의 파드를 다른 노드로 옮겨야 한다. 이때 같은 서비스의 파드가 한꺼번에 빠지면 서비스가 멈춘다. **"최소 이만큼은 남겨라"를 지키는 규칙**이 PDB다.

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **HPA** (Horizontal Pod Autoscaler) | 사용률을 보고 Deployment의 **파드 수(replicas)를 바꾸는** 장치. "가로로(개수를) 늘린다" |
| **metrics-server** | 노드마다 kubelet에게서 파드의 **실제 CPU·메모리 사용량**을 모아 주는 구성요소. `kubectl top`도 이걸 쓴다 |
| **PDB** (PodDisruptionBudget) | "이 파드들은 계획된 이동 중에도 **최소 몇 개는 살아 있어야 한다**"는 규칙 |
| **drain** | 노드 점검 전에 그 노드의 파드를 **모두 다른 노드로 옮기는** 작업. `kubectl drain` |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **사용률(Utilization)** | 실제 사용량 ÷ requests. HPA 목표 70%는 "requests의 70%"다 |
| **minReplicas / maxReplicas** | HPA가 내려가고 올라갈 수 있는 파드 수의 바닥과 천장 |
| **안정화 창** | 줄일 때 바로 줄이지 않고 최근 몇 분의 값을 보고 정하는 시간. 기본 5분 |
| **eviction API** | "이 파드를 내보내도 되나"를 PDB에 물어보고 내보내는 쿠버네티스 API. drain이 이걸 쓴다 |
| **minAvailable / maxUnavailable** | PDB에 적는 값. "최소 몇 개는 살아 있어야" / "최대 몇 개까지는 빠져도 된다". Deployment에도 이름이 같은 `maxUnavailable`이 있지만 **다른 칸**이다(아래 ⑤) |
| **Cluster Autoscaler** | 파드가 들어갈 자리가 없으면 노드를 늘리고, 노드가 남으면 줄이는 장치. HPA와 다른 것이다 |

---

## 한 줄

> **HPA는 15초마다 파드들의 실제 사용량을 requests로 나눠 사용률을 구하고, "현재 수 × 사용률 ÷ 목표"로 파드 수를 정해 Deployment의 replicas만 고친다. requests가 없으면 이 계산을 못 한다. PDB는 drain 같은 계획된 퇴거에서 최소 인원을 지키게 하지만, 노드 장애나 크래시는 막지 못한다.**
{: .prompt-tip }

---

## 장면 — 출동이 몰린 날, 퀸젯을 정비하는 날

![증원과 최소 인원](/assets/img/posts/devops-basics/42-avengers-reinforce.svg){: w="1000" h="600" }
_왼쪽은 늘릴 때(HPA), 오른쪽은 퀸젯을 비울 때(PDB)다. 보라색 글씨가 실제 이름이다_

### ① 증원 담당은 "예약 대비 몇 %"를 본다 — HPA

출동 요청이 몰리기 시작했다. 어벤져스 본부에는 **증원 담당**이 있다.

> 증원 담당: "지금 멤버 2명. 측정기로 보니 각자 **스탯 카드 평소치의 90%**만큼 출력을 쓰고 있군. 우리 목표는 60%까지만 쓰게 하는 거야."

증원 담당은 "출력을 얼마나 쓰나"를 **절대량이 아니라 평소치 대비 비율**로 본다. 4-1편의 스탯 카드가 여기서 다시 쓰인다.

**실제로는:** 증원 담당이 **HPA**, 측정기가 **metrics-server**, 평소치가 **requests**다. HPA의 `averageUtilization: 60`은 **"requests의 60%"**라는 뜻이다. limits의 60%도, 노드의 60%도 아니다.

### ② 비율로 인원을 계산한다 — 증원 공식

> 증원 담당: "2명 × 90 ÷ 60 = 3명. 한 명 더 부른다."

계산은 이것뿐이다. 소수점이 나오면 올린다.

**실제로는:** HPA는 **원하는 파드 수 = ⌈현재 파드 수 × 현재 사용률 ÷ 목표 사용률⌉**로 계산한다. 그리고 Deployment의 `replicas`를 그 숫자로 고친다. 파드를 직접 만들지는 않는다. 숫자가 바뀌면 그다음은 늘 하던 대로 ReplicaSet이 파드를 만들고, 스케줄러가 노드를 고른다.

### ③ 스탯 카드가 없는 멤버가 있으면 아무도 부르지 못한다

> 증원 담당: "어, 이 멤버는 **스탯 카드에 평소치가 없네.** 그럼 '몇 %'를 쓰는지 구할 수가 없잖아. 증원 계산 불가."

"얼마 중에 얼마"에서 **"얼마 중에"가 없으니** 비율이 나오지 않는다. 증원 담당은 아무도 부르지 못한다. 그런데 **요란하게 경고하지도 않는다.** 그냥 조용히 안 부른다.

**실제로는:** 파드의 컨테이너 중 하나라도 CPU requests가 없으면, HPA는 `ScalingActive: False`, `FailedGetResourceMetric: missing request for cpu`를 남기고 계산을 멈춘다. 파드는 멀쩡히 돌아가니, `kubectl describe hpa`를 보기 전에는 모른다.

### ④ 퀸젯을 정비할 때는 최소 인원을 지킨다 — PDB

퀸젯 1을 정비해야 한다. 거기 탄 멤버를 모두 다른 퀸젯으로 옮겨야 한다. 그런데 스톤 경비 3명 중 여럿이 그 퀸젯에 있다.

> 규칙: "스톤 경비는 **언제나 최소 2명**이 지키고 있어야 한다."
>
> 정비 담당: "경비 1, 옮겨도 되나?" — 규칙: "남는 2명 ≥ 2. **허락.**"
>
> 정비 담당: (경비 1이 아직 새 퀸젯에 자리 잡기 전) "경비 2도 옮겨도 되나?" — 규칙: "남는 1명 < 2. **기다려.**"

정비 담당은 거절당하면 조금 뒤 다시 묻는다. 경비 1이 새 퀸젯에 자리를 잡으면, 그때 경비 2를 옮길 수 있다. **한 명씩** 옮겨지니 스톤은 비지 않는다.

**실제로는:** 정비가 **drain**, 규칙이 **PDB**(`minAvailable: 2`)다. `kubectl drain`은 파드를 바로 지우지 않고 **eviction API**로 "내보내도 되나"를 묻는다. PDB를 어기게 되면 거절되고, drain은 재시도하며 기다린다.

### ⑤ 규칙은 계획된 이동만 막는다

> 정비 담당: "그런데 경비가 **갑자기 쓰러지면?**"
>
> 규칙: "그건 내가 막을 수 없어. 나는 **옮겨도 되냐고 물어 오는 경우**에만 답한다."

**실제로는:** PDB는 eviction API를 거치는 퇴거(drain, Cluster Autoscaler의 노드 축소 등)만 막는다. 노드 장애, 컨테이너 크래시, OOMKilled, `kubectl delete pod`, Deployment 롤링 업데이트는 PDB를 거치지 않는다. 롤링 업데이트 중 "원하는 개수보다 최대 몇 개까지 모자라도 되나"는 Deployment의 `maxUnavailable`이, "원하는 개수보다 최대 몇 개까지 더 띄워도 되나"는 `maxSurge`가 정한다.

---

## 눈 감고 떠올리기

1. 증원 담당은 **평소치 대비 몇 %**를 본다 (HPA 목표 = requests 대비 사용률)
2. **현재 인원 × 사용률 ÷ 목표**로 인원을 정하고, 숫자만 바꾼다 (Deployment replicas만 고친다)
3. **평소치가 없으면 비율을 못 구해 조용히 아무도 안 부른다** (requests 없음 → ScalingActive False)
4. 퀸젯을 정비할 때는 **최소 인원을 남기며 한 명씩** 옮긴다 (drain + PDB, eviction API)
5. 규칙은 **물어 오는 이동만** 막는다. 갑자기 쓰러지는 건 못 막는다 (장애·크래시·롤링은 PDB 밖)

---

## 자세히 — 실제 이름으로 다시 보기

![HPA 한 바퀴와 PDB의 범위](/assets/img/posts/devops-basics/42-hpa-loop.svg){: w="1000" h="500" }
_HPA는 숫자만 바꾸고, PDB는 물어 오는 퇴거에만 답한다_

### ① HPA를 적는 법

**한 줄:** 대상(Deployment), 바닥과 천장(min/max), 목표(requests 대비 사용률)를 적는다.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-backend
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api-backend
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60    # requests의 60%
```

- `type: Utilization`은 **requests가 있어야** 계산된다. requests 없이 쓰려면 `type: AverageValue`(예: 파드당 `300m`)처럼 절대값 목표를 적는다
- 사용률은 **파드 단위**로 계산된다. 파드 안 모든 컨테이너의 사용량 합 ÷ requests 합이다. 그래서 사이드카를 포함해 **모든 컨테이너**에 requests가 있어야 한다
- 메모리로도 걸 수 있지만, 메모리는 파드를 늘려도 잘 줄지 않는 앱이 많다(자바 힙처럼 한 번 잡으면 놓지 않는 경우). 그래서 보통 CPU나 요청 수 같은 지표로 건다

### ② 계산과 안전장치

**한 줄:** ⌈현재 수 × 현재 값 ÷ 목표 값⌉. 여기에 "흔들리지 말라"는 장치가 붙는다.

| 장치 | 기본 동작 | 이유 |
|---|---|---|
| 주기 | 15초마다 계산 | 너무 자주 바꾸면 흔들린다 |
| 허용 오차 | 목표와 10% 안쪽 차이면 그대로 | 59%와 61% 사이를 오가며 늘었다 줄었다 하지 않게 |
| 늘릴 때 | 바로 늘린다 | 요청이 몰릴 때 늦으면 장애다 |
| 줄일 때 | **최근 5분** 동안의 계산값 중 가장 큰 값을 따른다 | 잠깐 한가하다고 바로 줄였다가 다시 몰리면 곤란하다 |
| 바닥·천장 | min 아래, max 위로는 안 간다 | 최소 가용성과 비용 상한 |

```bash
kubectl get hpa -n app                       # TARGETS: 90%/60%, REPLICAS
kubectl describe hpa api-backend -n app      # Conditions와 Events. 계산 실패 이유가 여기 있다
kubectl top pod -n app                       # 실제 사용량 (metrics-server)
```

`describe hpa`의 Conditions 세 줄을 읽는 법:

| 조건 | False면 |
|---|---|
| `AbleToScale` | 대상 Deployment를 못 찾거나 고칠 수 없다 |
| `ScalingActive` | **지표를 못 읽는다.** requests 없음, metrics-server 없음이 흔한 원인 |
| `ScalingLimited` | (True일 때 주의) min이나 max에 막혀 원하는 만큼 못 바꿨다 |

### ③ HPA가 늘렸는데도 안 늘어날 때

**한 줄:** HPA는 숫자만 바꾼다. 그 뒤가 막히면 파드는 Pending으로 남는다.

- 새 파드가 들어갈 **노드 자리(requests 기준)**가 없으면 Pending이다(4-1). 노드를 자동으로 늘리려면 **Cluster Autoscaler**가 따로 있어야 한다. HPA는 노드를 늘리지 않는다
- **GitOps·Helm과 replicas가 싸우는 문제:** Deployment 매니페스트에 `replicas: 1`이 적혀 있으면, 배포(sync, `helm upgrade`)할 때마다 HPA가 늘려 둔 수를 1로 되돌린다. 그다음 HPA가 다시 늘린다. HPA를 쓰면 **매니페스트에서 replicas를 빼거나**, 차트에서 HPA가 켜져 있으면 replicas를 안 쓰도록 분기한다

```yaml
# 흔한 Helm 차트 분기
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
```

### ④ PDB를 적는 법

**한 줄:** 어떤 파드를(selector) 최소 몇 개 남길지(minAvailable) 또는 최대 몇 개까지 빠져도 되는지(maxUnavailable) 적는다.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-backend
  namespace: app
spec:
  minAvailable: 2          # 또는 maxUnavailable: 1. 둘 중 하나만
  selector:
    matchLabels:
      app: api-backend
```

```bash
kubectl get pdb -n app
# NAME          MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS
# api-backend   2               N/A               1     ← 지금 1개까지는 내보내도 된다
```

- `ALLOWED DISRUPTIONS`가 **0이면 drain이 거기서 멈춘다.** 파드가 Ready가 아니어서 이미 최소 인원에 못 미칠 때도 0이 된다
- 개수 대신 `50%`처럼 비율로도 적을 수 있다. HPA로 파드 수가 바뀌는 서비스라면 비율이 자연스럽다

> **헷갈리기 쉬운 것:** **replicas 1에 `minAvailable: 1`인 PDB를 걸면 drain이 영원히 안 끝난다.** 하나뿐인 파드를 내보내면 0개가 되니, PDB가 매번 거절하기 때문이다. 노드 업그레이드가 그 노드에서 멈춰 선다. 파드가 하나뿐이면 PDB로 지킬 수 있는 게 없다. 먼저 replicas를 2 이상으로 늘리는 게 순서다. 반대로 PDB를 **아예 안 걸면** drain이 같은 서비스의 파드를 한꺼번에 내보낼 수 있다.
{: .prompt-warning }

### ⑤ 셋은 서로 다른 일을 한다

| | HPA | Cluster Autoscaler | PDB |
|---|---|---|---|
| 바꾸는 것 | 파드 수 | 노드 수 | 아무것도 안 바꾼다 |
| 보는 것 | requests 대비 사용률 | Pending 파드, 남는 노드 | eviction 요청 |
| 없으면 | 사람이 파드 수를 바꾼다 | Pending이 풀리지 않는다 | drain이 파드를 한꺼번에 뺄 수 있다 |

### ⑥ 이름이 같은 두 maxUnavailable

**한 줄:** PDB의 `maxUnavailable`은 **노드 비우기**를, Deployment의 `maxUnavailable`은 **배포**를 다룬다. 이름만 같고 쓰이는 때가 다르다.

| | PDB의 `maxUnavailable` | Deployment의 `strategy.rollingUpdate.maxUnavailable` |
|---|---|---|
| 언제 쓰이나 | drain처럼 eviction API로 파드를 내보낼 때 | 롤링 업데이트로 새 버전을 배포할 때 |
| 뜻 | 계획된 퇴거로 **동시에 빠져 있어도 되는** 파드 수 | 배포 중 **원하는 개수보다 모자라도 되는** Ready 파드 수 |
| 기본값 | 없음(직접 적는다) | 25%(내림). 짝꿍 `maxSurge`는 25%(올림) |
| 예: replicas 4, 값 1 | drain은 파드를 한 번에 1개씩만 내보낸다 | 배포 중 Ready 파드가 3개 밑으로 떨어지지 않는다 |

- Deployment 쪽은 `maxSurge`와 함께 본다. `maxUnavailable: 0`, `maxSurge: 1`이면 **새 파드를 먼저 하나 더 띄우고 Ready가 되면 옛 파드를 내린다.** 원래 개수 아래로는 한 번도 안 떨어진다. 둘 다 0으로 둘 수는 없다
- 그래서 "배포 중에도, 노드 점검 중에도 최소 인원을 지키고 싶다"면 **두 칸을 따로** 적어야 한다

---

> **겪은 일**
>
> - **지금 회사 — HPA가 넉 달 동안 계산을 못 하고 있었다.** ArgoCD 알림이 "sync는 성공했는데 상태가 Degraded"라고 알려 왔다. 파드는 45일째 재시작 0회로 멀쩡했다. 범인은 HPA였다. `ScalingActive: False`, 메시지는 `missing request for cpu`였고, 이 상태가 넉 달 전부터 이어지고 있었다. 4-1편에서 말한 **requests 빈칸**이 원인이었다. 그동안 사고가 없었던 건 그 서비스의 HPA가 `minReplicas: 1`, `maxReplicas: 1`이라 **계산이 되든 안 되든 결과가 1개로 같았기 때문**이다. max를 올리는 순간부터는 "늘려야 할 때 조용히 안 늘어나는" 문제가 된다. 장면으로 치면 **평소치가 빈 스탯 카드 때문에 증원 담당이 넉 달째 계산을 못 하고 있었는데, 정원이 1명이라 아무도 몰랐던 것**이다. 자세한 기록은 [이 글](/posts/argocd-hpa-degraded-postmortem/)에 있다.
> - **지금 회사 — 배포할 때마다 사람이 HPA를 다시 맞췄다.** 예전 배포 방식은 배포할 때 파드를 1개로 내리고, 배포가 끝나면 사람이 클러스터에 들어가 HPA를 다시 조정했다. 부하가 높은 시간에 배포하면 파드가 15개에서 1개로 확 줄어드는 위험도 있었다. 배포 시간을 9시간에서 10분으로 줄일 때 이 수작업을 스크립트로 옮겼다. 그 과정은 [젠킨스 배포 개선 1편](/posts/jenkins-deploy-01/)에 있다.
> - **지금 회사 — SSR PoC에서는 HPA와 PDB를 검증하지 못했다.** PoC는 replicas 1, HPA를 끈 상태로 진행했다. 그래서 롤링 업데이트, PDB, HPA 동작은 "검증하지 못한 것"으로 남겼다. 위의 경고처럼, replicas 1인 채로 PDB만 붙이면 오히려 노드 작업이 막힐 수 있다. 운영으로 갈 때 **replicas를 먼저 2 이상으로 올리고 나서** PDB를 거는 순서로 볼 과제다.
{: .prompt-info }

---

## 4-2편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| HPA 목표 60%는 무엇의 60%인가 | 스탯 카드 평소치의 60% | requests 대비 사용률. limits도 노드도 아니다 |
| HPA는 어떻게 계산하나 | 2명 × 90 ÷ 60 = 3명 | ⌈현재 수 × 현재 사용률 ÷ 목표⌉, 15초마다. 줄일 때는 5분 안정화 |
| HPA가 안 늘어난다 | 평소치가 없어 비율을 못 구한다 | `describe hpa`의 ScalingActive. requests·metrics-server 확인 |
| 늘렸는데 Pending | 퀸젯에 자리가 없다 | 노드 requests 여유 부족. HPA는 노드를 안 늘린다(Cluster Autoscaler) |
| PDB란 | 최소 인원 규칙 | eviction API로 오는 계획된 퇴거에서 minAvailable/maxUnavailable을 지킨다 |
| PDB가 못 막는 것 | 갑자기 쓰러지는 멤버 | 노드 장애, 크래시, delete pod, 롤링 업데이트(Deployment의 maxUnavailable·maxSurge가 맡는다) |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 다섯 줄을 말해 보라</summary>

증원 담당은 평소치 대비 몇 %를 본다(HPA 목표 = requests 대비 사용률) → 현재 인원 × 사용률 ÷ 목표로 인원을 정하고 숫자만 바꾼다(replicas) → 평소치가 없으면 조용히 아무도 안 부른다(ScalingActive False) → 퀸젯을 정비할 때는 최소 인원을 남기며 한 명씩 옮긴다(drain + PDB) → 규칙은 물어 오는 이동만 막는다(장애·크래시는 PDB 밖).

</details>

<details markdown="1">
<summary>2. 파드 3개가 각각 requests의 80%를 쓰고 있고 목표는 60%다. HPA는 몇 개로 만드나?</summary>

⌈3 × 80 ÷ 60⌉ = ⌈4⌉ = 4개. 차이가 허용 오차(10%)보다 크고 maxReplicas가 4 이상이라면 4개로 늘린다.

</details>

<details markdown="1">
<summary>3. 트래픽이 몰리는데 HPA가 파드를 안 늘린다. 먼저 볼 곳은?</summary>

`kubectl describe hpa`의 Conditions. ScalingActive가 False면 지표를 못 읽는 것이다(모든 컨테이너의 requests, metrics-server). ScalingLimited가 True면 maxReplicas에 막힌 것이다. 숫자는 늘렸는데 파드가 Pending이면 노드 자리 문제다.

</details>

<details markdown="1">
<summary>4. 노드 drain이 끝나지 않는다. 의심할 것은?</summary>

`kubectl get pdb -A`에서 ALLOWED DISRUPTIONS가 0인 PDB. replicas 1에 minAvailable 1을 걸었거나, 파드가 Ready가 아니어서 이미 최소 인원에 못 미치는 경우다.

</details>

<details markdown="1">
<summary>5. PDB를 걸어 두었는데 배포 중에 파드가 한꺼번에 내려갔다. 왜?</summary>

Deployment 롤링 업데이트는 PDB(eviction API)를 거치지 않는다. 배포 중에 Ready 파드가 몇 개까지 모자라도 되는지는 Deployment의 `strategy.rollingUpdate.maxUnavailable`, 몇 개까지 더 띄워도 되는지는 `maxSurge`가 정한다. 이 값을 크게(예: 100%) 잡았다면 PDB와 상관없이 한꺼번에 내려갈 수 있다.

</details>

**다음 시리즈:** (5-1) 멱등성과 선언형 — 몇 번 해도 한 번 한 것과 같다
