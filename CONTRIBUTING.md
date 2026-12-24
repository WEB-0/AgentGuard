# Contributing to AgentGuard

[한국어](#한국어) · [English](#english) · [Policy](README.md#policy) · [Security](SECURITY.md)

## 한국어

**AI에게 일을 맡길 때 한 번쯤 멈칫했던 순간을 알려 주세요.** 한국어나 영어로 참여할 수 있습니다. GitHub 계정만 있으면 코드를 설치하지 않고도 사례를 제안할 수 있습니다.

### 사례 하나 보내기

[사례 제안 양식](https://github.com/WEB-0/AgentGuard/issues/new?template=scenario.md)에 AI가 할 일, 원하는 판정, 그 이유를 적어 주세요. 판단을 바꿀 조건이 하나 있다면 더 좋습니다.

> AI에게 회의록 한 부를 정리해 달라고 했습니다. 새 파일로 저장하는 건 허용해도 좋지만, 녹음도 백업도 없다면 유일한 원본을 덮어쓰기 전에 물어봐야 합니다. 실수로 빠진 내용을 복구할 수 없기 때문입니다.

현재 두 작업은 모두 `write workspace private 1`로 표현될 수 있습니다. 이 사례를 반영한 [새 쓰기 함수](README.md#protecting-originals)는 연동 프로그램이 작업 방식을 알려 주면 덮어쓰기에 승인을 요구합니다. 지금 규칙으로 표현하기 어려운 사례도 환영합니다.

공개 이슈에는 가상의 정보만 사용해 주세요. 실제 이름, 파일, 대화 기록, 인증 정보는 빼 주세요. 취약점이 의심되면 [보안 제보 안내](SECURITY.md#reporting)를 따라 주세요.

### 코드나 문서로 참여하기

- **문서** · [한국어 안내](README.ko.md)나 [영어 안내](README.md)를 따라 해 보고, 처음 막힌 문장에 더 쉬운 설명이나 예시를 제안해 주세요.
- **첫 테스트** · [미리보기 테스트](tests/test_preview.py)의 `test_commands`에 빠진 사례를 추가해 보세요. 예를 들어 등록된 수신자에게 공개 자료 두 건을 한꺼번에 전송하는 경우입니다. [정책표](README.md#policy)에서 먼저 예상 판정을 정하고 아래 명령으로 확인하세요.
- **정책 변경** · 현재 판정과 제안하는 판정이 달라지는 예를 설명해 주세요. 연동 프로그램이 이미 아는 정보인지, 엔진에 입력을 추가해야 하는지도 구분해 주세요. 관련 파일과 검증 명령은 [아래 표](#checks)에 있습니다.

저장소를 포크한 뒤 별도 브랜치에서 수정하고 `WEB-0/AgentGuard`의 `main`으로 PR을 열어 주세요. 변경 이유와 직접 확인한 결과를 짧게 적어 주세요. 문서와 미리보기 테스트만 수정한다면 Rattle 설치가 필요 없습니다.

## English

**Tell us about a task you'd hesitate to delegate.** A GitHub account is enough to [suggest a scenario](https://github.com/WEB-0/AgentGuard/issues/new?template=scenario.md). English and Korean are both welcome.

Describe the task, the decision you want and why. If a single fact would change your answer, include it.

> I asked an assistant to clean up a meeting transcript. It can save a new draft on its own. If there's no recording or backup, it should ask before overwriting my only copy. I couldn't recover anything it left out.

Both requests can map to `write workspace private 1` today. This example led to the [mode-aware write API](README.md#protecting-originals), which asks for review when the host specifies replacement. Cases the current vocabulary cannot express are especially useful.

Use fictional details. Leave out real names, files, logs and credentials. For a suspected vulnerability, follow the [reporting guide](SECURITY.md#reporting).

### Send a change

- **Documentation** · Follow the [English](README.md) or [Korean](README.ko.md) introduction. Replace a confusing step with wording or an example that helped you.
- **First test** · Add a missing case to `test_commands` in the [preview tests](tests/test_preview.py). Try sending two public items to a registered recipient. Predict the decision from the [policy table](README.md#policy) before checking the preview.
- **Policy** · Show a case where your proposed decision differs from today's. Identify which facts the host must supply. Use the checks below for changes to the rules.

Fork the repository, work on a branch and open a pull request against `WEB-0/AgentGuard` on `main`. Include the reason for the change and what you checked. Documentation and preview tests need no Rattle installation.

## Testing a scenario / 판정 사례 확인

Copy [the sample cases](examples/scenarios.txt). Each line contains the action, target, label, count, expected decision and expected reason. Use fictional v1 cases. Add a pair that differs in one field and explain which decision you would change in your proposal.

[예시 파일](examples/scenarios.txt)을 복사해 작업 종류, 대상, 자료 등급, 건수, 예상 판정, 예상 사유 순으로 적으세요. 조건 하나만 바꾼 두 사례를 넣어 보고 어떤 판정을 바꾸고 싶은지 설명해 주세요.

```sh
python3 -I tools/scenarios.py examples/scenarios.txt
python3 -I tools/scenarios.py --native examples/scenarios.txt
```

The first command runs offline. The second needs a trusted build. Exit codes are 0 for agreement, 1 for differences and 2 for invalid scenarios.

첫 명령은 오프라인으로 실행합니다. 두 번째는 신뢰하는 네이티브 빌드가 필요합니다. 종료 코드는 일치 0, 불일치 1, 입력 오류 2입니다.

## Comparing snapshots / 판정표 비교

```sh
git show HEAD:policy.json > build/before.json
python3 -I tools/policy_diff.py build/before.json policy.json
```

Run after `make snapshot` and before committing. The report counts changed requests and newly allowed requests. A change to a 2–255 cell affects 254 counts. Exit codes are 0 for equivalent snapshots, 1 for differences and 2 for invalid input. Both inputs must use the v1 schema. The tool reads unpinned tables for comparison only.

`make snapshot` 실행 후 커밋 전에 변경된 요청과 새로 허용되는 요청의 수를 비교하세요. 2~255건 구간 한 칸의 변화는 요청 254개에 해당합니다. 종료 코드는 동일하면 0, 차이가 있으면 1, 형식이 잘못되면 2입니다.

For a gate on looser decisions only, append `--fail-on relaxation`. A denial becoming reviewable counts as a relaxation, as does a new allow. Changes to reasons alone stay visible in the report. Compare the two canonical digests to identify the snapshots.

허용 범위가 넓어지는 경우만 검사하려면 `--fail-on relaxation`을 붙이세요. 차단에서 승인 필요로 바뀐 경우도 포함합니다. 사유만 바뀐 경우에는 보고서에 표시하고 통과합니다.

## Offline lab / 정책 실험실

After changing the table or explanations, run `python3 -I tools/playground.py --write`. Review the embedded data diff and open [the demo](examples/playground.html) locally in both languages. `make test` checks the embedded data.

판정표나 설명 문구를 바꿨다면 위 명령으로 실험실의 데이터를 갱신하세요. 변경 내용을 확인하고 한국어와 영어 화면을 모두 열어 보세요.

## Checks

Python 3.11+ · Run from the repository root / 저장소 최상위 폴더에서 실행하세요.

```sh
python3 agentguard.py send registered public 2
# {"decision":"deny","reason":"bulk_remote"}
```

`deny` exits with 1 and `ask` with 2. Run the test command separately. / 차단은 종료 코드 1, 승인 필요는 2입니다. 테스트 명령은 별도로 실행하세요.

```sh
python3 -I -m unittest discover -s tests -v
```

| Change / 변경 | Check / 확인 |
| --- | --- |
| Documentation / 문서 | Try the examples and open the links. 예시를 실행하고 링크를 확인하세요. |
| Preview tests / 미리보기 테스트 | Run the Python tests above. 위 Python 테스트를 실행하세요. |
| Policy / 정책 | Review [Rattle contracts](src/policy.rt), [independent matrix](tests/matrix.c) and [negative tests](tests/mutations.py). Run [native checks](README.md#verification) on Apple Silicon macOS. 변경한 규칙과 독립적인 기대값을 함께 검토하세요. |
| Generated table / 판정표 | Run `make snapshot` after intentional policy changes, inspect the diff and update `TABLE_SHA256` from the reported digest, then run `make full`. 정책을 바꾼 경우에만 표를 다시 생성해 차이를 확인하고 출력된 해시로 `TABLE_SHA256`을 갱신한 뒤 전체 검사를 실행하세요. |

If you can't run a native check, say so in your PR. / 실행하지 못한 검사가 있다면 PR에 적어 주세요.
