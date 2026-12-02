---
title: "DevOps 기본기 다시 쓰기 (2-4) 컨테이너가 끝날 때 — SIGTERM을 누가 받느냐가 무중단을 가른다"
date: 2026-11-30 09:40:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

배포 중에 **요청이 간헐적으로 끊기는 이유**를 장면으로 떠올리고, 막는 방법을 설명할 수 있게 된다. 핵심은 세 가지다. 종료 신호(SIGTERM)는 **PID 1만** 받는다는 것, 앱이 그 신호를 받고 **스스로 정리**해야 한다는 것, 그리고 **새 요청 차단이 퍼지는 데 시차**가 있어 preStop으로 기다려 줘야 한다는 것이다.

**앞 편 복습 한 줄:** 컨테이너는 격리된 프로세스이고(2-1), 봉인된 짐 층 위에 메모지 한 장을 얹고 돈다(2-2). 그 짐은 바뀐 층부터 다시 꾸리고, 봉인 번호로 찾는다(2-3). 이번 편은 그 컨테이너가 **떠나는 순간**의 이야기다.

---

## 먼저 알아 둘 것

### 왜 "끝나는 순간"이 중요한가

쿠버네티스에서 파드는 수시로 끝난다. 배포할 때 옛 파드가 끝나고, 노드를 정리할 때 옮겨지고, 오토스케일러가 줄일 때 사라진다. 그때마다 그 파드가 **처리 중이던 요청**이 있다.

- 그냥 뚝 끊으면 사용자는 에러를 받는다
- "새 요청은 그만 받고, 받던 건 끝낸 다음 나가기"를 해야 사용자가 모른다

이걸 **graceful shutdown(우아한 종료)**이라고 한다.

### 단어 다섯 개

| 단어 | 쉽게 말하면 |
|---|---|
| **시그널** | 운영체제가 프로세스에게 보내는 짧은 통보. 번호가 붙어 있다 |
| **SIGTERM (15)** | "정리하고 끝내 줘"라는 **부탁**. 프로세스가 받아서 정리할 수 있다 |
| **SIGKILL (9)** | "지금 끝"이라는 **강제 종료**. 프로세스가 막을 수도, 정리할 수도 없다 |
| **PID 1** | 컨테이너 안에서 1번 프로세스. 컨테이너를 띄울 때 실행한 바로 그 프로세스다 |
| **graceful shutdown** | 새 요청을 멈추고, 받던 요청을 끝낸 뒤 스스로 종료하는 것 |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **terminationGracePeriodSeconds** | SIGTERM부터 SIGKILL까지 기다려 주는 시간. 기본 30초 |
| **preStop 훅** | 쿠버네티스가 SIGTERM을 보내기 **전에** 컨테이너에서 실행하는 명령 |
| **셸 형식 / exec 형식** | `CMD java -jar app.jar`(셸이 대신 실행) vs `CMD ["java", "-jar", "app.jar"]`(바로 실행) |
| **tini / dumb-init** | PID 1 자리에 앉아 시그널을 앱에게 넘겨주고 좀비 프로세스를 치워 주는 작은 init 프로그램 |
| **종료 코드 143 / 137** | 128 + 시그널 번호. 143은 SIGTERM으로, 137은 SIGKILL(또는 OOM)로 끝났다는 뜻 |

---

## 한 줄

> **파드를 끝낼 때 쿠버네티스는 새 요청 끊기와 프로세스 정리를 동시에 시작한다. SIGTERM은 PID 1만 받으므로 앱이 PID 1이어야 하고, 새 요청 차단이 퍼질 때까지 preStop으로 잠시 기다려야 요청이 끊기지 않는다.**
{: .prompt-tip }

---

## 장면 — 리븐델을 떠날 때

![리븐델을 떠날 때](/assets/img/posts/devops-basics/24-leaving-rivendell.svg){: w="1000" h="720" }
_위는 방 대표가 누구냐에 따라 갈리는 두 방, 아래는 안내 데스크의 시차다. 보라색 글씨가 실제 이름이다_

원정대가 떠날 날이 왔다. 2-1편의 집사가 방마다 돌며 알린다.

> 집사: "방을 비워 주세요. **30초** 드릴게요. 하던 일은 마무리하세요."
>
> 경비: "30초 지나도 안 나가면 끌어냅니다."

### ① 통보는 방 대표에게만 간다 — PID 1

집사는 방 안의 모두에게 말하지 않는다. **문 가까이 있는 방 대표(1번)**에게만 말한다. 대표가 안쪽 사람들에게 전해 주리라 믿기 때문이다.

**실제로는:** 쿠버네티스(정확히는 컨테이너 런타임)는 SIGTERM을 **컨테이너의 PID 1에게만** 보낸다. 30초는 **terminationGracePeriodSeconds**, 경비가 끌어내는 건 **SIGKILL**이다.

### ② 대표가 통역사인 방 — 셸 형식

어떤 방은 대표가 **통역사**다. 프로도는 안쪽에서 일하고, 문 앞에는 통역사가 앉아 있다.

> 통역사: "…" (전하지 않는다)
>
> 프로도: (아무것도 모른 채 계속 일한다)

30초 뒤 경비가 들어와 **둘 다 끌어낸다.** 프로도는 받던 짐을 내려놓지도 못했다.

**실제로는:** Dockerfile에 `CMD java -jar app.jar`처럼 **셸 형식**으로 쓰면 `/bin/sh -c "java -jar app.jar"`가 실행되어 **sh가 PID 1**, 자바가 그 자식이 된다. 셸에 따라 SIGTERM을 자식에게 넘겨주지 않는 경우가 많다. 결국 30초 뒤 SIGKILL로 끝나고(**종료 코드 137**), 처리 중이던 요청은 끊긴다. `entrypoint.sh`로 띄우면서 마지막 줄을 `java ...`로 끝낸 경우도 같다.

### ③ 프로도가 직접 대표인 방 — exec 형식

다른 방은 **프로도 자신이 대표**다.

> 프로도: "알겠어요. **받던 짐만 마저 받고, 새 손님은 안 받고,** 정리하고 나갈게요."

30초 안에 스스로 정리하고 나간다.

**실제로는:** `ENTRYPOINT ["java", "-jar", "app.jar"]`처럼 **exec 형식**으로 쓰면 자바가 바로 **PID 1**이 되어 SIGTERM을 직접 받는다. 앱이 SIGTERM을 받으면 새 요청을 멈추고 받던 요청을 끝낸 뒤 종료한다(**graceful shutdown**). 종료 코드는 0 또는 143이다.

### ④ 그런데 안내 데스크는 아직 모른다 — preStop

1-3편의 **안내 데스크**를 떠올리자. 집사가 "호빗 방은 비운다"고 안내 데스크에도 알렸다. 그런데 안내 데스크가 여러 곳이고, **소식이 모두에게 닿기까지 시간이 걸린다.** 그사이에도 어떤 데스크는 여전히 손님을 호빗 방으로 보낸다.

> 안내 데스크: "호빗 방으로 가세요." (소식이 아직 안 왔다)

호빗 방이 통보를 받자마자 문을 닫으면, 뒤늦게 온 손님은 **문전박대**를 당한다. 그래서 호빗 방은 이렇게 한다.

> 프로도: (문 앞에 "곧 닫습니다"를 걸고) "몇 초만 더 손님을 받자. 그사이 안내 데스크들에 소식이 다 닿을 거야. 그다음에 정리하자."

**실제로는:** 파드 삭제가 결정되면 **EndpointSlice에서 빠지는 일**과 **프로세스를 끝내는 일**이 동시에 시작된다. 그런데 EndpointSlice 변경이 모든 노드의 kube-proxy와 모든 Envoy에 반영되기까지 시차가 있다. 이 틈에 SIGTERM을 받은 앱이 먼저 문을 닫으면 **502나 연결 끊김**이 난다. 그래서 **preStop 훅에서 몇 초 sleep**해 반영 시간을 벌고, 그다음에 SIGTERM이 가게 한다.

---

## 눈 감고 떠올리기

1. 집사가 "**30초** 줄 테니 비워 달라"고 알리고, 지나면 경비가 끌어낸다 (SIGTERM, grace period, SIGKILL)
2. 통보는 **방 대표(1번)**에게만 간다 (PID 1)
3. 대표가 **통역사**면 프로도는 모른 채 끌려 나간다 (셸 형식 → sh가 PID 1 → 137)
4. **프로도가 직접 대표**면 받던 짐만 마저 받고 스스로 나간다 (exec 형식 → graceful shutdown)
5. 안내 데스크에 소식이 닿기 전이니 **"곧 닫습니다"를 걸고 몇 초 기다린다** (EndpointSlice 반영 시차 → preStop sleep)

---

## 자세히 — 실제 이름으로 다시 보기

![파드가 끝나는 순서](/assets/img/posts/devops-basics/24-termination-timeline.svg){: w="1000" h="480" }
_위 줄과 아래 줄은 동시에 출발한다_

### ① 파드가 끝나는 순서

**한 줄:** 삭제가 결정되면 "새 요청 끊기"와 "프로세스 정리"가 **동시에** 출발하고, grace period가 끝나면 남은 프로세스는 SIGKILL로 끝난다.

| 순서 | 새 요청 끊기 (컨트롤 플레인 쪽) | 프로세스 정리 (kubelet 쪽) |
|---|---|---|
| 0초 | 파드가 Terminating이 된다 | 파드가 Terminating이 된다 |
| 곧바로 | EndpointSlice에서 이 파드를 뺀다 | preStop 훅이 있으면 실행한다 |
| 수백 ms ~ 몇 초 | 각 노드 kube-proxy, 각 Envoy에 반영된다. **이 사이엔 아직 요청이 올 수 있다** | preStop이 끝나면 PID 1에 SIGTERM |
| 그 뒤 | 새 요청이 더 이상 오지 않는다 | 앱이 받던 요청을 끝내고 종료 |
| grace period 끝 (기본 30초) | — | 아직 살아 있으면 SIGKILL |

- **grace period는 preStop을 포함한 전체 시간이다.** preStop에서 10초를 쓰면 앱이 정리할 시간은 20초만 남는다
- 앱 쪽 정리 시간 설정(예: Spring Boot의 `spring.lifecycle.timeout-per-shutdown-phase`, 기본 30초)이 grace period에서 preStop을 뺀 시간보다 길면, 정리 도중에 SIGKILL을 맞는다. **세 값의 합을 맞춰야 한다**

```yaml
spec:
  terminationGracePeriodSeconds: 40     # preStop 5초 + 앱 정리 30초 + 여유
  containers:
    - name: api-backend
      lifecycle:
        preStop:
          exec:
            command: ["sh", "-c", "sleep 5"]   # 이미지에 sh와 sleep이 있어야 한다
          # 쿠버네티스 1.30 이상이면 명령 없이 sleep: { seconds: 5 } 도 쓸 수 있다
```

> **헷갈리기 쉬운 것:** "EndpointSlice에서 빠지는 것과 SIGTERM이 동시에 일어나니 요청은 안 끊긴다"가 아니다. 둘은 동시에 **출발**할 뿐, EndpointSlice 변경이 모든 노드와 프록시에 **도착**하는 데는 시간이 걸린다. preStop sleep은 그 도착을 기다려 주는 장치다.
{: .prompt-warning }

### ② PID 1은 특별하다

**한 줄:** PID 1은 SIGTERM을 받는 **유일한** 프로세스이고, 직접 처리기를 달지 않으면 **SIGTERM을 무시한다.**

| PID 1의 특징 | 뜻 | 그래서 |
|---|---|---|
| 시그널을 받는 자리 | 런타임은 SIGTERM을 PID 1에게만 보낸다 | 앱이 PID 1이어야 직접 받는다 |
| 기본 동작이 없다 | 보통 프로세스는 처리기가 없으면 SIGTERM에 그냥 끝나지만, PID 1은 처리기가 없으면 **무시된다** | 처리기가 없는 앱이 PID 1이면 30초를 다 채우고 SIGKILL을 맞는다 |
| 좀비를 치워야 한다 | 고아가 된 자식 프로세스의 뒷정리를 PID 1이 맡는다 | 자식을 많이 띄우는 앱은 좀비가 쌓일 수 있다 |

| 쓰는 방식 | PID 1 | SIGTERM이 앱에 가나 |
|---|---|---|
| `CMD java -jar app.jar` (셸 형식) | `/bin/sh` | 셸에 따라 **안 갈 수 있다** |
| `CMD ["java", "-jar", "app.jar"]` (exec 형식) | `java` | 간다 |
| `entrypoint.sh` 마지막 줄 `java -jar app.jar` | `bash`/`sh` | **안 갈 수 있다** |
| `entrypoint.sh` 마지막 줄 `exec java -jar app.jar` | `java` (셸 자리를 이어받는다) | 간다 |
| `ENTRYPOINT ["tini", "--", "java", ...]` | `tini` | tini가 넘겨준다. 좀비도 치운다 |

- JVM은 SIGTERM 처리기를 스스로 달아 두므로, **자바가 PID 1이기만 하면** 종료 절차가 시작된다
- Node.js처럼 처리기를 직접 달아야 하는 런타임은, PID 1일 때 `process.on('SIGTERM', ...)`이 없으면 신호를 무시한다

```bash
kubectl exec <파드> -c <컨테이너> -- cat /proc/1/cmdline | tr '\0' ' '   # PID 1이 누구인가
kubectl describe pod <파드> | grep -A3 "Last State"                     # Exit Code 143(정상 종료 요청) / 137(강제)
```

### ③ 앱이 해야 하는 일 — graceful shutdown

**한 줄:** SIGTERM을 받은 앱은 **새 요청을 멈추고, 받던 요청을 끝내고, 연결을 정리한 뒤** 스스로 종료해야 한다.

| 단계 | 하는 일 | Spring Boot 예 |
|---|---|---|
| 새 요청 멈추기 | 들어오는 연결을 더 받지 않는다 | `server.shutdown=graceful` (버전에 따라 기본값이 다르니 확인) |
| 받던 요청 끝내기 | 처리 중인 요청이 끝날 때까지 기다린다 | `spring.lifecycle.timeout-per-shutdown-phase` |
| 자원 정리 | DB 커넥션 풀, 메시지 컨슈머를 닫는다 | 스프링이 빈을 종료하며 처리 |
| 스스로 종료 | 종료 코드 0 또는 143 | — |

### ④ 사이드카가 있으면 하나 더

**한 줄:** 같은 파드의 사이드카(Envoy 등)도 **같은 때** SIGTERM을 받는다. 사이드카가 앱보다 먼저 끝나면 앱의 마지막 바깥 요청이 실패할 수 있다.

- 앱이 종료 중에 DB나 다른 서비스로 보내는 요청도 Envoy를 지난다. Envoy가 먼저 내려가면 그 요청이 실패한다
- Istio는 사이드카가 연결이 다 끝날 때까지 기다리게 하는 설정과, 쿠버네티스의 네이티브 사이드카(init 컨테이너에 `restartPolicy: Always`) 방식을 지원한다. 메시 쪽 이야기는 3-3편에서 이어 간다

---

> **겪은 일**
>
> - **지금 회사 — 롤링 업데이트 글을 다시 읽으며.** [롤링 업데이트 글](/posts/aidt-lms-rolling-update/)에서 옛 파드가 끝날 때 "EndpointSlice에서 즉시 제거되고, 프로세스는 grace period 동안 남아 받던 요청을 마저 처리한다"고 정리했다. 방향은 맞다. 다만 이번에 보니 "즉시 제거"는 **출발**이 즉시라는 뜻이고, 그 변경이 각 노드와 Envoy에 **도착**하기까지는 시차가 있다. 장면으로 치면 **안내 데스크에 소식이 닿기 전에 방이 문을 닫는 틈**이다. 그래서 차트를 볼 때 함께 확인할 것은 세 가지다. preStop이 있는지, PID 1이 누구인지, 앱의 종료 대기 시간과 grace period가 맞는지.
{: .prompt-info }

---

## 2-4편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| SIGTERM vs SIGKILL | 정리 부탁 vs 경비가 끌어냄 | SIGTERM은 받아서 정리할 수 있고, SIGKILL은 막을 수 없다 |
| 파드 종료 순서 | 통보 → 30초 → 끌어냄 | (preStop) → SIGTERM → grace period(기본 30초) → SIGKILL |
| PID 1이 왜 중요한가 | 통보는 방 대표에게만 | SIGTERM은 PID 1만 받는다. 처리기가 없으면 무시된다 |
| 셸 형식의 문제 | 대표가 통역사 | sh가 PID 1이 되어 앱에 신호가 안 갈 수 있다 → exec 형식, `exec`, tini |
| 배포 중 간헐적 502 | 안내 데스크가 아직 모름 | EndpointSlice 반영 시차 → preStop sleep, 앱 graceful shutdown |
| 종료 코드 | — | 143 = SIGTERM으로 종료, 137 = SIGKILL(또는 OOM) |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 다섯 줄을 말해 보라</summary>

30초 줄 테니 비워 달라, 지나면 끌어낸다(SIGTERM, grace period, SIGKILL) → 통보는 방 대표에게만(PID 1) → 대표가 통역사면 프로도는 모른 채 끌려 나간다(셸 형식, 137) → 프로도가 대표면 스스로 정리하고 나간다(exec 형식, graceful) → 안내 데스크에 소식이 닿을 때까지 "곧 닫습니다"를 걸고 기다린다(preStop sleep).

</details>

<details markdown="1">
<summary>2. 파드가 삭제될 때 일어나는 일을 순서대로</summary>

Terminating이 되면 EndpointSlice에서 빠지는 일과 kubelet의 종료 절차가 동시에 시작된다. kubelet은 preStop을 실행하고, 끝나면 PID 1에 SIGTERM을 보낸다. grace period(기본 30초, preStop 포함) 안에 끝나지 않으면 SIGKILL을 보낸다.

</details>

<details markdown="1">
<summary>3. 배포할 때마다 몇 건씩 502가 난다. 원인 후보와 대책은?</summary>

EndpointSlice 변경이 각 노드 kube-proxy와 Envoy에 퍼지기 전에 옛 파드가 문을 닫는 경우. preStop에서 몇 초 sleep하고, 앱이 SIGTERM에 graceful shutdown하도록 하고, PID 1이 앱인지 확인한다.

</details>

<details markdown="1">
<summary>4. 파드가 매번 종료할 때 30초를 꽉 채우고 137로 끝난다. 왜?</summary>

SIGTERM이 앱에 닿지 않거나 무시되고 있다. 셸 형식이라 sh가 PID 1이거나, 처리기가 없는 앱이 PID 1인 경우다. exec 형식으로 바꾸거나 스크립트 마지막에 exec를 쓰거나 tini를 쓴다.

</details>

<details markdown="1">
<summary>5. preStop sleep을 20초로 늘렸더니 정리 도중에 강제 종료된다. 왜?</summary>

grace period는 preStop을 포함한 전체 시간이라, 앱이 정리할 시간이 줄었다. grace period를 preStop + 앱 종료 대기 시간 + 여유로 늘린다.

</details>

**다음 시리즈:** (3-1) Service는 규칙이다 — ClusterIP는 장치가 아니라 노드마다 깔린 규칙이다
