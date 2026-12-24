PYTHON ?= python3
ROOT := .toolchain
PROVER := $(ROOT)/src/rattle/bootstrap/macos/prove_macos.py
PROVE = $(PYTHON) -B $(PROVER) --rattle $(ROOT)/rattle --work build/proofs \
        --threads 4 --crate-name agentguard --crate-type cdylib --proof Lib.antt=proofs/Lib.antt
MAC := build/libagentguard.dylib
LINUX := build/libagentguard.so

.PHONY: test bootstrap prove verify full negative linux snapshot FORCE
test:
	$(PYTHON) -I -m unittest discover -s tests -v

bootstrap: $(ROOT)/rattle

$(ROOT)/rattle:
	sh tools/bootstrap.sh

prove: $(MAC)

# Always check the current policy, even with newer artifacts from another branch.
FORCE:

$(MAC): src/policy.rt proofs/Lib.antt $(ROOT)/rattle FORCE
	$(PYTHON) -I tools/verified_build.py $@ $(PROVE) --target arm64-macos --soname @rpath/libagentguard.dylib $<

linux: $(LINUX)

$(LINUX): src/policy.rt proofs/Lib.antt $(ROOT)/rattle FORCE
	$(PYTHON) -I tools/verified_build.py $@ $(PROVE) --target aarch64-linux --soname libagentguard.so $<

build/matrix: tests/matrix.c include/agentguard.h $(MAC)
	$(CC) -O3 -std=c17 -Wall -Wextra -Werror -Iinclude $< $(MAC) -Wl,-rpath,@executable_path -o $@

negative: $(MAC)
	@$(PYTHON) -I tests/mutations.py $(PROVE)

snapshot: $(MAC)
	$(PYTHON) -I tools/snapshot.py $(MAC) >build/policy.json
	mv build/policy.json policy.json

verify: test build/matrix negative
	./build/matrix
	$(PYTHON) -I tests/native_cli.py
	$(PYTHON) -I tools/snapshot.py $(MAC) >build/check.json
	diff -u policy.json build/check.json

full: verify
	./build/matrix --full

.DELETE_ON_ERROR:
.NOTPARALLEL:
