"""The agent loop: the model asks for tools, the loop runs them, until it stops.

Every run ends with a reason:

    finished        the model answered without asking for a tool
    step_limit      the model was called max_steps times
    token_budget    the run has used as many tokens as it may
    repeated_call   the same call with the same arguments, three times running
    cut_off         a reply reached the model's output limit, or was refused
"""

import json
import time

from agent import context


def text_of(reply):
    return "\n".join(block["text"] for block in reply["content"] if block["type"] == "text")


def run_agent(model, tools, task, max_steps=12, token_budget=60_000, decide=None, approve=None,
              approver="person", record=None, audit=None, keep_results=None, compact_at=None):
    """Runs one task. Returns a dictionary with the reason, the answer and the counts.

    decide(name, arguments)   the permission policy: "allow", "ask" or "deny"
    approve(name, arguments)  asks a person: ("approve" or "deny" or "edit", arguments)
    approver                  who that is, for the audit log
    record(kind, **fields)    is called for each step, for the trace
    audit(**fields)           is called for each tool call, for the audit log
    """
    note = record or (lambda kind, **fields: None)
    log = audit or (lambda **fields: None)
    messages = [{"role": "user", "content": task}]
    steps = tokens = calls = 0
    recent = []

    def end(reason, answer=""):
        note("end", reason=reason, answer=answer, steps=steps, tokens=tokens, calls=calls)
        return {"reason": reason, "answer": answer, "steps": steps, "tokens": tokens, "calls": calls}

    while True:
        if steps >= max_steps:
            return end("step_limit")
        if tokens >= token_budget:
            return end("token_budget")
        if keep_results is not None:
            messages = context.clear_old_results(messages, keep_results)
        if compact_at is not None and len(messages) > 1 and context.too_long(messages, compact_at):
            summary = model.summarise(messages)
            tokens += summary["input_tokens"] + summary["output_tokens"]
            messages = context.compact(messages, task, summary["text"])
            note("compact", step=steps, input_tokens=summary["input_tokens"], output_tokens=summary["output_tokens"])

        start = time.perf_counter()
        reply = model.reply(messages)
        steps += 1
        tokens += reply["input_tokens"] + reply["output_tokens"]
        asked = [block for block in reply["content"] if block["type"] == "tool_use"]
        note("model", step=steps, seconds=round(time.perf_counter() - start, 2), model=model.name,
             input_tokens=reply["input_tokens"], output_tokens=reply["output_tokens"],
             stop_reason=reply["stop_reason"], text=text_of(reply))

        if reply["stop_reason"] == "end_turn":
            return end("finished", text_of(reply))
        if reply["stop_reason"] != "tool_use":
            return end("cut_off", text_of(reply))

        messages = messages + [{"role": "assistant", "content": reply["content"]}]
        results = []
        for block in asked:
            name, arguments = block["name"], block["input"]
            recent.append(name + json.dumps(arguments, sort_keys=True))
            if len(recent) >= 3 and len(set(recent[-3:])) == 1:
                return end("repeated_call")
            text, failed = run_call(tools, name, arguments, decide, approve, approver, log, note, steps)
            calls += 1
            results.append({"type": "tool_result", "tool_use_id": block["id"], "content": text, "is_error": failed})
        messages = messages + [{"role": "user", "content": results}]


def run_call(tools, name, arguments, decide, approve, approver, log, note, step):
    """Asks the policy, perhaps a person, and then the tool. Returns (text, failed)."""
    rule = decide(name, arguments) if decide else "allow"
    asked, by = arguments, "policy"
    if rule == "ask":
        if approve:
            by = approver
            choice, arguments = approve(name, arguments)
        else:
            choice = "deny"                     # nobody is there to ask, so the answer is no
        rule = {"approve": "allow", "edit": "allow", "deny": "deny"}[choice]
    if rule != "allow":
        who = "The permission policy" if by == "policy" else "The person at the desk"
        text, failed = f"{who} said no to this call. Nothing was changed. Do not try it again.", True
    else:
        text, failed = tools.call(name, arguments)
    log(tool=name, arguments=arguments, decision="allowed" if rule == "allow" else "denied",
        by=by, edited=arguments != asked, failed=failed)
    note("tool", step=step, name=name, arguments=arguments, decision=rule, by=by, failed=failed, result=text)
    return text, failed
