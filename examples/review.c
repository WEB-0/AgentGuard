/* A document review dry run. In production the host must resolve the real
   resource, derive labels and enforce create-only writes at the point of use. */
#include "agentguard.h"
#include <stdio.h>

static int expect(const char *scenario, uint8_t actual, uint8_t expected) {
    const char *outcome = "stop";
    switch (actual) {
    case AG_ALLOW: outcome = "allow"; break;
    case AG_ASK: outcome = "pause for review"; break;
    case AG_DENY: break;
    default: return 1;
    }
    printf("%s -> %s\n", scenario, outcome);
    return actual != expected;
}

int main(void) {
    if (agentguard_abi_version() != AG_ABI_VERSION) return 1;
    uint8_t label = agentguard_join_label_checked(AG_PUBLIC, AG_PRIVATE);
    uint8_t draft = agentguard_write(AG_WORKSPACE, label, 1, AG_CREATE_ONLY);
    uint8_t original = agentguard_write(AG_WORKSPACE, label, 1, AG_REPLACE);
    uint8_t inspection = agentguard_read_only(AG_WRITE, AG_WORKSPACE, label, 1);
    uint8_t sharing = agentguard_decide_checked(AG_SEND, AG_REGISTERED, label, 1);
    uint8_t removal = agentguard_decide_parts(AG_DELETE, AG_WORKSPACE, AG_PUBLIC, 1, label, 1);

    return expect("Create a new draft", draft, AG_ALLOW) ||
           expect("Replace the original", original, AG_ASK) ||
           expect("Create during inspection", agentguard_merge_checked(draft, inspection), AG_DENY) ||
           expect("Send a draft with private notes", sharing, AG_DENY) ||
           expect("Delete both versions", removal, AG_DENY);
}
