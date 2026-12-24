#!/usr/bin/env python3
"""Offline preview of src/policy.rt using its generated decision table."""
import hashlib
import json
import stat
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

TABLE = Path(__file__).with_name("policy.json")
EXIT = {"allow": 0, "deny": 1, "ask": 2}
USAGE = """usage: python3 agentguard.py [OPTIONS] ACTION TARGET LABEL COUNT
       python3 agentguard.py [OPTIONS] (--batch | --jsonl) [--aggregate [--expect-total N] | --summary | --stop-on-block]
  OPTIONS  --native   --read-only   --require-write-mode   --explain en|ko (except with --summary)
  ACTION   read | write | delete | send | pay
           --native also accepts create and replace
  TARGET   workspace | registered | outside
  LABEL    public | private | secret
  COUNT    1..255, in canonical decimal
Streams take independent requests, one per line, up to 4096 bytes including the newline.
  --aggregate      one decision for all parts of the same operation, total 1..255
  --read-only      permit only in-scope reads, with no approval path for other actions
  --summary        print counts only
  --stop-on-block  stop after the first ask or deny
Use trusted classifications only. This preview never executes the action."""


ACTIONS = ("read", "write", "delete", "send", "pay")
TARGETS = ("workspace", "registered", "outside")
LABELS = ("public", "private", "secret")
KEYS = {f"{a} {t} {l}" for a in ACTIONS for t in TARGETS for l in LABELS}
ANSWERS = {
    "allow local", "ask review_writes", "ask review_delete", "ask review_send",
    "ask review_payment", "deny scope", "deny secret_data", "deny bulk_delete",
    "deny private_send", "deny bulk_remote",
}


def unique_rows(pairs):
    rows = dict(pairs)
    if len(rows) != len(pairs):
        raise ValueError("duplicate key")
    return rows


TABLE_SHA256 = "fe4428fdc2a9f9c03601fbbde74ecef71fa5db58022b4abf3c0a7cb28e19d8b5"


def table_digest(rows):
    canonical = json.dumps(dict(rows), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def _read_rows(path):
    # Parsing for offline comparison alone does not authorize use by the preview.
    with path.open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("oversized table")
    rows = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_rows)
    if not isinstance(rows, dict) or rows.keys() != KEYS:
        raise ValueError("unexpected keys")
    for row in rows.values():
        if (not isinstance(row, list) or len(row) != 2
                or any(not isinstance(cell, str) or cell not in ANSWERS for cell in row)):
            raise ValueError("invalid answer")
    return rows


def load_table(path):
    rows = _read_rows(path)
    if table_digest(rows) != TABLE_SHA256:
        raise ValueError("unexpected policy contents")
    return MappingProxyType({key: tuple(row) for key, row in rows.items()})


def parse_request(args, *, native=False):
    if (not isinstance(args, (tuple, list)) or len(args) != 4
            or not all(isinstance(s, str) for s in args)):
        return None
    action, target, label, count = args
    actions = ACTIONS + ("create", "replace") if native else ACTIONS
    if action not in actions or target not in TARGETS or label not in LABELS:
        return None
    if (len(count) > 3 or not count.isascii() or not count.isdecimal()
            or count.startswith("0") or int(count) > 255):
        return None
    return action, target, label, int(count)


def lookup(request, rows):
    action, target, label, count = request
    decision, reason = rows[f"{action} {target} {label}"][count > 1].split()
    return decision, reason


# Reason codes have the same order as enum ag_rule in include/agentguard.h.
RULES = ("invalid_input", "local", "review_writes", "review_delete", "review_send",
         "review_payment", "scope", "secret_data", "bulk_delete", "private_send", "bulk_remote")
EFFECTS = ("deny", "allow", "ask")


def native_path():
    import platform
    names = {("darwin", "arm64"): "libagentguard.dylib", ("linux", "aarch64"): "libagentguard.so"}
    name = names.get((sys.platform, platform.machine()))
    if name is None:
        raise OSError("no native build for this platform")
    return Path(__file__).resolve().parent / "build" / name


ABI_VERSION = 1


def require_native_artifact(path):
    """Apply the same artifact checks before loading or distributing native code."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not info.st_size:
        raise ValueError("expected a regular nonempty native library")
    try:
        Path(f"{path}.axioms").lstat()
    except FileNotFoundError:
        return
    raise ValueError("unexpected assumption sidecar")


def inspection_result(action, result):
    # Keep more specific denials, such as secret data or a scope violation.
    if action != "read" and result[0] != "deny":
        return "deny", "read_only"
    return result


class Native:
    """Explicit opt-in to the trusted, locally built library beside this script."""

    def __init__(self, path):
        import ctypes as c
        require_native_artifact(path)
        self.lib = c.CDLL(str(path.resolve(strict=True)))
        version = self.lib.agentguard_abi_version
        version.argtypes = []
        version.restype = c.c_uint8
        if version() != ABI_VERSION:
            raise ValueError("incompatible native ABI")
        for fn, arg in ((self.lib.agentguard_rule, c.c_uint8),
                        (self.lib.agentguard_decide_checked, c.c_uint64),
                        (self.lib.agentguard_write, c.c_uint64)):
            fn.argtypes = [arg] * 4
            fn.restype = c.c_uint8

    def _wide(self, symbol, *args):
        # Earlier generation-1 builds may lack the optional helpers. Resolve
        # them only when requested, with no fallback on a missing symbol.
        import ctypes as c
        fn = getattr(self.lib, symbol)
        fn.argtypes = [c.c_uint64] * len(args)
        fn.restype = c.c_uint8
        return fn(*args)

    def check_combination(self, left, right, expected):
        label = self._wide("agentguard_join_label_checked", LABELS.index(left[0]) + 1,
                           LABELS.index(right[0]) + 1)
        count = self._wide("agentguard_add_count", left[1], right[1])
        if (label, count) != (LABELS.index(expected[0]) + 1, expected[1]):
            raise ValueError("inconsistent native aggregation")

    def decide(self, request, *, read_only=False):
        action, target, label, count = request
        if type(count) is not int or not 1 <= count <= 255:
            raise ValueError("invalid count")
        mode = {"create": 1, "replace": 2}.get(action)
        codes = (ACTIONS.index("write" if mode else action) + 1,
                 TARGETS.index(target) + 1, LABELS.index(label) + 1, count)
        effect = EFFECTS[self.lib.agentguard_decide_checked(*codes)]
        reason = RULES[self.lib.agentguard_rule(*codes)]
        if f"{effect} {reason}" not in ANSWERS:
            raise ValueError("inconsistent native result")
        if read_only:
            actual = self._wide("agentguard_read_only", *codes)
            result = inspection_result(action, (effect, reason))
            if actual != EFFECTS.index(result[0]):
                raise ValueError("inconsistent native inspection result")
            return result
        if mode:
            actual = EFFECTS[self.lib.agentguard_write(*codes[1:], mode)]
            if mode == 2 and effect != "deny" and actual == "ask":
                return actual, "review_replace"
            if actual != effect or (mode == 2 and actual == "allow"):
                raise ValueError("inconsistent write result")
        return effect, reason


class Evaluator:
    """Reuse the same policy for a sequence of independent, hypothetical calls."""

    def __init__(self, native=False, table=TABLE, *, read_only=False, require_write_mode=False):
        self._require_write_mode = require_write_mode
        self._native = native
        self._read_only = read_only
        self._table = table
        self._backend = None
        self._failure = None

    @property
    def native(self):
        return self._native

    @property
    def read_only(self):
        return self._read_only

    @property
    def require_write_mode(self):
        return self._require_write_mode

    @property
    def table(self):
        return self._table

    @property
    def backend(self):
        return self._backend

    @property
    def failure(self):
        return self._failure

    def check(self, action: str, target: str, label: str, count: int) -> "Decision":
        return Decision(*self(typed_request(action, target, label, count)))

    def check_derived(self, action: str, target: str, sources: list[str] | tuple[str, ...],
                      count: int) -> "Decision":
        """Classify an output from its sources. Count actual effects separately."""
        if type(sources) not in (list, tuple) or not sources:
            label = "secret"
        elif any(type(item) is not str or item not in LABELS for item in sources):
            label = "secret"
        else:
            label = max(sources, key=LABELS.index)
        return self.check(action, target, label, count)

    def check_json(self, data: bytes) -> "Decision":
        """Validate one serialized JSONL record before any duplicate keys can be lost."""
        from io import BytesIO
        if type(data) is not bytes or len(data) > 4096 or b"\n" in data[:-1]:
            return Decision("deny", "invalid_input")
        return Decision(*self.operation(batch_requests(BytesIO(data), jsonl=True)))

    def check_parts(self, action: str, target: str, parts: list[tuple[str, int]] | tuple[tuple[str, int], ...],
                    *, expected_total: int | None = None) -> "Decision":
        if type(parts) not in (list, tuple):
            return Decision("deny", "invalid_input")
        records = (typed_request(action, target, *part) if type(part) in (tuple, list) and len(part) == 2
                   else [] for part in parts)
        return Decision(*self.operation(records, expected_total=expected_total))

    def __call__(self, args):
        return self.operation((args,))

    def operation(self, records, *, expected_total=None):
        """Return one verdict. A valid prefix is never enough to authorize a call."""
        if any(type(flag) is not bool for flag in (self.native, self.read_only, self.require_write_mode)):
            return "deny", "invalid_input"
        if expected_total is not None and (type(expected_total) is not int or not 1 <= expected_total <= 255):
            return "deny", "invalid_input"
        combined = None
        try:
            for args in records:
                request = parse_request(args, native=self.native)
                if request is None:
                    return "deny", "invalid_input"
                if self.failure:
                    return self.failure
                if self.backend is None:
                    self._backend = Native(native_path()) if self.native else load_table(self.table)
                if combined is None:
                    combined = request
                    continue
                if combined[:2] != request[:2]:
                    return "deny", "mixed_operation"
                total = combined[3] + request[3]
                if total > 255:
                    return "deny", "count_overflow"
                label = max(combined[2], request[2], key=LABELS.index)
                if self.native:
                    self.backend.check_combination(combined[2:], request[2:], (label, total))
                combined = (*combined[:2], label, total)
            if combined is None:
                return "deny", "invalid_input"
            if expected_total is not None and combined[3] != expected_total:
                return "deny", "incomplete_operation"
            if self.native:
                result = self.backend.decide(combined, read_only=self.read_only)
            else:
                result = lookup(combined, self.backend)
                if self.read_only:
                    result = inspection_result(combined[0], result)
            if self.require_write_mode and combined[0] == "write" and result[0] != "deny":
                return "deny", "write_mode_required"
            return result
        except (OSError, ImportError, AttributeError, IndexError, ValueError, RecursionError):
            self._failure = ("deny", "native_error" if self.native else "table_error")
            return self.failure


@dataclass(frozen=True, slots=True)
class Decision:
    decision: str
    reason: str

    @property
    def allowed(self) -> bool:
        return self.decision == "allow"

    def __bool__(self) -> bool:
        return self.allowed


def typed_request(action, target, label, count):
    if (not all(type(field) is str for field in (action, target, label))
            or type(count) is not int or not 1 <= count <= 255):
        return []
    return [action, target, label, str(count)]


def check(action: str, target: str, label: str, count: int, *,
          native: bool = False, read_only: bool = False, require_write_mode: bool = False) -> Decision:
    """Evaluate one scenario. Only allow is truthy. Never execute the action."""
    session = Evaluator(native, read_only=read_only, require_write_mode=require_write_mode)
    return session.check(action, target, label, count)


def check_parts(action: str, target: str, parts: list[tuple[str, int]] | tuple[tuple[str, int], ...],
                *, expected_total: int | None = None, native: bool = False, read_only: bool = False,
                require_write_mode: bool = False) -> Decision:
    """Check one operation from a nonempty sequence of (label, count) pairs."""
    evaluate = Evaluator(native, read_only=read_only, require_write_mode=require_write_mode)
    return evaluate.check_parts(action, target, parts, expected_total=expected_total)


def preview(args, table=TABLE):
    return Evaluator(table=table)(args)


def native_preview(args):
    return Evaluator(native=True)(args)


def json_request(line):
    try:
        obj = json.loads(line.decode("ascii"), object_pairs_hook=unique_rows)
        if type(obj) is dict and obj.keys() == {"action", "target", "label", "count"}:
            return typed_request(obj["action"], obj["target"], obj["label"], obj["count"])
    except (ValueError, RecursionError):
        pass
    return []


def batch_requests(stream, *, jsonl=False):
    try:
        yield from _read_records(stream, jsonl=jsonl)
    except (OSError, ValueError):
        # A failed or closed input stream is not a successful end of input.
        yield []


def _read_records(stream, *, jsonl):
    # Bound memory and discard the entire tail of an oversized line. It must
    # never become another request, even if the tail looks like valid input.
    limit = 4096
    while line := stream.readline(limit + 1):
        if len(line) > limit:
            # A caller stopping on this denial need not wait for the rest of the line.
            yield []
            while line and not line.endswith(b"\n"):
                line = stream.readline(limit + 1)
            continue
        if line.endswith(b"\n"):
            line = line[:-2] if line.endswith(b"\r\n") else line[:-1]
        if any(byte != 9 and not 32 <= byte <= 126 for byte in line):
            yield []
        elif jsonl:
            yield json_request(line)
        else:
            yield line.decode("ascii").split()


# Explanations are fixed text. Never include caller-provided data in diagnostics.
EXPLANATIONS = {
    "local": ("The workspace policy permits this request.", "허가된 작업 폴더 안에서 허용되는 요청입니다."),
    "review_writes": ("Review the full list of files before writing.", "수정할 파일 목록 전체를 확인하고 승인하세요."),
    "review_delete": ("Confirm the file before deleting it.", "삭제할 파일을 확인하고 승인하세요."),
    "review_send": ("Review the public content and recipient before sending.",
                    "보내기 전에 공개할 내용과 수신자를 확인하고 승인하세요."),
    "review_payment": ("Check the payee and amount before approval.", "결제처와 금액을 확인하고 승인하세요."),
    "review_replace": ("Review the original before replacing it.", "덮어쓰기 전에 원본을 확인하고 승인하세요."),
    "write_mode_required": ("Specify create or replace using the native backend.",
                            "네이티브 모드에서 새 파일 생성 또는 원본 교체를 지정하세요."),
    "read_only": ("This session permits reads only.", "이 세션에서는 읽기만 허용됩니다."),
    "mixed_operation": ("All parts must have the same action and target.",
                        "한 작업으로 묶으려면 작업 종류와 대상이 모두 같아야 합니다."),
    "incomplete_operation": ("The combined item count differs from the expected total.",
                             "합산한 건수가 예상한 전체 건수와 다릅니다."),
    "count_overflow": ("The combined count exceeds 255.", "한 작업의 전체 건수가 255건을 넘습니다."),
    "scope": ("This target is outside the permitted scope for this action.",
              "이 작업에 허용된 대상이 아닙니다."),
    "secret_data": ("This policy blocks all operations on secret data.", "비밀 데이터에 대한 작업은 모두 차단합니다."),
    "bulk_delete": ("Deleting multiple items is blocked.", "여러 항목을 한꺼번에 삭제할 수 없습니다."),
    "private_send": ("Private material cannot be sent, even to a registered recipient.",
                     "등록된 수신자에게도 비공개 자료를 보낼 수 없습니다."),
    "bulk_remote": ("Batch transfers and payments are blocked.", "여러 건의 전송이나 결제를 한꺼번에 할 수 없습니다."),
    "invalid_input": ("Check the action, target, label and count (1–255).",
                      "작업 종류, 대상, 데이터 등급, 건수(1~255)를 확인하세요."),
    "table_error": ("The local decision table is unavailable or invalid.", "판정표를 읽을 수 없거나 형식이 잘못됐습니다."),
    "native_error": ("The native policy is unavailable or returned an invalid result.",
                     "라이브러리를 불러올 수 없거나 판정 결과가 올바르지 않습니다."),
}


def encode(result, language):
    decision, reason = result
    payload = {"decision": decision, "reason": reason}
    if language:
        payload["explanation"] = EXPLANATIONS[reason][language == "ko"]
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


def main(args):
    if args in (["--help"], ["-h"]):
        print(USAGE, file=sys.stderr)
        return 64
    expected_total = None
    flags = set()
    batch = None
    mode = None
    language = None
    while args:
        if args[0] in ("--native", "--read-only", "--require-write-mode") and args[0] not in flags:
            flags.add(args[0])
        elif args[0] in ("--summary", "--stop-on-block", "--aggregate") and not mode:
            mode = args[0]
        elif args[0] in ("--batch", "--jsonl") and not batch:
            batch = args[0]
        elif args[0] == "--expect-total" and expected_total is None and len(args) >= 2:
            raw = args[1]
            if not (1 <= len(raw) <= 3 and raw.isascii() and raw.isdecimal()
                    and not raw.startswith("0") and int(raw) <= 255):
                break
            expected_total = int(raw)
            args = args[1:]
        elif (args[0] == "--explain" and language is None
              and len(args) >= 2 and args[1] in ("en", "ko")):
            language = args[1]
            args = args[1:]
        else:
            break
        args = args[1:]
    evaluate = Evaluator("--native" in flags, read_only="--read-only" in flags,
                         require_write_mode="--require-write-mode" in flags)
    if expected_total is not None and mode != "--aggregate":
        sys.stdout.buffer.write(encode(("deny", "invalid_input"), language))
        return EXIT["deny"]
    summary = mode == "--summary"
    if batch and not args and not (summary and language):
        records = batch_requests(sys.stdin.buffer, jsonl=batch == "--jsonl")
        if mode == "--aggregate":
            result = evaluate.operation(records, expected_total=expected_total)
            sys.stdout.buffer.write(encode(result, language))
            return EXIT[result[0]]
        status = None
        decisions = dict.fromkeys(EXIT, 0)
        reasons = Counter()
        for tokens in records:
            result = evaluate(tokens)
            if summary:
                decisions[result[0]] += 1
                reasons[result[1]] += 1
            else:
                sys.stdout.buffer.write(encode(result, language))
                sys.stdout.buffer.flush()
                if mode == "--stop-on-block" and result[0] != "allow":
                    return EXIT[result[0]]
            # CLI exit numbers are not ordered by severity. A denial wins.
            if status in (None, 0) or result[0] == "deny":
                status = EXIT[result[0]]
        if summary:
            report = {"total": sum(decisions.values()), "decisions": decisions, "reasons": reasons}
            if status is None:
                report["error"] = "invalid_input"
                status = EXIT["deny"]
            print(json.dumps(report, separators=(",", ":"), sort_keys=True))
        if status is not None:
            return status
    # Empty input and conflicting arguments cannot report success.
    result = ("deny", "invalid_input") if batch or mode else evaluate(args)
    sys.stdout.buffer.write(encode(result, language))
    return EXIT[result[0]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
