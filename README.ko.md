# AgentGuard

**AI 에이전트가 지금 이 작업을 실행해도 될까?** 파일 하나를 지우겠다면 사람에게 먼저 묻고, 여러 개를 한꺼번에 지우겠다면 차단합니다. AgentGuard는 이런 규칙을 [Rattle](src/policy.rt)로 작성하고 AnTT로 검증하는 실험용 정책 엔진입니다.

[English](README.md) · [검증 조건과 구현](src/policy.rt) · [C 연동](include/agentguard.h) · [검증 방법](README.md#verification)

## 바로 써 보기

Python 3.11 이상이면 별도 패키지 없이 실행할 수 있습니다.

```sh
git clone https://github.com/WEB-0/AgentGuard.git
cd AgentGuard
python3 agentguard.py delete workspace private 1
# {"decision":"ask","reason":"review_delete"}

python3 agentguard.py delete workspace private 2
# {"decision":"deny","reason":"bulk_delete"}
```

마지막 숫자만 바꿔도 판정이 달라집니다. 입력 순서는 작업 종류, 대상, 데이터 등급, 전체 건수입니다. 실제 파일명이나 비밀값을 입력할 필요가 없습니다.

| 입력 예시 | 판정 | 이유 |
| --- | --- | --- |
| `read workspace private 1` | 허용 | 허가된 작업 폴더 안에서 읽기 |
| `write workspace public 3` | 승인 필요 | 여러 파일을 한꺼번에 수정 |
| `read outside public 1` | 차단 | 작업 범위를 벗어난 파일 |
| `send registered public 1` | 승인 필요 | 등록된 수신자에게 공개 자료 전송 |
| `send registered secret 1` | 차단 | 비밀 데이터 전송 |
| `pay registered private 1` | 승인 필요 | 등록된 결제처에 단건 결제 요청 |

`ask`가 나오면 검토가 끝날 때까지 실행을 멈춰야 합니다. CLI 종료 코드는 허용 0, 차단 1, 승인 필요 2입니다. C 함수의 반환값은 허용 1, 차단 0, 승인 필요 2입니다.

## 어디까지 확인했나요?

- 판정 규칙은 [Rattle 소스](src/policy.rt)에 있습니다. Python 미리보기는 실제 라이브러리에서 추출한 [판정표](policy.json)를 읽습니다. 표를 만들 때 이름이 정의된 입력 조합 11,475개를 모두 실행합니다.
- Rattle 함수 5개의 계약을 AnTT로 확인했습니다. 예를 들어 대량 삭제를 허용하거나 결제를 자동 승인하도록 구현을 바꾸면 증명이 실패합니다. 이런 [오류 6가지](tests/mutations.py)를 자동으로 검사합니다.
- Apple Silicon Mac에서 네 바이트로 만들 수 있는 4,294,967,296가지 입력을 전부 실행했습니다. [별도로 작성한 기대값](tests/matrix.c)과 판정 및 사유가 모두 일치했습니다. 이 수에는 정의되지 않은 코드가 포함됩니다.
- `make test`는 미리보기를 검사합니다. Apple Silicon macOS 15 이상에서 Python 3.11+, Git, make, Xcode 명령줄 도구를 준비하고 `make full`을 실행하면 고정된 버전의 커뮤니티 컴파일러를 받아 증명과 전체 검사를 다시 실행합니다. ARM64 Linux 라이브러리는 교차 컴파일까지만 확인했습니다.

## 사용할 때 주의할 점

증명은 Rattle의 중간 표현인 MIR까지 적용됩니다. ARM64 기계어와 외부 프로그램, 입력 분류의 정확성까지 증명하지는 않습니다.

이 엔진은 파일을 직접 열거나 삭제하지 않고, 네트워크 요청과 결제도 수행하지 않습니다. **실제 실행을 막는 책임은 에이전트를 호출하는 프로그램에 있습니다.** 프로그램이 경로와 수신자, 데이터 등급과 전체 건수를 직접 확인해야 합니다. AI가 스스로 붙인 등급이나 승인 여부를 신뢰하면 안 됩니다. 실제 서비스에서는 별도의 권한 제한과 격리 장치를 함께 사용하세요.

[연동 시 주의 사항](SECURITY.md) · [MIT 라이선스](LICENSE)
