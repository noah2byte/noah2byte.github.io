---
title: "DevOps 기본기 다시 쓰기 (4-1) requests와 limits — requests는 자리 예약, limits는 상한선이다"
date: 2026-12-07 09:00:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

파드에 적는 `requests`와 `limits`가 **각각 언제, 누구에게 쓰이는지** 장면 하나로 떠올릴 수 있게 된다. 핵심은 하나다. **requests는 파드가 노드에 들어갈 때 쓰는 "자리 예약"이고, limits는 들어간 뒤에 넘으면 제재받는 "상한선"이다.** 둘은 쓰이는 때도, 쓰는 쪽도 다르다.

이걸 알면 "노드는 한가한데 왜 파드가 Pending인가요", "limit을 넉넉히 줬는데 왜 파드가 쫓겨났나요", "requests는 왜 꼭 적어야 하나요"에 답할 수 있다.

이번 시리즈(4-1 ~ 4-2)의 장면도 3편에 이어 **어벤져스**다. 이번엔 멤버들의 **스탯 카드**와 멤버를 실어 나르는 수송기 **퀸젯**이 무대다. 헐크는 평소엔 배너지만 화나면 커진다. 아이언맨 수트는 출력에 한계가 있다. requests와 limits가 딱 그렇다.

**앞 시리즈 복습 한 줄:** 컨테이너의 메모리 상한을 넘으면 커널이 프로세스를 끝내고(OOMKilled, 137), CPU 상한에 닿으면 끝내지 않고 멈춰 세운다(throttling)(2-1). 이번 편은 그 상한을 **쿠버네티스가 어떻게 정하고 쓰는지**를 본다.

---

## 먼저 알아 둘 것

### 왜 자원을 적어야 하나

노드 하나에는 파드가 여러 개 산다. 쿠버네티스는 새 파드를 **어느 노드에 놓을지** 정해야 하고, 파드 하나가 자원을 다 먹어 **이웃 파드를 굶기는 일**도 막아야 한다.

그런데 쿠버네티스는 파드가 앞으로 얼마나 쓸지 모른다. 그래서 **파드를 만드는 사람이 미리 적어 준다.** "최소 이만큼은 있어야 한다"가 requests, "아무리 많아도 이만큼까지만"이 limits다.

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **requests** | "이 컨테이너에 최소 이만큼은 확보해 달라"는 **예약**. 스케줄러가 노드를 고를 때 쓴다 |
| **limits** | "이 컨테이너는 이만큼을 넘으면 안 된다"는 **상한**. 노드에 들어간 뒤 커널(cgroup)이 지킨다 |
| **스케줄러** | 새 파드를 어느 노드에 놓을지 정하는 쿠버네티스 구성요소 |
| **allocatable** | 노드 전체 용량에서 OS와 kubelet 몫을 뺀, **파드에게 줄 수 있는 양** |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **m (밀리코어)** | CPU 단위. `1000m` = 1코어, `500m` = 0.5코어 |
| **Mi / Gi** | 메모리 단위. `512Mi`, `2Gi`처럼 쓴다 |
| **Pending** | 파드가 만들어졌지만 아직 들어갈 노드를 못 찾은 상태 |
| **오버커밋** | 노드에 있는 파드들의 limits 합계가 노드 용량을 넘는 상태 |
| **QoS 등급** | requests·limits를 적은 방식으로 자동으로 정해지는 파드 등급. Guaranteed, Burstable, BestEffort |
| **Evicted** | 노드 자원이 모자라 kubelet이 파드를 내보낸 것. OOMKilled와 다르다 |

---

## 한 줄

> **requests는 스케줄러가 노드를 고를 때 보는 예약이고, limits는 노드에 들어간 뒤 넘으면 제재받는 상한이다. 스케줄러는 실제 사용량이 아니라 requests 합계만 본다. 메모리 limit을 넘으면 OOMKilled, CPU limit을 넘으면 throttling, 노드 전체가 모자라면 예약보다 많이 쓰는 파드부터 Evicted된다.**
{: .prompt-tip }

---

## 장면 — 퀸젯에 오르는 멤버들의 스탯 카드

![퀸젯 탑승](/assets/img/posts/devops-basics/41-avengers-quinjet.svg){: w="1000" h="640" }
_위는 탈 때(requests), 아래는 이륙한 뒤(limits)다. 보라색 글씨가 실제 이름이다_

출동이 잡혔다. 멤버들은 여러 대의 **퀸젯**에 나눠 탄다. 퀸젯마다 **공간**과 **엔진 출력**은 정해져 있다. 그리고 멤버마다 **스탯 카드**가 있다.

### ① 멤버마다 스탯 카드에 평소치와 최대치가 적혀 있다

> 헐크의 스탯 카드
> - 차지하는 공간: **평소치 2** (배너일 때) · **최대치 4**
> - 엔진 출력 몫: **평소치 0.5** · **최대치 1**

평소치는 "평소 이만큼은 꼭 필요하다"이고, 최대치는 "아무리 커져도 여기까지만 허용한다"다.

**실제로는:** 평소치가 **requests**, 최대치가 **limits**다. 공간이 **메모리**, 엔진 출력이 **CPU**다. `requests: { memory: 2Gi, cpu: 500m }`, `limits: { memory: 4Gi, cpu: 1 }`처럼 적는다.

### ② 탑승 배정관은 평소치만 더한다 — 스케줄러

> 탑승 배정관: "퀸젯 1은 탄 멤버들의 **평소치 합계가 8**로 꽉 찼어. 다들 작게 앉아 있어서 텅 비어 보여도 안 돼. 퀸젯 2는 평소치 합계가 4니까, 헐크(평소치 2)가 타도 6이야. 퀸젯 2로."

배정관은 멤버가 **지금 실제로 얼마나 큰지 보지 않는다.** 최대치도 보지 않는다. 스탯 카드의 **평소치 합계**만 본다. 헐크도 배너 크기로 계산된다.

**실제로는:** 배정관이 **스케줄러**, 퀸젯이 **노드**, 퀸젯의 공간 총량이 **allocatable**이다. 스케줄러는 "노드에 이미 있는 파드들의 requests 합계 + 새 파드의 requests ≤ allocatable"인 노드만 고른다. 그래서 **노드 사용률은 낮은데 파드가 Pending**인 일이 생긴다.

### ③ 헐크가 최대치보다 커지면 예고 없이 제압된다 — 메모리 limit

비행 중에 배너가 화가 났다. 헐크로 커진다. **최대치 4 안**이면 괜찮다. 그런데 5만큼 커지는 순간,

> 감시 장치: "공간 최대치 초과. 즉시 제압."

경고도, 마지막 한마디도 없다. 그 자리에서 제압되어 내려진다.

**실제로는:** 메모리 limit을 넘는 순간 커널이 프로세스를 끝낸다. 감시 장치가 커널의 **OOM Killer**다. 쿠버네티스는 **OOMKilled(종료 코드 137)**로 기록하고(2-1), 파드는 재시작 정책에 따라 다시 뜬다. 메모리는 "잠깐 줄여서 버텨"가 안 되는 자원이라 넘는 순간 끝난다.

### ④ 아이언맨이 출력 최대치에 닿으면 느려진다 — CPU limit

아이언맨이 전속력으로 날고 있다. 수트 출력이 **최대치 1**에 닿았다.

> 수트: "출력 제한. 이 이상은 못 올립니다."

수트는 꺼지지 않는다. 떨어지지도 않는다. **그저 더 빨리 날지 못한다.** 경고등도 켜지지 않으니, 밖에서 보면 "왜 이렇게 늦게 오지?"로만 보인다.

**실제로는:** CPU limit에 닿으면 커널이 그 컨테이너를 잠깐씩 멈춰 세운다(**throttling**). 죽지 않으니 에러 로그가 없고, **응답만 느려진다.** 그래서 OOMKilled보다 찾기 어렵다. 출력(CPU)은 나눠 쓸 수 있는 자원이라, 넘는다고 끝내지 않고 붙잡아 둔다.

### ⑤ 퀸젯이 실제로 꽉 차면 평소치보다 커진 멤버부터 옮긴다 — Evicted

최대치는 평소치보다 크게 적을 수 있다. 그래서 평소치 합계는 8 안에 맞췄는데, **여럿이 동시에 최대치까지 커지면** 퀸젯 공간이 실제로 꽉 찬다. 아무도 자기 최대치는 안 넘었는데 말이다.

> 퀸젯 관리인: "공간이 모자란다. **평소치보다 많이 커진 멤버**부터 다른 퀸젯으로 옮겨 태워. 스탯 카드 없이 탄 멤버가 제일 먼저다. 평소치와 최대치가 같은 멤버는 제일 나중이고."

**실제로는:** 노드 메모리가 모자라면 kubelet이 파드를 골라 내보낸다(**Evicted**). 기준은 **requests보다 얼마나 많이 쓰고 있나**다. requests를 아예 안 적은 파드(BestEffort)가 가장 먼저, requests = limits인 파드(Guaranteed)가 가장 나중이다. Deployment 소속이면 다른 노드에 새 파드가 뜬다.

---

## 눈 감고 떠올리기

1. 멤버마다 스탯 카드에 **평소치와 최대치**가 있다 (requests, limits)
2. 탑승 배정관은 **실제 크기가 아니라 평소치 합계**로 퀸젯을 고른다 (스케줄러는 requests 합계만 본다 → 한가해 보여도 Pending)
3. 헐크가 **공간 최대치**를 넘으면 예고 없이 제압된다 (메모리 limit → OOMKilled 137)
4. 아이언맨이 **출력 최대치**에 닿으면 꺼지지 않고 느려진다 (CPU limit → throttling)
5. 여럿이 동시에 커져 퀸젯이 꽉 차면 **평소치보다 많이 커진 멤버부터** 옮긴다 (노드 압박 → Evicted, BestEffort가 먼저)

---

## 자세히 — 실제 이름으로 다시 보기

![requests와 limits, QoS 등급](/assets/img/posts/devops-basics/41-requests-limits.svg){: w="1000" h="520" }
_스케줄러는 위 줄만 보고, 노드는 아래 줄 때문에 압박받는다_

### ① 적는 법

**한 줄:** requests와 limits는 **파드가 아니라 컨테이너마다** 적는다. 파드의 몫은 컨테이너 몫의 합이다.

```yaml
containers:
  - name: api
    image: api-backend:1.4.2
    resources:
      requests:
        cpu: 500m        # 스케줄러가 보는 예약 (0.5코어)
        memory: 1Gi
      limits:
        memory: 1Gi      # 넘으면 OOMKilled
        # cpu limit은 일부러 안 적기도 한다 (아래 ④)
```

| 적은 것 | 쿠버네티스가 하는 일 |
|---|---|
| requests만 | 그만큼 예약한다. 상한은 없다(노드에 남는 만큼 쓴다) |
| limits만 | **requests를 limits와 같은 값으로** 채운다 |
| 둘 다 없음 | 예약 0. 어디든 들어가지만 가장 먼저 밀려난다(BestEffort) |

- 사이드카도 컨테이너다. Istio Envoy나 Vault Agent의 requests도 파드 합계에 더해진다. 그래서 사이드카를 붙이면 같은 노드에 들어가는 파드 수가 줄어든다
- 네임스페이스에 **LimitRange**가 있으면, 안 적은 컨테이너에 기본값이 채워진다. **ResourceQuota**는 네임스페이스 전체의 합계를 막는다

### ② 스케줄러는 requests만 본다

**한 줄:** 스케줄러의 계산은 "requests 합계 ≤ allocatable"뿐이다. limits도 실제 사용량도 보지 않는다.

```bash
kubectl describe node <노드> | grep -A8 "Allocated resources"
#   Resource  Requests      Limits
#   cpu       3800m (95%)   6 (150%)      ← requests가 95%면 새 파드는 못 들어온다
#   memory    6Gi (75%)     10Gi (125%)   ← limits가 100%를 넘었다 = 오버커밋
kubectl top node                             # 이게 실제 사용량. 위 숫자와 다르다
kubectl describe pod <Pending 파드> | tail   # Events: 0/3 nodes are available: Insufficient cpu
```

- `Insufficient cpu`가 보이면 노드가 바쁜 게 아니라 **예약이 꽉 찬 것**이다. 고치는 방법은 셋이다: 이 파드의 requests를 줄이거나, 다른 파드들의 과한 requests를 줄이거나, 노드를 늘린다
- 반대로 requests를 너무 작게 적으면, 한 노드에 파드가 몰려 들어간 뒤 실제로는 자원이 모자라 서로 밀어낸다

### ③ limits를 넘으면 — 메모리와 CPU는 다르게 끝난다

**한 줄:** 메모리는 넘는 순간 끝나고, CPU는 넘지 못하게 붙잡힌다. 자세한 커널 쪽 동작은 2-1편에 있다.

| | 메모리 limit | CPU limit |
|---|---|---|
| 넘으면 | 커널이 프로세스를 끝낸다 | 커널이 잠시 멈춰 세운다 |
| 쿠버네티스에 남는 것 | `Last State: Terminated, Reason: OOMKilled, Exit Code: 137` | 아무것도 안 남는다. 느려질 뿐 |
| 확인하는 곳 | `kubectl describe pod` | 컨테이너의 `/sys/fs/cgroup/cpu.stat`의 `nr_throttled`, 모니터링의 throttling 지표 |

### ④ 그래서 어떻게 적나 — 흔히 쓰는 기준

**한 줄:** 메모리는 requests = limits로 묶고, CPU는 requests를 꼭 적되 limit은 신중히 건다.

| 자원 | 흔한 기준 | 이유 |
|---|---|---|
| 메모리 requests | 평소 사용량 + 여유 | 너무 작으면 노드에 몰려 Evicted 위험이 커진다 |
| 메모리 limits | requests와 **같게** | 메모리는 나눠 쓸 수 없다. 예약보다 크게 열어 두면 오버커밋이 되고, 노드가 모자랄 때 그 파드가 먼저 밀린다 |
| CPU requests | **반드시 적는다** | 스케줄링의 기준이고, 바쁠 때 CPU를 나눠 받는 비율이며, HPA 계산의 분모다(4-2) |
| CPU limits | 필요할 때만 | CPU는 나눠 쓸 수 있는 자원이라, limit이 없으면 노드가 한가할 때 더 쓸 수 있다. limit을 걸면 한가한 노드에서도 throttling이 생긴다. 다만 이웃을 보호하거나 사용량을 예측해야 하면 건다 |

- CPU limit을 걸지 말지는 팀마다 의견이 갈린다. 정답보다 **"걸면 throttling이 생길 수 있다"를 알고 고르는 것**이 중요하다
- 자바 앱이라면 JVM 힙 최대치를 메모리 limit보다 충분히 작게 둔다. 힙 밖 메모리(스레드, 메타스페이스 등)도 limit 안에 들어가야 하기 때문이다(2-1)

### ⑤ QoS 등급과 Evicted

**한 줄:** 노드가 모자랄 때 누구부터 내보낼지는 QoS 등급과 "requests보다 얼마나 더 쓰나"로 정해진다.

| 등급 | 조건 | 노드 압박 때 |
|---|---|---|
| **Guaranteed** | 모든 컨테이너가 CPU·메모리 모두 requests = limits | 가장 나중에 내보낸다 |
| **Burstable** | 하나라도 적었지만 Guaranteed는 아님 | requests보다 많이 쓰고 있으면 먼저 밀린다 |
| **BestEffort** | 아무것도 안 적음 | 가장 먼저 내보낸다 |

```bash
kubectl get pod <파드> -o jsonpath='{.status.qosClass}'      # Guaranteed / Burstable / BestEffort
kubectl get pod -A --field-selector=status.phase=Failed      # Evicted된 파드가 Failed로 남아 있다
kubectl describe pod <Evicted 파드> | grep -i -A2 reason     # The node was low on resource: memory
```

> **헷갈리기 쉬운 것:** **OOMKilled와 Evicted는 다르다.** OOMKilled는 **그 컨테이너가 자기 limit을 넘어서** 커널이 끝낸 것이다. 노드는 여유가 있어도 일어난다. Evicted는 **노드 전체가 모자라서** kubelet이 파드를 내보낸 것이다. 그 파드는 자기 limit을 안 넘었어도 내보내질 수 있다. 앞은 "그 파드의 limit"을, 뒤는 "그 노드의 requests 합계와 실제 사용량"을 봐야 한다.
{: .prompt-warning }

---

> **겪은 일**
>
> - **지금 회사 — 빌드 에이전트는 requests = limits로 묶었다.** 젠킨스를 쿠버네티스 위의 동적 에이전트 구조로 바꿀 때, 에이전트 파드를 2core/8Gi로 잡고 requests와 limits를 같게 두었다. 이유는 둘이었다. 하나, 전체 배포 때 에이전트가 동시에 여러 개 뜨는데, requests보다 limits가 크면 노드가 오버커밋되어 **하필 전체 배포 중에 OOMKilled가 나는** 상황이 다시 생길 수 있었다. 둘, requests = limits(Guaranteed)면 파드 하나가 쓰는 양이 정해지니 **동시에 몇 개까지 띄울 수 있는지를 노드 용량으로 계산할 수 있다.** 같은 이유로 동시 에이전트 수 상한(`containerCap`)도 걸었다. 장면으로 치면 **스탯 카드의 평소치와 최대치를 똑같이 적어, 퀸젯 한 대에 몇 명이 탈 수 있는지 정확히 세어 둔 것**이다.
> - **지금 회사 — requests를 비워 둔 값 파일.** ArgoCD로 옮긴 백엔드의 공통 values 파일에는 `resources.requests.cpu` 칸 자체가 없었다. 처음 전수조사할 때 "나중에 실측해서 채우자"로 남겨 둔 항목이었다. 그 빈칸이 넉 달 뒤 HPA 계산 실패로 드러났다. 그 이야기는 4-2편에서 한다.
{: .prompt-info }

---

## 4-1편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| requests란 | 스탯 카드의 평소치 | 스케줄러가 노드를 고를 때 쓰는 예약. 바쁠 때 CPU를 나눠 받는 비율 |
| limits란 | 스탯 카드의 최대치 | 커널(cgroup)이 지키는 상한 |
| 스케줄러는 무엇을 보나 | 실제 크기가 아니라 평소치 합계 | requests 합계 ≤ allocatable. 그래서 한가해도 Pending |
| 메모리 limit 초과 | 최대치보다 커진 헐크는 예고 없이 제압된다 | OOMKilled, 137 |
| CPU limit 초과 | 출력 최대치에 닿은 수트는 느려진다 | throttling, 느려질 뿐 |
| 노드 전체 부족 | 평소치보다 많이 커진 멤버부터 옮긴다 | Evicted. BestEffort → Burstable → Guaranteed 순 |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 다섯 줄을 말해 보라</summary>

스탯 카드에 평소치와 최대치가 있다(requests, limits) → 배정관은 평소치 합계로 퀸젯을 고른다(스케줄러, 한가해도 Pending) → 헐크가 공간 최대치를 넘으면 제압된다(OOMKilled 137) → 아이언맨이 출력 최대치에 닿으면 느려진다(throttling) → 퀸젯이 실제로 꽉 차면 평소치보다 커진 멤버부터 옮긴다(Evicted).

</details>

<details markdown="1">
<summary>2. 노드 CPU 사용률은 20%인데 새 파드가 Pending이다. 왜?</summary>

스케줄러는 실제 사용량이 아니라 requests 합계를 본다. 노드에 있는 파드들의 CPU requests 합계가 allocatable에 거의 닿아 있으면, 실제로는 한가해도 새 파드의 예약이 들어갈 자리가 없다. `kubectl describe node`의 Allocated resources와 파드 Events의 `Insufficient cpu`로 확인한다.

</details>

<details markdown="1">
<summary>3. OOMKilled와 Evicted의 차이는?</summary>

OOMKilled는 그 컨테이너가 자기 메모리 limit을 넘어 커널이 끝낸 것이고, 노드에 여유가 있어도 일어난다. Evicted는 노드 전체 자원이 모자라 kubelet이 파드를 내보낸 것이고, 그 파드가 자기 limit을 안 넘었어도 일어날 수 있다. 내보낼 순서는 requests보다 많이 쓰는 파드, BestEffort가 먼저다.

</details>

<details markdown="1">
<summary>4. 메모리는 requests = limits로 두라고들 하는 이유는?</summary>

메모리는 CPU처럼 잠시 멈춰 나눠 쓸 수 없다. limits를 requests보다 크게 열어 두면 노드가 오버커밋되고, 다들 상한까지 쓰는 순간 노드가 모자라 Evicted가 일어난다. 같게 두면 쓰는 양이 예측되고, 노드에 몇 개가 들어갈지 계산할 수 있다.

</details>

<details markdown="1">
<summary>5. CPU limit을 걸면 생길 수 있는 일은?</summary>

노드가 한가해도 그 컨테이너는 limit 이상 쓰지 못하고 throttling된다. 죽지 않으니 에러는 없고 응답만 느려진다. 그래서 CPU는 requests를 반드시 적고, limit은 이웃 보호나 예측 가능성이 필요할 때 신중히 건다.

</details>

**다음 편:** (4-2) 늘리고 지키기 — HPA는 requests 대비 사용률로 계산한다
