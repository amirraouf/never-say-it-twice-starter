---
disable-model-invocation: true
description: Retire a project rule by id, keeping the reason in the rule history.
argument-hint: <rule-id> [reason]
---

Retire the rule named in $ARGUMENTS:

1. If no id was given, or the id is not in `python3 "${CLAUDE_PLUGIN_ROOT}/bin/nsit" list`, show the list
   and ask which rule to retire.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/bin/nsit" retire --id <id> --reason "<the person's reason>"`. If they
   gave no reason, use "retired by request".
3. Confirm in one line which rule was removed.
