---
title: "DevOps 기본기 다시 쓰기 (3-1) Service는 규칙이다 — ClusterIP는 장치가 아니라 노드마다 깔린 규칙이다"
date: 2026-12-06 09:00:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
---

## 이 편에서 얻을 것

쿠버네티스의 **Service**가 무엇인지 장면 하나로 떠올릴 수 있게 된다. 핵심은 하나다. **ClusterIP는 어딘가에 붙어 있는 진짜 주소가 아니라, 노드마다 깔린 "이 번호로 오면 저리로 돌려라"라는 규칙**이다. 이걸 알면 "왜 ClusterIP로 ping이 안 되나요"와 "Service 종류의 차이는요"에 답할 수 있다.

이번 시리즈(3-1 ~ 3-3)의 장면은 **어벤져스**다. "어벤져스"는 사람이 아니라 **팀 이름**이고, 멤버는 은퇴하고 새로 합류해도 팀 이름은 그대로다. Service가 딱 그렇다.

**앞 시리즈 복습 한 줄:** 컨테이너는 격리된 프로세스이고, 파드 안의 컨테이너들은 IP 하나를 같이 쓴다(2-1).

---

## 먼저 알아 둘 것

### 왜 Service가 필요한가

파드는 **수시로 바뀐다.** 배포하면 새 파드가 뜨고 옛 파드가 사라진다. 노드가 바뀌면 옮겨 간다. 그때마다 **파드 IP가 바뀐다.**

그래서 "백엔드를 부르려면 10.244.1.5로 가라"라고 적어 둘 수 없다. 내일은 그 주소에 아무도 없다. 필요한 건 **파드가 바뀌어도 그대로인 이름과 주소**다. 그게 **Service**다.

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **Service** | 같은 일을 하는 파드 묶음에 붙인 **고정된 이름과 주소** |
| **ClusterIP** | Service에 붙는 **가상 IP**. 클러스터 안에서만 쓴다 |
| **kube-proxy** | 노드마다 하나씩 떠서, "ClusterIP로 오면 파드로 돌려라"라는 **규칙을 노드에 까는** 프로그램 |
| **CoreDNS** | 클러스터 안의 DNS. Service **이름을 ClusterIP로** 바꿔 준다 (1-1편의 DNS와 같은 일) |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **selector** | Service가 "어떤 라벨이 붙은 파드를 묶을지" 적는 칸 |
| **EndpointSlice** | Service에 묶인 파드들의 실제 IP 명단. 파드가 바뀌면 컨트롤러가 고친다 |
| **iptables / IPVS** | 리눅스 커널에 패킷 전달 규칙을 거는 방식. kube-proxy가 둘 중 하나로 규칙을 깐다 |
| **port / targetPort** | Service가 받는 포트 / 파드가 실제로 듣는 포트 |

---

## 한 줄

> **Service는 바뀌는 파드들에 붙인 고정 이름과 주소다. 그 주소(ClusterIP)는 어딘가에 붙은 장치가 아니라 노드마다 kube-proxy가 깔아 둔 "이 번호로 오면 저 파드들 중 하나로" 규칙이고, 이름은 CoreDNS가 주소로 바꿔 준다.**
{: .prompt-tip }

---

## 장면 — "어벤져스 불러 주세요"

![어벤져스 출동 요청](/assets/img/posts/devops-basics/31-avengers-call.svg){: w="1000" h="520" }
_팀 이름 하나, 그 뒤에 바뀌는 멤버들. 보라색 글씨가 실제 이름이다_

도시에 사고가 났다. 시민은 멤버 누구의 연락처도 모른다. 아는 건 **"어벤져스"라는 팀 이름**뿐이다.

### ① 팀 이름으로 출동 번호를 찾는다 — CoreDNS

> 시민: "어벤져스는 어떻게 부르죠?"
>
> 안내: "어벤져스 출동 요청 번호는 **10.96.0.20:8080**입니다."

시민은 멤버 연락처를 하나도 몰라도 된다. **팀 이름**만 알면 **출동 번호**를 받을 수 있다.

**실제로는:** 어벤져스가 **Service**, 출동 번호가 **ClusterIP**, 이름을 번호로 바꿔 주는 안내가 **CoreDNS**다.

### ② 출동 번호의 주인은 없다 — ClusterIP

"어벤져스"는 **사람이 아니라 팀 이름**이다. 그래서 출동 번호로 걸어도 **그 번호를 직접 받는 개인은 없다.** 출동 번호는 "이 번호로 요청이 오면 멤버 중 누군가를 보내라"는 **약속**일 뿐이다.

**실제로는:** ClusterIP는 노드에도 파드에도 붙어 있지 않은 **가상 IP**다. `ip addr`로 찾아봐도 나오지 않는다.

### ③ 요청자 근처 지부가 멤버에게 이어 준다 — kube-proxy

시민의 요청은 먼저 **가장 가까운 S.H.I.E.L.D. 지부**에 닿는다.

> 지부: "어벤져스 출동 요청이군요. **출동 명단**을 보니 지금 가능한 멤버는 A와 B네요. B에게 연결합니다."

본부를 거치지 않는다. **요청한 쪽 근처 지부**가 그 자리에서 멤버에게 이어 준다. 모든 지부가 같은 출동 명단을 갖고 있어서, 누가 어디서 요청하든 똑같이 처리한다.

**실제로는:** 지부가 **kube-proxy**다. 노드마다 하나씩 떠서 iptables·IPVS 규칙을 깔아 두고, **요청을 보낸 파드가 있는 노드**에서 ClusterIP를 실제 파드 IP로 바꾼다.

### ④ 멤버가 출동한다 — 파드

> 멤버 B: "출동합니다."

시민은 B의 연락처를 끝까지 모른다. 출동 번호로 요청했을 뿐이다.

**실제로는:** 멤버가 **파드**, 멤버 연락처가 **파드 IP**다.

### ⑤ 팀 이름에게 안부 인사는 못 한다 — ping이 안 되는 이유

> 시민: (출동 번호로) "어벤져스, 잘 지내?"
>
> (아무 답이 없다)

지부는 **출동 요청**만 멤버에게 이어 준다. 안부 인사는 출동 요청이 아니니 이어 줄 멤버가 없고, 팀 이름은 사람이 아니니 대답할 사람도 없다. 하지만 출동 요청으로 걸면 바로 누군가 온다.

**실제로는:** kube-proxy 규칙은 **IP + 프로토콜 + 포트**로 걸린다. ping(ICMP)은 포트가 없는 통신이라 규칙에 걸리지 않는다. 그래서 **ClusterIP에 `ping`은 안 되고 `curl IP:포트`는 된다.** ping이 안 된다고 Service가 죽은 게 아니다.

### ⑥ 멤버가 바뀌어도 어벤져스는 그대로 — EndpointSlice

멤버 C가 은퇴하고 새 멤버 D가 합류했다. 시민은 아무것도 바꿀 필요가 없다. **출동 명단**만 바뀌고, 모든 지부가 새 명단대로 이어 준다.

**실제로는:** 출동 명단이 **EndpointSlice**다. Service의 selector에 맞는 파드 중 **Ready인 파드**의 IP가 올라간다. 파드가 바뀌면 명단이 바뀌고, 모든 노드의 kube-proxy가 그걸 보고 규칙을 고친다. 이 흐름은 [배포 흐름 시리즈 3편](/posts/k8s-deploy-flow-3-ready-traffic/)에 자세히 있다.

---

## 눈 감고 떠올리기

1. **팀 이름**을 말하면 안내가 **출동 번호**를 알려 준다 (Service 이름 → CoreDNS → ClusterIP)
2. "어벤져스"는 사람이 아니라 팀 이름이라 **출동 번호의 주인은 없다** (ClusterIP는 가상 IP)
3. **요청자 근처 지부**가 출동 명단을 보고 **가능한 멤버에게 이어 준다** (보낸 파드가 있는 노드의 kube-proxy)
4. 팀 이름에게 **안부 인사는 답이 없고, 출동 요청은 누군가 온다** (ping ✗, curl IP:포트 ✓)
5. 멤버가 바뀌어도 **출동 명단만 바뀌고 어벤져스는 그대로**다 (EndpointSlice)

---

## 자세히 — 실제 이름으로 다시 보기

![Service 종류](/assets/img/posts/devops-basics/31-service-types.svg){: w="1000" h="520" }
_LoadBalancer는 NodePort를, NodePort는 ClusterIP를 품는다_

### ① Service가 파드를 묶는 법

**한 줄:** Service는 **라벨(selector)**로 파드를 묶고, 묶인 파드 중 Ready인 것들의 IP가 EndpointSlice에 올라간다.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-backend
  namespace: app
spec:
  selector:
    app: api-backend        # 이 라벨이 붙은 파드를 묶는다
  ports:
    - port: 8080            # Service가 받는 포트 (대표 번호의 창구)
      targetPort: 8080      # 파드가 실제로 듣는 포트
```

- selector 라벨이 한 글자라도 다르면 묶이는 파드가 없다. 그러면 EndpointSlice가 비고, 요청은 갈 곳이 없다
- `kubectl get endpointslice -l kubernetes.io/service-name=api-backend -n app`으로 명단을 직접 볼 수 있다. **명단이 비어 있으면 Service 문제가 아니라 라벨이나 readiness 문제다**

### ② kube-proxy — 규칙을 까는 방식

**한 줄:** kube-proxy는 요청을 직접 나르지 않는다. **커널에 규칙만 깔고**, 실제 전달은 커널이 한다.

| 방식 | 하는 일 | 특징 |
|---|---|---|
| **iptables** (기본) | ClusterIP:포트로 가는 패킷의 목적지를 파드 IP 중 하나로 바꾸는 규칙(DNAT) | 파드를 무작위로 고른다. Service가 아주 많으면 규칙이 길어진다 |
| **IPVS** | 커널의 L4 로드밸런서 기능을 쓴다 | 규칙이 많아도 빠르다. 라운드 로빈·최소 연결 등 분산 방식을 고를 수 있다 |

- 이름은 "proxy"지만, 요즘 방식에서는 **패킷이 kube-proxy 프로세스를 지나가지 않는다.** 그래서 kube-proxy가 잠깐 멈춰도 이미 깔린 규칙으로는 통신이 된다. 다만 파드가 바뀐 걸 규칙에 반영하지 못한다
- Istio 사이드카가 있는 파드에서는 이 규칙보다 **사이드카(Envoy)가 먼저** 요청을 가로채 파드를 고른다(3-3편)

```bash
kubectl get svc api-backend -n app                    # ClusterIP와 포트
kubectl get endpointslice -n app -l kubernetes.io/service-name=api-backend   # 명단
# (노드에서) iptables 방식이면 규칙을 직접 볼 수 있다
sudo iptables -t nat -L KUBE-SERVICES -n | grep 10.96.0.20
```

### ③ CoreDNS — 이름을 번호로

**한 줄:** Service를 만들면 `서비스.네임스페이스.svc.cluster.local`이라는 이름이 생기고, CoreDNS가 그 이름을 ClusterIP로 바꿔 준다.

| 부르는 곳 | 써도 되는 이름 | 이유 |
|---|---|---|
| 같은 네임스페이스 | `api-backend` | 파드의 `/etc/resolv.conf`에 자기 네임스페이스 검색 도메인이 들어 있다 |
| 다른 네임스페이스 | `api-backend.app` | 네임스페이스까지 적어야 찾는다 |
| 어디서든 정확히 | `api-backend.app.svc.cluster.local` | 전체 이름 |

```bash
kubectl run -it --rm dns --image=busybox -- nslookup api-backend.app.svc.cluster.local
kubectl exec <파드> -- cat /etc/resolv.conf          # search 줄에 검색 도메인이 보인다
```

### ④ Service 종류

**한 줄:** 기본은 ClusterIP이고, 밖에서 부르려면 한 겹씩 덧씌운다.

| 종류 | 무엇을 주나 | 어디서 부르나 | 언제 |
|---|---|---|---|
| **ClusterIP** (기본) | 가상 IP 하나 | 클러스터 안 | 파드끼리. 대부분의 Service |
| **NodePort** | ClusterIP + 모든 노드의 같은 포트(30000~32767) | 노드IP:포트 | 밖에서 간단히 열 때, 클라우드 LB의 뒷단 |
| **LoadBalancer** | NodePort + 클라우드 로드밸런서 | LB 주소 | 밖에 공개할 때 |
| **ExternalName** | DNS 별칭(CNAME)만. 규칙도 IP도 없다 | 클러스터 안 | 클러스터 밖 주소를 안에서 이름으로 부를 때 |
| **Headless** (`clusterIP: None`) | 가상 IP 없음. DNS가 파드 IP를 바로 준다 | 클러스터 안 | 3-2편 |

- HTTP 경로나 도메인으로 나누려면 Service가 아니라 **Ingress·Gateway**(1-3편의 L7 안내원)를 쓴다. 그 뒤에서 다시 ClusterIP Service로 간다

> **헷갈리기 쉬운 것:** ClusterIP는 노드에도, 파드에도 붙어 있지 않다. `ip addr`로 찾아봐도 나오지 않는다. 노드의 커널 규칙 안에만 있는 번호다. 그래서 **ping은 안 되는데 curl은 되는** 일이 정상이다.
{: .prompt-warning }

---

> **겪은 일**
>
> - **지금 회사 — nginx가 백엔드를 부르는 이름.** 웹서버(nginx) 설정에서 API 요청을 `api-backend.app.svc` 같은 Service 이름으로 넘긴다. 파드 IP는 배포할 때마다 바뀌어도 이 설정은 그대로 둔다. 지금 보면 **팀 이름(어벤져스)만 부르면 되고, 멤버가 바뀌어도 상관없는 구조**였다.
> - **지금 회사 — Ingress를 `istio-system`으로 옮긴 이유.** 메시를 붙이기 전에는 Ingress가 `app` 네임스페이스에 있으면서, 같은 네임스페이스의 web-nginx Service를 바로 가리켰다. Istio를 붙이자 밖에서 오는 요청은 **먼저 ingressgateway를 거쳐야** 했는데, 그 Service는 `istio-system`에 있다. 그런데 Ingress가 Service를 가리키는 칸에는 **이름과 포트만 있고 네임스페이스를 적는 자리가 없다.** 그래서 Ingress는 **자기와 같은 네임스페이스의 Service만** 가리킬 수 있다. 결국 Ingress를 `istio-system`으로 옮겨 게이트웨이 Service를 가리키게 했고, 거기서부터 `app`의 web-nginx까지는 Istio의 Gateway·VirtualService가 이어 준다. 장면으로 치면 **안내판(Ingress)은 자기 지부(네임스페이스) 안의 팀만 가리킬 수 있어서, 정문(게이트웨이)이 있는 지부로 안내판을 옮겨 단 것**이다.
>
>   ```yaml
>   # Ingress가 Service를 가리키는 칸 — namespace를 적는 자리가 없다
>   backend:
>     service:
>       name: istio-ingressgateway   # 같은 네임스페이스(istio-system)의 Service만 된다
>       port:
>         number: 80
>   ```
{: .prompt-info }

---

## 3-1편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| Service가 왜 필요한가 | 멤버는 바뀌고 연락처도 다르다 | 파드 IP는 바뀌므로 고정된 이름과 주소가 필요하다 |
| ClusterIP의 정체 | 주인이 없는 출동 번호 | 노드마다 kube-proxy가 깐 iptables·IPVS 규칙 속의 가상 IP |
| ClusterIP에 ping이 안 되는 이유 | 팀 이름에게 안부 인사는 답이 없다 | 규칙은 IP + 프로토콜 + 포트. ICMP는 포트가 없다 |
| 이름으로 부르기 | 팀 이름으로 출동 번호 묻기 | CoreDNS: 서비스.네임스페이스.svc.cluster.local → ClusterIP |
| 파드가 바뀌면 | 출동 명단만 바뀐다 | EndpointSlice 갱신 → kube-proxy가 규칙 갱신 |
| Service 종류 | — | ClusterIP ⊂ NodePort ⊂ LoadBalancer, ExternalName은 별칭, Headless는 가상 IP 없음 |

### 셀프 체크

<details markdown="1">
<summary>1. 장면 다섯 줄을 말해 보라</summary>

팀 이름을 말하면 출동 번호를 알려 준다(CoreDNS) → 출동 번호의 주인은 없다(ClusterIP) → 요청자 근처 지부가 가능한 멤버에게 이어 준다(kube-proxy) → 안부 인사는 답이 없고 출동 요청은 된다(ping ✗, curl ✓) → 멤버가 바뀌어도 출동 명단만 바뀐다(EndpointSlice).

</details>

<details markdown="1">
<summary>2. ClusterIP로 ping은 안 되는데 curl은 된다. 정상인가?</summary>

정상이다. ClusterIP는 장치에 붙은 IP가 아니라 kube-proxy가 노드에 깐 규칙 속의 가상 IP이고, 규칙은 IP·프로토콜·포트 조합으로 움직인다. 포트가 없는 ICMP는 규칙에 걸리지 않는다.

</details>

<details markdown="1">
<summary>3. Service는 있는데 요청이 어디에도 안 간다. 먼저 볼 곳은?</summary>

EndpointSlice 명단. 비어 있으면 selector 라벨이 파드와 안 맞거나, 파드가 Ready가 아닌 것이다.

</details>

<details markdown="1">
<summary>4. ClusterIP, NodePort, LoadBalancer의 관계는?</summary>

NodePort는 ClusterIP에 모든 노드의 같은 포트를 더한 것이고, LoadBalancer는 NodePort 앞에 클라우드 로드밸런서를 더한 것이다. 마지막 전달은 모두 노드의 kube-proxy 규칙이 한다.

</details>

<details markdown="1">
<summary>5. 다른 네임스페이스의 Service를 부를 때 이름은?</summary>

`서비스.네임스페이스`(예: api-backend.app)까지 적는다. 같은 네임스페이스면 서비스 이름만으로 된다. 파드의 resolv.conf 검색 도메인 덕분이다.

</details>

**다음 편:** (3-2) Headless와 StatefulSet — 출동 번호 대신 직통 연락처 목록을 준다
