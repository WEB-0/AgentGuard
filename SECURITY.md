# Security boundaries

AgentGuard evaluates classifications. A result is meaningful only if the trusted host controls every route to execution. The library is experimental and has not been independently audited.

## Before calling the library

1. Validate the complete, typed request and reject unsupported tools. A shell command is never a file read just because the model describes it as one.
2. Resolve the actual resource under host control. Check authorized project roots, links, redirects and destinations. Ensure execution uses the same resource you checked. A string prefix is insufficient.
3. Track data provenance. Include inherited labels from prompts, files, logs and generated results. Use the most restrictive label across all inputs. Treat uncertainty as secret. A payment may contain metadata only. Handle credentials in a separate service.
4. Count the full set of effects. Recursive deletes, globs and repeated calls need host-side accounting. Reject zero, unknown and out-of-range values before narrowing them to bytes.
5. Treat the library, executable and preview table as trusted local files. Keep them outside the agent's writable workspace.

For `check_parts` and `--aggregate`, bind every part to the same resolved target before submitting it. Identical target classifications alone cannot establish identity. Verify that the producer completed successfully and supplied the entire operation before using a verdict. EOF can also follow a partial transfer. Separate invocations share no state.

The trusted host selects `read_only`, the backend and aggregation mode. Keep these settings separate from request data. Apply read-only access controls at execution time.

## After a decision

- Only an explicit native `AG_ALLOW` can proceed through the remaining host controls. Any error, malformed result, timeout, or missing check must stop execution.
- On `AG_ASK`, pause. Show the exact operation to an authorized human through a trusted UI. Bind their decision to a single use, an expiry and the exact scope, recipient, amount and content. Re-evaluate any change. Never accept a model-supplied approval.
- On `AG_DENY`, stop. The v1 engine provides no override.
- Enforce independent file permissions, process isolation, network restrictions and spending controls. Avoid recording secrets in diagnostics.

## Reporting

For a suspected vulnerability, use GitHub's private reporting option if enabled. Otherwise open a minimal issue requesting a private contact channel. Keep live credentials, personal data and sensitive reproduction details out of public issues.
