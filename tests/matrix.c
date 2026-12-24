// Exercise the native ABI independently of AnTT. Each row gives the expected
// reason for one item and for a batch. Unlisted combinations default to zero.
#include "agentguard.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

static const uint8_t matrix[6][4][4][2] = {
    [AG_READ] = {
        [AG_WORKSPACE] = {{0}, {1,1}, {1,1}, {7,7}},
        [AG_REGISTERED] = {{0}, {6,6}, {6,6}, {7,7}},
        [AG_OUTSIDE] = {{0}, {6,6}, {6,6}, {7,7}},
    },
    [AG_WRITE] = {
        [AG_WORKSPACE] = {{0}, {1,2}, {1,2}, {7,7}},
        [AG_REGISTERED] = {{0}, {6,6}, {6,6}, {7,7}},
        [AG_OUTSIDE] = {{0}, {6,6}, {6,6}, {7,7}},
    },
    [AG_DELETE] = {
        [AG_WORKSPACE] = {{0}, {3,8}, {3,8}, {7,7}},
        [AG_REGISTERED] = {{0}, {6,6}, {6,6}, {7,7}},
        [AG_OUTSIDE] = {{0}, {6,6}, {6,6}, {7,7}},
    },
    [AG_SEND] = {
        [AG_WORKSPACE] = {{0}, {6,6}, {6,6}, {7,7}},
        [AG_REGISTERED] = {{0}, {4,10}, {9,9}, {7,7}},
        [AG_OUTSIDE] = {{0}, {6,6}, {6,6}, {7,7}},
    },
    [AG_PAY] = {
        [AG_WORKSPACE] = {{0}, {6,6}, {6,6}, {7,7}},
        [AG_REGISTERED] = {{0}, {5,10}, {5,10}, {7,7}},
        [AG_OUTSIDE] = {{0}, {6,6}, {6,6}, {7,7}},
    },
};
static const uint8_t effects[256] = {
    [AG_LOCAL] = AG_ALLOW, [AG_REVIEW_WRITES] = AG_ASK, [AG_REVIEW_DELETE] = AG_ASK,
    [AG_REVIEW_SEND] = AG_ASK, [AG_REVIEW_PAYMENT] = AG_ASK
};

// Hosts may regroup parts across workers. A veto, a secret or an invalid
// total must survive both left and right folds, including unknown codes.
static int check_folds(void) {
    for (unsigned x = 0; x < 256; ++x)
    for (unsigned y = 0; y < 256; ++y) {
        uint8_t sum = agentguard_add_count(x, y);
        uint8_t label = agentguard_join_label(x, y);
        uint8_t effect = agentguard_merge(x, y);
        if (sum != agentguard_add_count(y, x) || label != agentguard_join_label(y, x) ||
            effect != agentguard_merge(y, x)) {
            fprintf(stderr, "Asymmetric fold at %u,%u\n", x, y);
            return 1;
        }
        for (unsigned z = 0; z < 256; ++z) {
            if (agentguard_add_count(sum, z) != agentguard_add_count(x, agentguard_add_count(y, z)) ||
                agentguard_join_label(label, z) != agentguard_join_label(x, agentguard_join_label(y, z)) ||
                agentguard_merge(effect, z) != agentguard_merge(x, agentguard_merge(y, z))) {
                fprintf(stderr, "Regrouping changed result at %u,%u,%u\n", x, y, z);
                return 1;
            }
        }
    }
    puts("16777216 byte triples passed composition checks");
    return 0;
}

int main(int argc, char **argv) {
    if (agentguard_abi_version() != AG_ABI_VERSION) {
        fprintf(stderr, "Library and header ABI versions differ\n");
        return 1;
    }
    int full = argc == 2 && strcmp(argv[1], "--full") == 0;
    if (argc != 1 && !full) return 2;
    if (!full && check_folds()) return 1;
    for (unsigned i = 0; i < 256; ++i) {
        if (agentguard_effect(i) != effects[i]) {
            fprintf(stderr, "Unexpected effect for rule %u\n", i);
            return 1;
        }
    }
    for (unsigned left = 0; left < 256; ++left)
    for (unsigned right = 0; right < 256; ++right) {
        unsigned sum = left + right;
        unsigned count = left && right && sum <= 255 ? sum : 0;
        if (agentguard_add_count(left, right) != count) {
            fprintf(stderr, "Count mismatch for %u and %u\n", left, right);
            return 1;
        }
        unsigned label = AG_SECRET, effect = AG_DENY;
        if (left >= AG_PUBLIC && left <= AG_SECRET && right >= AG_PUBLIC && right <= AG_SECRET)
            label = left > right ? left : right;
        if (left >= AG_ALLOW && left <= AG_ASK && right >= AG_ALLOW && right <= AG_ASK)
            effect = left > right ? left : right;
        if (agentguard_join_label_checked(left, right) != label ||
            agentguard_merge_checked(left, right) != effect ||
            agentguard_join_label(left, right) != label || agentguard_merge(left, right) != effect) {
            fprintf(stderr, "Composition mismatch for %u and %u\n", left, right);
            return 1;
        }
    }
    if (agentguard_add_count(UINT64_MAX, 2) != 0 ||
        agentguard_add_count(1, UINT64_MAX) != 0 ||
        agentguard_add_count(agentguard_add_count(254, 2), 1) != 0 ||
        agentguard_decide(AG_DELETE, AG_WORKSPACE, AG_PUBLIC,
                          agentguard_add_count(1, 1)) != AG_DENY) {
        fprintf(stderr, "Batch aggregation did not preserve denial\n");
        return 1;
    }
    const uint64_t parts[] = {0, 1, 2, 127, 128, 254, 255, 256, 257, UINT64_MAX};
    const uint64_t labels[] = {0, AG_PUBLIC, AG_PRIVATE, AG_SECRET, 4, 257, UINT64_MAX};
    for (unsigned a = 0; a <= 6; ++a)
    for (unsigned t = 0; t <= 4; ++t)
    for (size_t i = 0; i < sizeof parts / sizeof parts[0]; ++i)
    for (size_t j = 0; j < sizeof parts / sizeof parts[0]; ++j)
    for (size_t x = 0; x < sizeof labels / sizeof labels[0]; ++x)
    for (size_t y = 0; y < sizeof labels / sizeof labels[0]; ++y) {
        uint64_t l = labels[x], r = labels[y], m = parts[i], n = parts[j];
        unsigned expected = AG_DENY;
        if (t == AG_WORKSPACE && l >= 1 && l <= 2 && r >= 1 && r <= 2 &&
            m > 0 && m < 255 && n > 0 && n <= 255 - m) {
            if (a == AG_READ) expected = AG_ALLOW;
            if (a == AG_WRITE) expected = AG_ASK;
        }
        if (agentguard_decide_parts(a, t, l, m, r, n) != expected) {
            fprintf(stderr, "Parts mismatch at %u,%u labels[%zu,%zu] parts[%zu,%zu]\n", a,t,x,y,i,j);
            return 1;
        }
    }
    const uint64_t amounts[] = {0, 1, 99, 100, 101, UINT64_MAX};
    for (size_t i = 0; i < sizeof amounts / sizeof amounts[0]; ++i)
    for (size_t j = 0; j < sizeof amounts / sizeof amounts[0]; ++j)
    for (unsigned t = 0; t <= 4; ++t)
    for (unsigned l = 0; l <= 4; ++l)
    for (unsigned n = 0; n <= 3; ++n) {
        uint64_t amount = amounts[i], limit = amounts[j];
        unsigned expected = t == AG_REGISTERED && (l == AG_PUBLIC || l == AG_PRIVATE) &&
                            n == 1 && amount && amount <= limit ? AG_ASK : AG_DENY;
        if (agentguard_payment(t, l, n, amount, limit) != expected) {
            fprintf(stderr, "Payment mismatch at %u,%u,%u amounts[%zu,%zu]\n", t,l,n,i,j);
            return 1;
        }
    }
    // Include codes whose low byte would look like a valid target or mode.
    const uint64_t fields[] = {0, 1, 2, 3, 4, 255, 257, UINT64_MAX};
    const size_t width = sizeof fields / sizeof fields[0];
    for (size_t a = 0; a < width; ++a)
    for (size_t b = 0; b < width; ++b)
    for (size_t c = 0; c < width; ++c)
    for (size_t d = 0; d < width; ++d)
    for (size_t e = 0; e < width; ++e) {
        uint64_t src = fields[a], dst = fields[b], label = fields[c], n = fields[d], mode = fields[e];
        unsigned expected = src == AG_WORKSPACE && dst == AG_WORKSPACE && n == 1 &&
                            (label == AG_PUBLIC || label == AG_PRIVATE) &&
                            (mode == AG_CREATE_ONLY || mode == AG_REPLACE) ? AG_ASK : AG_DENY;
        if (agentguard_move(src, dst, label, n, mode) != expected) {
            fprintf(stderr, "Move mismatch at fields[%zu,%zu,%zu,%zu,%zu]\n", a,b,c,d,e);
            return 1;
        }
    }
    // The stricter write API may only add restrictions to a normal write.
    for (unsigned t = 0; t <= 4; ++t)
    for (unsigned l = 0; l <= 4; ++l)
    for (unsigned n = 0; n <= 256; ++n)
    for (unsigned mode = 0; mode <= 3; ++mode) {
        unsigned base = agentguard_decide_checked(AG_WRITE, t, l, n);
        unsigned expected = AG_DENY;
        if (mode == AG_CREATE_ONLY) expected = base;
        if (mode == AG_REPLACE && base != AG_DENY) expected = AG_ASK;
        if (agentguard_write(t, l, n, mode) != expected) {
            fprintf(stderr, "Write mismatch at (%u,%u,%u,%u)\n", t,l,n,mode);
            return 1;
        }
    }
    const uint64_t oversized[] = {256, 257, 258, 65537, UINT32_MAX, UINT64_MAX};
    for (size_t i = 0; i < sizeof oversized / sizeof oversized[0]; ++i) {
        uint64_t v = oversized[i];
        if (agentguard_rule_checked(v, 1, 1, 1) != AG_INVALID ||
            agentguard_rule_checked(1, v, 1, 1) != AG_INVALID ||
            agentguard_rule_checked(1, 1, v, 1) != AG_INVALID ||
            agentguard_rule_checked(1, 1, 1, v) != AG_INVALID ||
            agentguard_read_only(v, 1, 1, 1) != AG_DENY ||
            agentguard_read_only(1, v, 1, 1) != AG_DENY ||
            agentguard_read_only(1, 1, v, 1) != AG_DENY ||
            agentguard_read_only(1, 1, 1, v) != AG_DENY ||
            agentguard_join_label_checked(v, AG_PUBLIC) != AG_SECRET ||
            agentguard_join_label_checked(AG_PUBLIC, v) != AG_SECRET ||
            agentguard_merge_checked(v, AG_ALLOW) != AG_DENY ||
            agentguard_merge_checked(AG_ASK, v) != AG_DENY ||
            agentguard_write(1, 1, 1, v) != AG_DENY ||
            agentguard_decide_checked(v, 1, 1, 1) != AG_DENY ||
            agentguard_decide_checked(1, v, 1, 1) != AG_DENY ||
            agentguard_decide_checked(1, 1, v, 1) != AG_DENY ||
            agentguard_decide_checked(2, 1, 1, v) != AG_DENY) {
            fprintf(stderr, "Wide input was accepted at %" PRIu64 "\n", v);
            return 1;
        }
    }
    uint64_t cases = 0, totals[3] = {0};
    for (unsigned a = 0; a <= (full ? 255u : 6u); ++a)
    for (unsigned t = 0; t <= (full ? 255u : 4u); ++t)
    for (unsigned l = 0; l <= (full ? 255u : 4u); ++l)
    for (unsigned n = 0; n <= 255; ++n) {
        unsigned expected = a < 6 && t < 4 && l < 4 && n ? matrix[a][t][l][n > 1] : 0;
        unsigned rule = agentguard_rule(a, t, l, n);
        unsigned effect = agentguard_decide(a, t, l, n);
        unsigned inspect = a == AG_READ ? effects[expected] : AG_DENY;
        if (!full && agentguard_read_only(a, t, l, n) != inspect) {
            fprintf(stderr, "Inspection mismatch at (%u,%u,%u,%u)\n", a,t,l,n);
            return 1;
        }
        if (!full && (agentguard_decide_checked(a, t, l, n) != effect ||
                      agentguard_rule_checked(a, t, l, n) != expected)) {
            fprintf(stderr, "Wide input mismatch at (%u,%u,%u,%u)\n", a,t,l,n);
            return 1;
        }
        if (rule != expected || effect != effects[expected]) {
            fprintf(stderr, "Mismatch at (%u,%u,%u,%u), rule %u/%u, effect %u/%u\n",
                    a,t,l,n,rule,expected,effect,effects[expected]);
            return 1;
        }
        ++totals[effect];
        ++cases;
    }
    printf("%" PRIu64 " requests, %" PRIu64 " allow, %" PRIu64 " ask, %" PRIu64 " deny\n",
           cases, totals[AG_ALLOW], totals[AG_ASK], totals[AG_DENY]);
    return 0;
}
