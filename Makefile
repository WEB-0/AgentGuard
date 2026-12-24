PYTHON ?= python3
VERSION ?= dev
ROOT := .toolchain
PROVER := $(ROOT)/src/rattle/bootstrap/macos/prove_macos.py
PROVE = $(PYTHON) -B $(PROVER) --rattle $(ROOT)/rattle \
        --threads 4 --crate-name agentguard --crate-type cdylib --proof Lib.antt=proofs/Lib.antt
MAC := build/libagentguard.dylib
LINUX := build/libagentguard.so

.PHONY: test package-preview check-packages package check-native example check-toolchain bootstrap prove verify full negative linux snapshot FORCE
test:
	$(PYTHON) -I -m unittest discover -s tests -v

check-native:
	CC="$(CC)" $(PYTHON) -I tools/check_native.py

bootstrap: check-toolchain

check-toolchain: $(ROOT)/rattle
	$(PYTHON) -I tools/check_toolchain.py "$(ROOT)"

$(ROOT)/rattle:
	sh tools/bootstrap.sh

prove: $(MAC)

# Always check the current policy, even with newer artifacts from another branch.
FORCE:

$(MAC): src/policy.rt proofs/Lib.antt check-toolchain FORCE
	$(PYTHON) -I tools/verified_build.py $@ $(PROVE) --target arm64-macos --soname @rpath/libagentguard.dylib $<

linux: $(LINUX)

$(LINUX): src/policy.rt proofs/Lib.antt check-toolchain FORCE
	$(PYTHON) -I tools/verified_build.py $@ $(PROVE) --target aarch64-linux --soname libagentguard.so $<

build/matrix: tests/matrix.c include/agentguard.h $(MAC)
	$(CC) -O3 -std=c17 -Wall -Wextra -Werror -Iinclude $< $(MAC) -Wl,-rpath,@executable_path -o $@

example: examples/review.c include/agentguard.h $(MAC)
	$(CC) -std=c17 -Wall -Wextra -Werror -Iinclude $< $(MAC) -Wl,-rpath,@executable_path -o build/review-c
	./build/review-c
	$(CXX) -std=c++17 -Wall -Wextra -Werror -Iinclude -x c++ $< -x none $(MAC) -Wl,-rpath,@executable_path -o build/review-cpp
	./build/review-cpp

negative: $(MAC)
	@$(PYTHON) -I tests/mutations.py $(PROVE)

snapshot: $(MAC)
	$(PYTHON) -I tools/snapshot.py $(MAC) --write policy.json

verify: test build/matrix example negative
	./build/matrix
	$(PYTHON) -I tests/native_cli.py
	$(PYTHON) -I tools/scenarios.py --native examples/scenarios.txt
	$(PYTHON) -I tools/snapshot.py $(MAC) --check policy.json

package-preview: test
	$(PYTHON) -I tools/packages.py --preview-only --version "$(VERSION)"
	$(PYTHON) -I tools/check_packages.py --preview-only --version "$(VERSION)"

package: verify
	$(PYTHON) -I tools/packages.py --version "$(VERSION)"
	$(PYTHON) -I tools/check_packages.py --version "$(VERSION)"

check-packages:
	$(PYTHON) -I tools/check_packages.py --version "$(VERSION)"

full: verify
	./build/matrix --full

.DELETE_ON_ERROR:
.NOTPARALLEL:
