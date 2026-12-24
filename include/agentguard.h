#ifndef AGENTGUARD_H
#define AGENTGUARD_H
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define AG_ABI_VERSION 1
uint8_t agentguard_abi_version(void);

enum ag_action { AG_READ = 1, AG_WRITE, AG_DELETE, AG_SEND, AG_PAY };
enum ag_target { AG_WORKSPACE = 1, AG_REGISTERED, AG_OUTSIDE };
enum ag_label  { AG_PUBLIC = 1, AG_PRIVATE, AG_SECRET };
enum ag_write_mode { AG_CREATE_ONLY = 1, AG_REPLACE = 2 };
enum ag_effect { AG_DENY = 0, AG_ALLOW = 1, AG_ASK = 2 };
enum ag_rule {
    AG_INVALID = 0, AG_LOCAL, AG_REVIEW_WRITES, AG_REVIEW_DELETE, AG_REVIEW_SEND,
    AG_REVIEW_PAYMENT, AG_SCOPE, AG_SENSITIVE, AG_BULK_DELETE, AG_PRIVATE_SEND,
    AG_BULK_REMOTE
};

/* Validate wide inputs BEFORE converting to bytes. Count is 1 through 255.
   Only AG_ALLOW may proceed. AG_ASK suspends execution for external review. */
/* Use AG_CREATE_ONLY only with a host operation that cannot replace an existing file. */
uint8_t agentguard_write(uint64_t target, uint64_t label, uint64_t count, uint64_t mode);
/* Same currency, integer minor units. Only AG_DENY or AG_ASK can result. */
uint8_t agentguard_payment(uint64_t target, uint64_t label, uint64_t count, uint64_t amount, uint64_t limit);
/* Review both endpoints together. Source and destination are ag_target codes. */
uint8_t agentguard_move(uint64_t source, uint64_t destination, uint64_t label,
                        uint64_t count, uint64_t mode);
/* Both parts must refer to the same action and target. */
uint8_t agentguard_decide_parts(uint64_t action, uint64_t target,
    uint64_t a_label, uint64_t a_count, uint64_t b_label, uint64_t b_count);
/* Inspection hosts pass the actual requested action. No escalation to review. */
uint8_t agentguard_read_only(uint64_t action, uint64_t target, uint64_t label, uint64_t count);
uint8_t agentguard_decide_checked(uint64_t action, uint64_t target, uint64_t label, uint64_t count);
uint8_t agentguard_decide(uint8_t action, uint8_t target, uint8_t label, uint8_t count);
/* Returns an ag_rule, never an ag_effect. Oversized fields return AG_INVALID. */
uint8_t agentguard_rule_checked(uint64_t action, uint64_t target, uint64_t label, uint64_t count);
uint8_t agentguard_rule(uint8_t action, uint8_t target, uint8_t label, uint8_t count);
uint8_t agentguard_effect(uint8_t rule);
/* Use the checked forms before narrowing host classifications or verdicts. */
uint8_t agentguard_join_label_checked(uint64_t left, uint64_t right);
uint8_t agentguard_merge_checked(uint64_t left, uint64_t right);
uint8_t agentguard_join_label(uint8_t left, uint8_t right);
/* Fold nonempty parts from the first count. Zero propagates an invalid total. */
uint8_t agentguard_add_count(uint64_t left, uint64_t right);
uint8_t agentguard_merge(uint8_t left, uint8_t right);

#ifdef __cplusplus
}
#endif
#endif
