AgentGuard
https://github.com/WEB-0/AgentGuard

Offline preview / 오프라인 미리보기

Run with Python 3.11+ in the extracted folder.
압축을 푼 폴더에서 Python 3.11 이상으로 실행하세요.

    python3 agentguard.py read workspace public 1
    python3 agentguard.py --explain ko send registered private 1
    python3 agentguard.py --batch < examples/requests.txt
    python3 agentguard.py --jsonl --summary < examples/requests.jsonl

CLI exit codes / 종료 코드
    0   allow / 허용
    1   deny  / 차단
    2   ask   / 승인 필요

Both example streams include a denial and exit with 1. Each line is independent.
Use the full count for one operation. See SECURITY.md before integrating.
두 예시 파일 모두 차단 사례가 있어 종료 코드는 1입니다. 각 줄은 독립된 요청입니다.
한 작업의 건수는 먼저 합산하세요. 연동 전에 SECURITY.md를 읽으세요.

Apple Silicon build only / macos-arm64 패키지 전용

Load native code only from a trusted copy. This build is ad hoc signed and
has no Apple notarization. The host must prevent overwrite during creation.
신뢰할 수 있는 파일만 실행하세요. 이 빌드는 임시 서명되었고 Apple 공증을 받지 않았습니다.
새 파일 작성 시 덮어쓰기 방지는 호스트가 담당합니다.

    python3 agentguard.py --native replace workspace private 1
    cc -Iinclude examples/review.c -Lbuild -lagentguard -Wl,-rpath,@executable_path/build -o review
    ./review

Only AG_ALLOW (1) permits progress in C. Both AG_DENY (0) and AG_ASK (2) stop.
C에서는 AG_ALLOW (1)만 진행할 수 있습니다. CLI 종료 코드와 다릅니다.
