# AgentGuard

**AI가 어디까지 알아서 해도 될까요?** AgentGuard는 AI가 파일을 고치거나 메시지를 보내기 전에 그 작업을 허용할지, 사람의 승인을 받을지, 차단할지 판정하는 도구입니다.

[English](README.md) · [사례 제안하기](https://github.com/WEB-0/AgentGuard/issues/new?template=scenario.md) · [참여 안내](CONTRIBUTING.md#한국어) · [Rattle 코드](src/policy.rt) · [C 연동](include/agentguard.h) · [검증 방법](README.md#verification)

AI에게 학교 행사 안내문을 학부모에게 보내 달라고 했다고 가정해 보세요. 초안 끝에 교사용 비공개 메모가 붙어 있다면, 같은 수신자에게 그대로 보내도 될까요?

| AI가 하려는 일 | 현재 판정 | 이유 |
| --- | --- | --- |
| 허가된 폴더에서 초안 읽기 | **허용** | 폴더 안의 비공개 자료는 읽을 수 있습니다. |
| 등록된 수신자에게 공개 안내문 한 건 보내기 | **승인 필요** | 외부로 보내기 전에 사람이 내용을 확인합니다. |
| 같은 수신자에게 비공개 메모가 섞인 안내문 보내기 | **차단** | 메모가 포함된 문서 전체를 비공개로 취급합니다. |

연동 프로그램은 작업 종류, 대상, 데이터 등급, 전체 건수를 알려 줍니다. [Rattle로 작성한 코드](src/policy.rt)가 정해진 규칙을 지키는지는 검증 도구 AnTT로 확인합니다. **어떤 규칙이 적절한지는 사람이 함께 결정합니다.** [사례 제안, 테스트 추가, 문서 개선](CONTRIBUTING.md#한국어)으로 참여해 주세요.

<details>
<summary><strong>직접 판단해 보세요.</strong> 새 초안을 저장할 때와 하나뿐인 원본을 덮어쓸 때, 같은 권한을 줘도 될까요?</summary>

기본 규칙에서는 두 작업 모두 <code>write workspace private 1</code>로 표현돼 <strong>허용</strong>됩니다. 연동 프로그램에서 작업 방식을 구분할 수 있다면 <code>agentguard_write</code>를 사용해 덮어쓰기 전에 승인을 요청할 수 있습니다.

이처럼 같은 판정이 나오지만 다르게 처리하고 싶은 상황이 있다면 <a href="https://github.com/WEB-0/AgentGuard/issues/new?template=scenario.md">가상의 사례를 제안해 주세요</a>. 설치나 코딩 없이 한국어로 참여할 수 있습니다.

</details>

> 이 프로젝트는 실험용입니다. 연동하는 프로그램이 실제 파일과 데이터 등급을 확인하고 판정에 따라 작업을 멈춰야 합니다. AgentGuard가 문서 내용을 직접 읽거나 전송을 막지는 않습니다.

## 바로 써 보기

**[정책 실험실](examples/playground.html)** 파일을 내려받아 브라우저로 열어 보세요. 설치나 서버 없이 기본 정책을 체험할 수 있습니다. ‘공지 전송’에서 ‘비공개 메모 포함’으로 바꾸면 승인 필요가 차단으로 바뀝니다. CLI의 추가 제한 옵션은 이 화면에 적용되지 않습니다.

Python 3.11 이상이면 별도 패키지 없이 실행할 수 있습니다.

```sh
git clone https://github.com/WEB-0/AgentGuard.git
cd AgentGuard
python3 agentguard.py send registered public 1
# {"decision":"ask","reason":"review_send"}

python3 agentguard.py send registered private 1
# {"decision":"deny","reason":"private_send"}
```

데이터 등급을 `public`에서 `private`로 바꿨을 때 판정이 어떻게 달라지는지 확인해 보세요. 입력 순서는 작업 종류, 대상, 데이터 등급, 전체 건수입니다. 실제 파일명이나 비밀값을 입력할 필요가 없습니다.

| 입력 예시 | 판정 | 이유 |
| --- | --- | --- |
| `read workspace private 1` | 허용 | 허가된 작업 폴더 안에서 읽기 |
| `write workspace public 3` | 승인 필요 | 여러 파일을 한꺼번에 수정 |
| `read outside public 1` | 차단 | 작업 범위를 벗어난 파일 |
| `delete workspace private 1` | 승인 필요 | 파일 하나 삭제 |
| `delete workspace private 2` | 차단 | 여러 파일을 한꺼번에 삭제 |
| `send registered secret 1` | 차단 | 비밀 데이터 전송 |
| `pay registered private 1` | 승인 필요 | 등록된 결제처에 단건 결제 요청 |

`ask`가 나오면 검토가 끝날 때까지 실행을 멈춰야 합니다. CLI 종료 코드는 허용 0, 차단 1, 승인 필요 2입니다. C 함수의 반환값은 허용 1, 차단 0, 승인 필요 2입니다.

`--explain ko`를 추가하면 판정 이유를 한국어로 보여 줍니다. 영어는 `--explain en`을 사용하세요. 두 옵션 모두 `--native`와 함께 쓸 수 있으며 종료 코드는 그대로입니다.

```sh
python3 agentguard.py --explain ko send registered private 1
# {"decision":"deny","reason":"private_send","explanation":"등록된 수신자에게도 비공개 자료를 보낼 수 없습니다."}
```

### 설치 확인하기

압축을 푼 폴더에서 `python3 -I diagnose.py`를 실행하세요. 신뢰하는 네이티브 빌드에서는 `--native`를 붙여 11,475개 판정과 사유를 비교할 수 있습니다. 종료 코드 0은 설치 확인 성공을 뜻합니다. 작업 허가에 이 값을 쓰지 마세요.

### Python에서 호출하기

`from agentguard import check`로 가져온 뒤 `result = check("delete", "workspace", "private", 1)`처럼 건수를 정수로 넘기세요. 이 예에서 `result.decision`은 `ask`이고 `result.allowed`는 거짓입니다. `result.reason`은 사유 코드입니다. 컴파일된 정책을 쓰려면 `native=True`를 추가하세요.

여러 번 검사할 때는 `session = agentguard.Evaluator(native=True, read_only=True)`를 한 번 만들고 `session.check(...)` 또는 `session.check_parts(...)`를 호출하세요. 두 메서드는 모두 `Decision`을 반환합니다. 정책을 바꾸거나 로드 오류를 해결한 후에는 세션을 새로 만드세요. 세션 자체를 호출하면 튜플을 반환하므로 그 참·거짓으로 실행 여부를 정하면 안 됩니다.

자료 두 개를 합쳐 한 명에게 전송한다면 `session.check_derived("send", "registered", ["public", "private"], 1)`처럼 입력하세요. 비공개 자료가 하나라도 있으면 전송을 차단합니다. 자료 수와 실제 전송 건수를 구분하고 결과물 자체의 등급도 포함하세요. 출처가 없거나 불분명하면 비밀 자료로 취급합니다.

### 읽기 전용으로 검사하기

CLI에서 `--read-only`를 붙이거나 Python에서 `check(..., read_only=True)`를 쓰면 작업 폴더의 공개·비공개 자료 읽기만 허용합니다. 평소 승인할 수 있던 삭제나 전송도 바로 차단합니다. 기존에 차단되던 요청은 원래 사유가 표시됩니다. 실제 파일 권한도 호스트에서 제한하세요.

```sh
python3 agentguard.py --read-only write workspace private 1
# {"decision":"deny","reason":"read_only"}
```

### 여러 사례 한 번에 비교하기

```sh
python3 agentguard.py --batch --explain ko < examples/requests.txt
```

[예시 파일](examples/requests.txt)을 실행하면 허용, 승인 필요, 차단 순으로 한 줄씩 결과가 나옵니다. 독립된 사례마다 한 줄에 네 항목을 공백이나 탭으로 구분해 적으세요. 줄바꿈은 LF와 CRLF를 지원하며 다른 제어 문자는 거부합니다. 하나라도 차단되면 종료 코드는 1, 차단 없이 승인 요청이 있으면 2, 전부 허용되면 0입니다. `--native`와 함께 쓸 수 있습니다.

빈 입력, 빈 줄, ASCII 이외 문자가 있는 줄, 줄바꿈을 포함해 4,096바이트를 초과하는 줄은 차단합니다. 기본적으로 각 줄은 독립된 요청입니다. 한 작업을 여러 줄로 나눠 입력한다면 아래처럼 `--aggregate`를 사용하세요.

[JSON Lines 예시](examples/requests.jsonl)는 `python3 agentguard.py --jsonl < examples/requests.jsonl`로 실행하세요. 줄마다 `action`, `target`, `label`, 정수 `count`만 받습니다. 키 중복, 추가 필드, 참·거짓, 문자열 건수는 차단합니다. 줄 길이 제한과 종료 코드는 같습니다.

Python에서 JSON 한 건을 받을 때는 딕셔너리로 변환하기 전에 원본 바이트를 `agentguard.Evaluator().check_json(data)`에 넘기세요. 중복 키가 사라지기 전에 검사할 수 있습니다. 4,096바이트 제한도 동일합니다.

두 형식 모두 `--summary`를 붙이면 전체 건수와 판정별·사유별 건수만 출력합니다. 종료 코드는 그대로입니다. 빈 입력이면 0건과 `invalid_input` 오류를 표시하고 코드 1로 종료합니다. `--explain`과 함께 쓸 수 없습니다.

승인이 필요할 때 멈추려면 `--batch`나 `--jsonl`에 `--stop-on-block`을 추가하세요. 처음으로 승인 필요(종료 코드 2) 또는 차단(1)이 나온 줄까지 출력하고 이후 줄은 검사하지 않습니다. `--summary`와 함께 쓸 수 없습니다.

### 한 작업을 여러 묶음으로 입력하기

파일 두 개를 한 번에 지우는데 각 파일이 한 줄씩 들어오는 경우를 생각해 보세요. `--batch`만 쓰면 한 건씩 두 번 승인을 요청합니다. `--aggregate`를 붙이면 두 건을 합산해 한 번만 판정합니다.

```sh
printf 'delete workspace public 1\ndelete workspace private 1\n' | python3 agentguard.py --batch --aggregate
# {"decision":"deny","reason":"bulk_delete"}
```

```python
from agentguard import check_parts

result = check_parts("delete", "workspace", [("public", 1), ("private", 1)])
assert result.reason == "bulk_delete"
```

`--batch`와 `--jsonl` 모두 지원합니다. 가장 엄격한 데이터 등급을 적용하고 입력이 끝나기 전에는 허용이나 승인 요청을 내보내지 않습니다. 잘못된 줄이 있거나, 작업 종류나 대상이 다르거나(`mixed_operation`), 총 255건을 넘으면(`count_overflow`) 전체를 차단합니다. `--summary`, `--stop-on-block`과 함께 쓸 수 없습니다.

사전에 알고 있는 전체 건수가 3이면 `--aggregate --expect-total 3`이나 `check_parts(..., expected_total=3)`을 쓰세요. 2건과 1건을 담은 두 줄은 일치합니다. 합산 결과가 부족하거나 초과하면 `incomplete_operation`으로 차단합니다.

두 수신자가 모두 `registered`여도 같은 사람인지는 알 수 없습니다. 실제 대상이 같은지, 빠진 묶음은 없는지 호스트에서 확인하세요.

### Node.js에서 호출하기

[Node.js 예제](examples/agentguard.mjs)는 명령줄 프로그램을 위한 동기 호출입니다. 기본적으로 네이티브 라이브러리를 요구하고 쓰기 방식을 명시해야 합니다. 승인 대기와 차단도 객체로 반환하므로 `result.allowed`를 확인하세요.

### Rattle로 직접 판정하기

현재 CLI는 라이브러리의 `agentguard_abi_version()` 값을 검사합니다. v0.2.0 이하 버전에는 이 함수가 없으므로 최신 소스에서 다시 빌드하세요.

`--native`를 함께 쓰면 합산한 건수와 등급을 Rattle 함수로 대조하고, 읽기 전용 판정에 `agentguard_read_only`를 사용합니다. 필요한 함수가 없거나 결과가 다르면 `native_error`로 차단합니다. 라이브러리가 심볼릭 링크이거나 빈 파일인 경우, 옆에 `.axioms` 파일이나 해당 이름의 링크가 있는 경우에도 불러오지 않습니다.

Apple Silicon Mac에서 신뢰하는 소스의 `make prove`를 실행한 뒤 아래 두 명령을 비교해 보세요. `--native`는 로컬 빌드의 라이브러리를 불러옵니다. 로드에 실패하면 `native_error`로 차단합니다. 실제 파일은 만들거나 수정하지 않습니다.

```sh
python3 agentguard.py --native create workspace private 1
# {"decision":"allow","reason":"local"}
python3 agentguard.py --native replace workspace private 1
# {"decision":"ask","reason":"review_replace"}
```

Apple Silicon에서 `make example`을 실행하면 [문서 검토 예제](examples/review.c)를 C17과 C++17로 빌드합니다. 새 초안 작성, 원본 교체, 비공개 메모가 든 문서 전송 등의 판정을 실제 파일 변경 없이 볼 수 있습니다.

## 어디까지 확인했나요?

- 판정 규칙은 [Rattle 소스](src/policy.rt)에 있습니다. Python 미리보기는 실제 라이브러리에서 추출한 [판정표](policy.json)를 읽습니다. 스크립트에 기록한 해시와 표의 내용이 다르면 차단합니다. 스크립트 자체는 신뢰할 수 있는 출처에서 받아야 합니다. 표를 만들 때 이름이 정의된 입력 조합 11,475개를 모두 실행합니다.
- Rattle 함수의 계약을 AnTT로 확인합니다. 예를 들어 대량 삭제를 허용하거나 결제를 자동 승인하도록 구현을 바꾸면 증명이 실패합니다. 거부 사유만 잘못 기록하거나, 건수 초과를 무시하거나, 읽기 전용 권한으로 쓰기를 허용하는 경우도 [자동 검사](tests/mutations.py)에 포함합니다.
- Apple Silicon Mac에서 기본 판정 함수의 입력 네 바이트로 만들 수 있는 4,294,967,296가지 입력을 전부 실행했습니다. [별도로 작성한 기대값](tests/matrix.c)과 판정 및 사유가 모두 일치했습니다. 이 수에는 정의되지 않은 코드가 포함됩니다.
- `make test`는 컴파일러 없이 [독립적으로 작성한 기대값](tests/test_policy.py)과 입력 11,475개의 미리보기 판정 및 사유를 대조합니다. Apple Silicon macOS 15 이상에서 Python 3.11+, Git, make, Xcode 명령줄 도구를 준비하고 `make full`을 실행하면 고정된 버전의 커뮤니티 컴파일러를 받아 증명과 전체 검사를 다시 실행합니다. ARM64 Linux 라이브러리는 교차 컴파일까지만 확인했습니다.

ARM64 Linux에서 교차 컴파일한 파일을 검사하려면 같은 소스 버전에 신뢰할 수 있는 `build/libagentguard.so`를 놓고 `make check-native`를 실행하세요. Python 3.11 이상과 C17 컴파일러로 경계값, CLI, 판정표를 확인합니다. Rattle 증명은 다시 실행하지 않습니다.

Python 3.11 이상과 make만 있으면 `make package-preview`로 `build/preview/` 아래에 미리보기 ZIP을 만들고 압축을 풀어 검사할 수 있습니다. 네이티브 도구나 네트워크는 필요 없습니다.

Apple Silicon에서 `make package`를 실행하면 검증을 거쳐 `build/packages/`에 미리보기와 macOS용 ZIP 파일, `SHA256SUMS`를 만듭니다. 압축을 풀어 CLI와 C 예제도 실행합니다. 재빌드 전에 같은 버전으로 `make check-packages`를 실행하면 배포 파일만 다시 검사합니다. `VERSION=1.2.3`처럼 버전을 지정하면 별도 하위 디렉터리에 파일과 체크섬을 보관합니다. GitHub에 게시하지 않습니다.

두 묶음이 같은 대상에 대한 한 작업이면 `agentguard_decide_parts`로 건수를 합산하고 더 엄격한 등급을 적용할 수 있습니다. 예를 들어 한 건씩 두 묶음을 지우면 일괄 삭제로 차단됩니다. 두 묶음의 작업 종류나 대상이 다르면 이 함수를 사용하지 마세요.

C에서 파일 이동은 `agentguard_move`로 원본 삭제와 목적지 쓰기를 함께 검사하세요. 작업 폴더 안의 공개·비공개 파일 한 건만 승인 검토가 가능하며 자동 허용은 없습니다. 호스트가 원본과 목적지의 실제 경로 및 쓰기 방식을 한 번의 승인에 연결해야 합니다.

C에서 `agentguard_payment`에 금액과 한도를 같은 통화의 최소 단위로 넘기면 0원이나 한도를 넘는 결제 요청을 차단합니다. 한도 이내여도 승인이 필요합니다. 호스트에서 음수와 범위를 벗어난 값을 먼저 거부하고 누적 사용액을 관리하세요.

## 사용할 때 주의할 점

일반 `write` 요청으로 원본이 덮어써지는 것을 막으려면 `--require-write-mode` 또는 `require_write_mode=True`를 사용하세요. 호스트가 실제 작업을 확인하고 네이티브 모드에서 `create`나 `replace`를 지정해야 합니다.

원본을 보호하려면 [새 쓰기 함수](README.md#protecting-originals)를 사용하세요. `AG_CREATE_ONLY`는 파일이 이미 있으면 쓰기가 실패하도록 보장할 수 있을 때만 쓰세요. `AG_REPLACE`는 덮어쓰기에 승인을 요구하며, 차단 대상은 그대로 차단합니다. 작업 방식이 불명확하면 차단합니다. 추가된 함수는 v0.1.0 배포 파일에 없으므로 최신 소스에서 빌드하세요.

64비트 부호 없는 정수를 받을 때는 `agentguard_decide_checked`를 사용하세요. 255를 넘는 값은 바이트로 변환하기 전에 차단하므로 257건이 1건으로 잘리지 않습니다.

하나의 작업을 여러 번에 나눠 처리한다면 첫 묶음의 건수에서 시작해 `agentguard_add_count`로 합산하세요. 한 건씩 두 번 삭제하는 작업은 전체 두 건으로 판정합니다. 0이 들어오거나 합계가 255를 넘으면 0이 반환되며, 이후에 건수를 더해도 계속 무효입니다.

증명은 Rattle의 중간 표현인 MIR까지 적용됩니다. ARM64 기계어와 외부 프로그램, 입력 분류의 정확성까지 증명하지는 않습니다.

이 엔진은 파일을 직접 열거나 삭제하지 않고, 네트워크 요청과 결제도 수행하지 않습니다. **실제 실행을 막는 책임은 에이전트를 호출하는 프로그램에 있습니다.** 프로그램이 경로와 수신자, 데이터 등급과 전체 건수를 직접 확인해야 합니다. AI가 스스로 붙인 등급이나 승인 여부를 신뢰하면 안 됩니다. 실제 서비스에서는 별도의 권한 제한과 격리 장치를 함께 사용하세요.

[연동 시 주의 사항](SECURITY.md) · [MIT 라이선스](LICENSE)
