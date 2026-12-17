---
title: "DevOps 기본기 다시 쓰기 (5-4) Terraform — 멱등성은 state 안에서만 성립한다"
date: 2026-12-16 09:10:00 +0900
categories: [운영 이모저모, DevOps 기본기]
pin: false
math: false
mermaid: false
published: false   # 정리 전까지 사이트에 올리지 않는다. 다 쓰면 이 줄을 지운다
---

> **정리 예정.** Terraform은 실무에서 운영해 본 적이 없고, 경험은 IaC 기술서 번역 때 예제를 검증한 정도다. 따로 공부한 뒤 이 양식에 맞춰 직접 정리한다.
{: .prompt-info }

## 이 편에서 얻을 것

<!-- 이 편을 읽고 나면 떠올릴 수 있어야 하는 것. 핵심 한두 개 -->
<!-- 답할 수 있게 될 질문 예: "state 파일이 왜 필요한가요", "plan과 apply는 무엇이 다른가요", "콘솔에서 손으로 만든 리소스는 어떻게 가져오나요(import)", "state를 왜 원격에 두고 잠그나요" -->

**앞 편 복습 한 줄:** ArgoCD는 Git(원하는 상태)과 클러스터(실제 상태)를 계속 비교해 맞춘다(5-3).

---

## 먼저 알아 둘 것

### 왜 Terraform이 필요한가

<!-- 콘솔 클릭으로 인프라를 만들 때의 문제 → 코드로 적는 이유 -->

### 단어 네 개

| 단어 | 쉽게 말하면 |
|---|---|
| **provider** | |
| **resource** | |
| **state** | |
| **plan / apply** | |

### 이 편의 용어

| 용어 | 한 줄 설명 |
|---|---|
| **backend** | |
| **state lock** | |
| **import** | |
| **module** | |
| **drift** | |

---

## 한 줄

> **(정리 예정)**
{: .prompt-tip }

---

## 장면 — (5편 어벤져스 세계관에서 정할 것)

<!-- 그림: /assets/img/posts/devops-basics/54-avengers-*.svg -->

### ① 

### ② 

### ③ 

### ④ 

---

## 눈 감고 떠올리기

1. 
2. 
3. 
4. 

---

## 자세히 — 실제 이름으로 다시 보기

### ① 코드의 생김새 (provider, resource, variable, output)

### ② plan → apply의 안쪽 — state와 비교한다

### ③ state를 어디에 두나 — 원격 backend와 잠금

### ④ 이미 있는 리소스 — import

### ⑤ drift와 refresh

### ⑥ 5-1, 5-2, 5-3과 이어 보기

| | 원하는 상태가 있는 곳 | 실제 상태를 어떻게 아나 | 언제 맞추나 |
|---|---|---|---|
| `kubectl apply` (5-1) | 파일 | API 서버 | 실행할 때 |
| `helm upgrade` (5-2) | 차트 + values | API 서버 + release Secret | 실행할 때 |
| ArgoCD (5-3) | Git | API 서버 | 계속 |
| **Terraform (5-4)** | `.tf` 파일 | **state 파일** + provider 조회 | plan·apply 할 때 |

> **헷갈리기 쉬운 것:** (정리 예정)
{: .prompt-warning }

---

> **겪은 일**
>
> - **IaC 기술서 번역 — 예제를 직접 돌려 보며 검증했다.** (정리 예정)
> - **지금 회사 — 왜 아직 안 쓰나.** (정리 예정)
{: .prompt-info }

---

## 왜 이 방식인가 — 세 줄

| | |
|---|---|
| **장점** | |
| **대가** | |
| **다른 선택지** | |

---

## 5-4편 한 장 요약

| 질문 | 장면 | 답의 뼈대 |
|---|---|---|
| | | |

### 셀프 체크

<details markdown="1">
<summary>1. 장면을 말해 보라</summary>

(정리 예정)

</details>

**다음 편:** (6-1) Pull과 Push — 누가 먼저 말을 거느냐가 무엇을 알 수 있는지를 정한다
