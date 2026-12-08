<!-- status: done -->
# 4-agent AI coding workflow

> 4-agent AI coding workflow, sometimes called a multi-agent coding team, agentic development workflow, or AI coding squad. Four narrow roles, explicit handoffs, and a human who approves against evidence instead of a verdict.

## The problem

Ask one AI agent to "add 10% off for orders of $100 or more" and it will skim the code, write the change, write a few tests, re-read its own work and report "done". It may even be right. But every one of those steps was done by the same mind with the same reading of the requirement. If it read "$100 or more" as "over $100", its tests encode the same mistake, its review agrees with itself, and you receive a confident "Ready to merge" with nothing to check it against. The first independent verification happens in production.

- The author grades its own homework. Tests written by the implementer share the implementer's blind spots.
- Discovery is shallow, because the agent is eager to write. Callers and existing patterns get found by breaking them.
- The human receives a verdict, not artifacts. There is nothing to approve against except trust.
- Failures are expensive, because they surface after the merge.

## Before

[python/before.py](python/before.py): `SoloAgent.do` wears all four hats in one method. It skims one file, implements the threshold with `>`, asserts the two cases it thought of while writing the code, re-reads its own work, and returns "Implemented, tested, reviewed. Ready to merge." The demo merges on its word. A week later someone runs the acceptance criteria and finds that an order of exactly $100 paid full price.

`SoloAgentTests` shows the cost. To learn anything, the test has to redo the verification the agent claims it already did.

## After

[python/after.py](python/after.py) splits the work across four roles with contracts and typed handoff artifacts:

| Role | Does | Must not | Hands over |
|---|---|---|---|
| Code Scout | reads the repo: relevant files, callers, risks | edit anything | `ScoutReport` |
| Builder | implements the agreed change, revises on findings | verify its own work | `Change` (new source + rationale) |
| QA / Tester | runs the human's acceptance criteria plus its own edge probes | trust the Builder's claims | `QAReport` |
| Reviewer / Critic | reads the diff for bugs, money-math mistakes, magic numbers, broken callers | run as part of QA | `Review` |

`Workflow.run` scouts once, then loops: Builder, then QA and Reviewer, which always both run. If both pass it stops and hands the change to the human. Otherwise every finding goes back to the Builder for another round. It gives up after a fixed number of rounds, and it never merges: the outcome reads "ready for human approval", and merging is the human's call.

```
Human orchestrator: requirement + acceptance criteria
        |
   [1] Scout (read-only) ------------> ScoutReport
        |
   [2] Builder ----------------------> Change            <-----+
        |                                                      |
   [3] QA runs criteria + probes ----> QAReport                | findings
   [4] Reviewer reads the diff ------> Review                  |
        |                                                      |
   both pass? -- no -------------------------------------------+
        | yes
   Human approval ----> merge
```

In the demo the Builder's first attempt has the `>` bug and a bare `10000`. QA fails it on "exactly $100 gets 10% off". The Reviewer, independently, asks for the threshold to be named. Both findings go back together, round two passes both gates, and the human approves against four artifacts instead of one sentence.

The agents here are scripted so the example runs and is tested with nothing installed. Each `Protocol` is the seam where a model call goes. The orchestration does not change when `ScriptedBuilder` is swapped for one backed by an API, and `test_any_role_can_be_swapped_behind_its_contract` proves it.

## When to use it

- Changes with real acceptance criteria and real blast radius: pricing, auth, payments, migrations. Four roles cost little next to one confident wrong merge.
- Codebases the agent has not seen before. A read-only Scout pass is cheap and finds the callers before the Builder breaks them.
- Anything you intend to merge without reading every line yourself. The artifacts are what you read instead.
- Long sessions. Separate roles mean separate contexts, so the Reviewer's judgement is not shaped by the Builder's rationalisations.

## When not to use it

- One-line fixes, renames, typo-level changes. Four handoffs for a change you can verify by eye is ceremony.
- Throwaway scripts and exploration. The value is in the gates; if nothing is being merged, there is nothing to gate.
- Tasks with no acceptance criteria. QA has nothing to check against and degrades into the Builder's own tests again. Write the criteria first or do not bother.
- When one model call is the whole budget. Independence costs roughly four to six calls per change, more with revision rounds.

## Tradeoffs

- **Independence for latency and tokens.** Every role is a fresh context and another round trip. Keep the Scout cheap and the loop bounded.
- **Artifacts are the product.** The human approves against the report, the diff, the QA result and the review, so those have to be readable. Unreadable artifacts give you the solo agent with extra steps.
- **The loop can oscillate.** QA and the Reviewer can ask for contradictory things. A bounded round count and a human at the end keep it from spinning.
- **Scripted roles are not models.** The stand-ins here make the structure testable. A real Reviewer will miss things a regex catches and catch things a regex never will. Test the orchestration; measure the models.
- **Variants exist for a reason.** Some setups swap the Reviewer for a Planner or Architect, others add a fifth agent. Choose roles by what your merges actually fail on, not by the number four.

## Run it

```bash
python3 -m workflows.four_agent_coding.python.before
python3 -m workflows.four_agent_coding.python.after
python3 -m unittest workflows.four_agent_coding.python.test_four_agent_coding -v
```

## Related

- [quadflow](https://github.com/NorthwoodsCode/quadflow) runs these four roles as live Claude Code sessions. The orchestrator keeps the stage order, file ownership, verification and the human approval gate in code rather than in prompts, and its [recorded run](https://github.com/NorthwoodsCode/quadflow/tree/main/docs/runs/live-demo-01) shows all four roles passing on a demo ticket.
- [Learning How to Learn: workflow exercise](../../learning/learning_how_to_learn/README.md#4-agent-ai-coding-workflow) practises boundary predictions and the limits of scripted review.
- [Event-driven architecture](../../architecture/event_driven/) uses the same move at system scale: narrow components that know only their input and their output.
- Pipeline (planned, `patterns/pipeline/`) is the shape of the handoff chain. This workflow is a pipeline with one feedback edge and a human at the end.
- [Single responsibility](../../principles/solid/) is what each role has and the solo agent does not.
- Seen in the wild: [OpenCode Ensemble](https://github.com/hueyexe/opencode-ensemble) ships an example team with this exact shape. A read-only `scout` maps the code, a `build` agent implements behind a plan-approval gate, a `qa` agent writes regression tests, and a read-only `reviewer` inspects the merged diff, with a lead agent coordinating. Other setups swap the Reviewer for a Planner or Architect, or add a fifth agent.
