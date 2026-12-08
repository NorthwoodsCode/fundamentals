# Learning How to Learn

> Use Barbara Oakley's learning methods to explain, rebuild and adapt the ideas in this repo: study a worked example, recall it, check your understanding, and return to it later.

## Why this is in a code repo

Reading `after.py` can feel clear while writing a similar solution still feels difficult. This guide adds practice to the repo's explanations, before/after examples and tests. The aim is to make design decisions you can explain and check, including when a concept would add unnecessary complexity.

The starting points are Oakley's *A Mind for Numbers*, *Learning How to Learn* (with Terrence Sejnowski and Alistair McConville), and the video resources below. The coding exercises, timings and progress checks are this repo's adaptations. They are not an official Oakley curriculum or a scientifically validated programming course.

**Choose a starting point:** [infographic](#core-concepts-at-a-glance) · [first session](#try-one-session) · [methods](#the-techniques-applied-here) · [review schedule](#a-review-schedule) · [recall page](#the-recall-page) · [exercises](#exercises-for-the-finished-concepts) · [books and videos](#books-courses-and-youtube)

## Core concepts at a glance

![Learning How to Learn: focused and diffuse thinking, chunking, active recall, spaced practice, interleaving, starting small, checking understanding, and rest. The practice loop is study, recall, check, apply and revisit.](learning_how_to_learn_infographic.png)

The calendar dates and timer illustrate possible practice sessions; adjust them to your needs. The techniques below provide the text explanation and sources. [Open the full-size infographic](learning_how_to_learn_infographic.png).

## Try one session

Start with [event-driven architecture](../../architecture/event_driven/). Budget about 25 minutes; split the session if the code is new to you.

1. **Predict.** Read **The problem**. Write what you expect to happen when email fails after an order reserves stock.
2. **Observe.** From the repo root, run both demos, then read the relevant code and tests:

   ```bash
   python3 -m architecture.event_driven.python.before
   python3 -m architecture.event_driven.python.after
   python3 -m unittest architecture.event_driven.python.test_event_driven -v
   ```

3. **Retrieve.** Close the files. Sketch the order-to-subscriber flow and explain why inventory remains a direct dependency.
4. **Check.** Reopen the example. Correct one missing or mistaken detail in your sketch. Passing the supplied tests shows the example works; explaining the result shows what you understand.
5. **Return.** Schedule a short recall attempt tomorrow. Take a break now.

You do not need to memorise imports, exact class names or every line. During the recall attempt, work unaided briefly; then use documentation and feedback to repair gaps.

## The model she teaches

Oakley's **focused and diffuse modes** describe concentrated work and periods of less directed thought. **Chunking** means making related pieces usable as a familiar unit. These are teaching models: the course itself uses metaphor and analogy to simplify a complex brain. A pinball picture is not a literal brain diagram, and working-memory capacity is not a fixed number of code objects. See the [course's first two modules](https://www.coursera.org/learn/learning-how-to-learn).

Here, a useful chunk might be “publish `OrderPlaced`; let independent subscribers react.” It includes the reason inventory reservation remains in the command path. Knowing the pattern's name alone is not enough to choose it well.

## The techniques, applied here

### 1. Retrieve, then check

After a short reading or video, explain the idea with the material closed. Then compare and correct it. Karpicke and Blunt's [2011 experiment](https://pubmed.ncbi.nlm.nih.gov/21252317/) found benefits from retrieval on science texts, including inference questions. That supports practising recall; it does not establish that every diagram or rereading session is ineffective, or that recalling code proves programming mastery.

Here: fill in the recall page, then explain a test's expected result before running it. If you cannot start, inspect a small worked example and try again with less help. Treat the gap as information about what to practise.

### 2. Build a small chunk, then vary it

Work through one meaningful slice before reconstructing it. For event-driven architecture, trace `place_order`, one event and one handler. For contract-first APIs, trace a request through the schema and a handler before trying to understand the entire application.

Next, change the requirement. Can the same idea handle order cancellation? What extra state does that require? Reproducing the original is a useful step toward adapting it. Adjust the size of the slice to your experience; there is no required number of concepts per sitting.

### 3. Space practice across days

Start each return with an attempt, then consult the example. [Cepeda and colleagues (2008)](https://doi.org/10.1111/j.1467-9280.2008.02209.x) found that useful spacing depends on how long material must be retained. The schedule below is a starting convention, not an optimal interval for everyone.

Here: revisit the design tomorrow, three days after first studying it, and a week after first studying it. If recall fails, correct the gap and return sooner. If recall and a new application are both successful, lengthen the next interval.

### 4. Mix decisions after learning the basics

Interleaving mixes problem types so the learner must choose a strategy. [Rohrer, Dedrick and Burgess (2014)](https://pubmed.ncbi.nlm.nih.gov/24578089/) studied this in school mathematics. Applying it to architecture choices is our adaptation, not a result directly tested by that study.

Here: shuffle these prompts and explain your choice before opening the catalog:

- Adding loyalty points should not require editing `OrderService`. Which design helps?
- An API client sends an undeclared field. Which contract should reject it?
- A discount applies at exactly the threshold. What evidence should QA and review provide?

These concepts can work together. Follow up with a scenario that uses both an API contract and events, and another where a direct function call is sufficient. Interleaving does not mean switching tasks every few minutes while first learning them.

### 5. Step away and reconsider the approach

When stuck, write the specific question and what you have tried, then take a break. On return, consider a different explanation. Oakley discusses *Einstellung*: a familiar approach can obstruct seeing an alternative. The focused/diffuse model provides a reminder to change approach, not a promise that a walk will solve the bug.

Here: before adding a bus, explain whether the caller needs an immediate result. Before blaming an event handler, check whether it was subscribed at all. In a timed exercise, you can leave a difficult part temporarily and return with time reserved to finish it.

### 6. Make starting small and concrete

Oakley's [*Learn Like a Pro* introduction](https://barbaraoakley.com/learn-like-a-pro/) includes the Pomodoro technique and monitoring your own learning. A practical starting routine is one focused block, followed by a short break. Twenty-five minutes is an option; shorter blocks are useful too.

Here: write tomorrow's first action tonight, such as “trace one rejected order request.” Silence notifications for that block. Choose a stopping point and a small reward for doing the practice. Avoid making “finish the entire API example” the condition for taking a break.

### 7. Explain with an analogy, then identify its limits

Oakley's [*Learning How to Learn* book](https://barbaraoakley.com/books/learning-how-to-learn/) uses metaphors to support understanding. Use the shop domain to explain a design aloud, then return to the code to test the analogy.

For example, a warehouse noticeboard can suggest publishing an event to interested parties. But this repo's bus invokes handlers synchronously: a slow handler still delays `publish`. The analogy does not establish background processing, durable delivery or replay. Naming where an analogy fails is part of the exercise.

### 8. Leave room for rest

The course includes sleep and breaks in its learning advice. Plan sessions that leave time to rest and resume later. If tired, record the next concrete action instead of treating a long session as the measure of progress. Choose a break that works for you, including movement if comfortable.

### 9. Practise the performance you need

For a design review, explain a tradeoff and answer a changed requirement. For an interview, practise a small implementation while explaining your choices. For day-to-day work, use documentation and tests while tracing unfamiliar code.

Here: ask a colleague to challenge why inventory reservation belongs before `OrderPlaced`. Check the answer against the source. An independent review supplies feedback; it does not replace your own retrieval and application practice.

### 10. Use mistakes to choose the next exercise

Keep a brief record of an incorrect prediction, the evidence that corrected it, and a follow-up question. “I thought the event bus was asynchronous; the handler runs inside `publish`” is useful. “I am bad at architecture” gives you no next action.

Measure progress through explanations, small implementations and new scenarios over time. One failed recall attempt is a reason to adjust practice or seek an explanation, not a verdict on ability.

## A review schedule

Count every offset from the **first study session**, not from the previous review. Use this schedule for each concept independently:

| Offset | Practice | Suggested time |
|---|---|---|
| Day 0 | Predict, study a worked slice, run it, recall and correct. | 25–50 minutes |
| Day +1 | Rebuild the core idea or draw its flow without the source, then check. | 15–25 minutes |
| Day +3 | Answer recall prompts and try one changed requirement. | 10–20 minutes |
| Day +7 | Mix it with another learned concept; justify a choice and a tradeoff. | 10–20 minutes |
| Day +14 or later | Try a new scenario; choose the next review from the gaps you find. | 10–20 minutes |

For example, start event-driven architecture on Monday: return Tuesday, Thursday and the following Monday. Start the 4-agent workflow on Wednesday: return Thursday, Saturday and the following Wednesday. Add contract-first APIs when that workload fits; split its schema, pipeline and handlers across sessions. Missing a day does not require restarting the whole plan.

## The recall page

Copy this into your own notes. Answer before looking; add corrections afterwards.

```text
Concept / date / first studied:
The problem in shop terms:
My prediction and confidence (low / medium / high):
What before.py makes difficult, and the test that shows it:
What after.py changes, and why:
A case where I would avoid it or combine it with another idea:
A small new requirement I can try:
What I got wrong / the source or test that corrected me:
What I still need help with:
Next review date and one question to answer:
```

For each review, record whether you could **explain**, **rebuild a small part**, and **adapt** it: independently, with a hint, or after restudying. This is a personal progress record, not a validated score. A smooth explanation can still hide a gap that only a changed requirement exposes.

## Exercises for the finished concepts

Use a scratch copy or your own exercise branch. Predict first, implement second, then check. Keep the original tests and add checks for the new behaviour; existing green tests alone cannot prove a new requirement works.

### Event-driven architecture

In [the event-driven example](../../architecture/event_driven/), add `OrderCancelled(order_id)` and `OrderService.cancel_order`. The example currently has neither a cancellation path nor an inventory release operation.

- Decide how cancellation looks up order lines, rejects unknown orders and prevents restoring stock twice. Decide whether restocking is a precondition for declaring cancellation complete or a subscriber responsibility.
- Predict which of `EmailService`, `Warehouse`, `Analytics`, `LoyaltyProgram` and `AuditLog` need changes for the behaviour you choose.
- Check that cancelling a known order restores its reserved stock once, a repeated request follows your documented policy, and an unknown order changes nothing. Check what happens if a notification handler fails.

The test file's local `OrderCancelled` class only demonstrates base-class subscriptions; it does not implement cancellation. Use it to check your understanding after making your prediction.

### 4-agent AI coding workflow

In [the workflow example](../../workflows/four_agent_coding/), predict which role catches `>` versus `>=` and which flags the unnamed threshold. Run the demo to check.

Then create a separate `FiftyDollarBuilder` using the same protocol as `ScriptedBuilder`, with its own `FIRST` and `FIXED` sources, and a new `Task` for a $50 threshold. Use boundary amounts of 4,999, 5,000 and 5,001 cents; with the demo's integer rounding, expected totals are 4,999, 4,500 and 4,500 cents. Pass the new builder and task into `Workflow` and check that the first attempt fails the boundary case and the corrected attempt passes. Keep the original builder and task intact so their tests still cover $100; add an exercise test for the new $50 behaviour.

Finally try a condition containing `5_000` as a literal. Does `StaticReviewer` flag it? Explain why a regex-based review can miss a problem even while the acceptance checks pass.

### Contract-first APIs

In [the API example](../../apis/contract_first_openapi/), add an optional `note` string to `NewOrder` in `openapi.json`. Predict the effects on validation, documentation, mock examples, handlers and the `Order` response.

Send a request with a note through `build_app` and `Request` in a test, then retrieve the order with the same app instance. An input field declaration does not itself make the handler store or return it. Choose and document the intended behaviour. If notes must round-trip, update the handler, response schema and relevant examples too.

Check an order with a note, one without it, a non-string note, and an undeclared field. Confirm the expected validation errors and, for the round-trip requirement, the exact note returned by both creation and retrieval. Mock examples need an explicit update if they should demonstrate the field.

### Object-oriented programming

In [the OOP example](../../paradigms/oop/), `Order` enforces its own status rules and `Checkout` holds the collaborators. Add a refund: a paid order that has not shipped can be refunded, which returns its stock and records the refunded receipt.

- Predict, before reading the code, which part changes: a new `Order` method, a new `Checkout` method, or both. Write down which rule each one checks and which collaborator each one needs.
- Rebuild `Order.mark_paid` and `Order.mark_shipped` from memory, then compare with the file. Note any rule you forgot.
- Change the requirement: a shipped order can also be refunded, but only inside the warehouse's return window. Decide what the order can decide alone and what needs a collaborator, and explain why `Order` should not import a calendar.

### Strategy

In [the Strategy example](../../patterns/strategy/), every pricing rule answers `discount_cents(lines)` and `Pricer` is handed one. Add free shipping on orders of $50 or more.

- Predict whether free shipping fits the `discount_cents(lines)` signature or needs a shipping cost the lines do not carry. Decide where that cost would come from before you look at `Pricer`.
- Rebuild `BulkOnSku` from memory, including what it does when the SKU is absent and why it reads the price from the line. Compare with the file.
- Change the requirement: a rule applies on weekends only. Decide whether the date is an argument to the rule, a parameter of its construction, or a selection concern in `rule_for`. Then write down the version with two rules and a plain `if`, and say which you would ship.

### SOLID

In [the SOLID example](../../principles/solid/), `OrderPlacer` runs the steps and five collaborators own them. Add SMS confirmations for customers who gave a phone number instead of an email.

- Predict which classes change and which letter tells you so: does `OrderPlacer` grow an `SmsSender`, does a `Confirmations` collaborator appear, or does the `Order` learn a channel? Write your answer before opening the file.
- Rebuild `OrderPlacer.place` from memory, including what it does when the charge fails and why that is safe for `DropShipInventory`. Compare with the file.
- Change the requirement: refunds. A paid order can be refunded within thirty days, which returns the money and releases the stock. Decide which class owns each step, and name the letter that would be broken if `OrderPlacer` did it all.

### Race conditions and locks

In [the concurrency example](../../concurrency/race_conditions/), one lock guards the whole inventory. Replace it with one lock per SKU, so a rush on mugs does not block a rush on beans.

- Predict what `reserve_many` must do with two locks before you write it, and what happens when one order reserves mug then beans while another reserves beans then mug. Decide on a rule that prevents it.
- Rebuild `Inventory.reserve` from memory, including where the `with` block starts and why the pause is inside it. Compare with the file, then run the probe test against your version.
- Change the requirement: the stock lives in a database shared by two web servers. Explain in two sentences why the lock stops working, and write the one SQL statement, or the one database operation, that replaces it.

For each exercise, use the concept README's **Run it** commands and run `make test` from the repo root.

## Using an AI assistant while learning

This is a repo-specific practice suggestion: attempt the problem first, then use an assistant for questions, hints and critique. Supply the relevant example so feedback can be checked against the code.

```text
Quiz me on this example one question at a time. Wait for my answer.
Ask me to predict behaviour, explain a tradeoff, and handle a changed requirement.
If I get stuck, give one hint before showing a solution.
Tie feedback to the supplied code or a test I can run.
```

After feedback, close the answer and explain or implement the correction yourself. Verify suggested code with tests. The repo's [4-agent workflow](../../workflows/four_agent_coding/) checks implementation quality; successful agent output does not by itself show what the learner understands.

## Books, courses and YouTube

Start with one resource and apply one idea immediately. The books, courses and talks overlap; completing all of them is not a prerequisite for practising here. Links reviewed on 2026-11-17; check course pages for current access options.

| Resource | How to use it |
|---|---|
| [*A Mind for Numbers*](https://barbaraoakley.com/books/a-mind-for-numbers/) — Barbara Oakley (2014) | A book-length starting point for adults studying technical subjects. Pair reading with one repo exercise. |
| [*Learning How to Learn*](https://barbaraoakley.com/books/learning-how-to-learn/) — Barbara Oakley and Terrence Sejnowski, with Alistair McConville (2018) | An illustrated introduction written for children and teens; another entry point for readers who prefer that presentation. |
| [*Learn Like a Pro*](https://barbaraoakley.com/books/learn-like-a-pro/) — Barbara Oakley and Olav Schewe (2021) | A concise practical book for learners of different ages. |
| [*Learning How to Learn* on Coursera](https://www.coursera.org/learn/learning-how-to-learn) — Oakley and Sejnowski | The structured video course: learning, chunking, procrastination and memory, and broader learning/test-taking skills. This course is distinct from the YouTube talks below. |
| [*Learn Like a Pro* course listing](https://barbaraoakley.com/my-courses/) — Oakley and Schewe | Oakley's official directory links to the edX course with this title. Use this to locate the course rather than assuming a YouTube re-upload is official. |
| [*Learning how to learn* — TEDxOaklandUniversity](https://www.youtube.com/watch?v=O96fE1E-rf8) | A standalone YouTube introduction. Pause afterwards and explain one technique without the video. |
| [*Learning How to Learn* — Talks at Google](https://www.youtube.com/watch?v=vd2dtkMINIw) | A longer standalone YouTube talk. Use it for discussion and recall prompts, rather than treating it as a full course series. |

A simple viewing path: start with the TEDx talk, try the first session above, then use the Google talk or one Coursera module to investigate the gap you noticed. For a full video sequence, the verified resource here is Coursera; these YouTube links are individual talks, not a verified complete playlist.

Further reading: Oakley's [book directory](https://barbaraoakley.com/books/) includes *Mindshift* for learning and career changes, and *Uncommon Sense Teaching* (with Beth Rogowsky and Terrence Sejnowski) for teaching and mentoring.

## Extending this section

As concepts are added, include one prediction prompt, one small reconstruction task and one changed-requirement exercise, with a link back here. Useful next additions follow the repo roadmap:

- **A mixed design exercise:** accept an order through a declared API contract, then notify independent subscribers. Explain which failures reject the request and which are handled afterwards.

Keep this area as prose and exercises under `learning/`, without `__init__.py` files, so it stays outside the generated runnable-concept catalog. Prefer links and original explanations over copied book pages or video transcripts.

## Related

- [4-agent AI coding workflow](../../workflows/four_agent_coding/): feedback and independent verification.
- [Event-driven architecture](../../architecture/event_driven/): the first worked study session.
- [Contract-first APIs](../../apis/contract_first_openapi/): practising a concept that spans several files.
- [Object-oriented programming](../../paradigms/oop/): deciding which rules belong with the data.
- [Strategy](../../patterns/strategy/): one decision, several interchangeable answers.
- [SOLID](../../principles/solid/): five questions about where a class boundary goes.
- [Race conditions and locks](../../concurrency/race_conditions/): making a check and an act one step.
