---
apply: always
---

# Engineering Practices

## Implementation Planning

Before writing any code, create an implementation plan and commit it to the repository. The plan is not optional — it is the first deliverable of every task.

### Where to save the plan

Save the plan as a Markdown file in the repository before any implementation begins:

```
docs/plans/YYYY-MM-DD-<short-task-name>.md
```

For example: `docs/plans/2024-03-26-user-authentication.md`

The plan file stays in the repository permanently as a record of intent and decisions made.

### Plan structure

Every plan must include the following sections:

```markdown
# Plan: <Task Name>

## Goal
One paragraph describing what this task achieves and why.

## Assumptions and Constraints
- List any assumptions made about the system, data, or requirements.
- List any known constraints (performance, compatibility, scope).

## Testing Strategy
- What will be unit tested and why.
- What will be integration tested.
- What requires e2e or manual testing, and how it will be performed.
- Definition of "passing" for this task (what conditions must hold for the task to be signed off).

## Phases
Each phase follows the structure below (see Phase Rules).

## Out of Scope
Explicitly list what this task does NOT cover.
```

---

## Phase Rules

Every plan is broken into phases. Each phase must follow this structure without exception:

```markdown
### Phase N: <Phase Name>

**Goal:** What this phase delivers.

**Tests first:**
- List the tests to be written at the start of this phase.
- Tests must be written and confirmed failing before any implementation begins.

**Implementation:**
- What will be built to make the tests pass.

**Done when:**
- Specific, verifiable conditions that mark this phase complete.
- Tests must be passing. This is non-negotiable.
```

### Phase ordering

- **Phase 1** always begins with the core domain logic or the most fundamental unit of the system.
- **Intermediate phases** build outward — integration, API layer, side effects, infrastructure.
- **Final phase** is always validation: end-to-end tests, integration smoke tests, or a documented manual test run covering the full user journey.

---

## Test-Driven Development (TDD)

TDD is not a preference — it is the required workflow for every phase.

### The cycle

1. **Write a failing test** that describes the behaviour you are about to implement. Run it. Confirm it fails for the right reason.
2. **Write the minimum code** to make the test pass. Do not add anything beyond what the test requires.
3. **Refactor** — clean up the code while keeping all tests green.
4. Repeat.

### Rules

- No production code may be written without a failing test that requires it.
- Tests are written before implementation in every phase, including the final validation phase.
- A phase is not complete until all its tests pass. Do not move to the next phase with failing tests.
- Do not write tests retroactively to cover existing code and call it TDD. Tests must drive the design.
- If a requirement is unclear, write a test that captures your best understanding, then clarify. The test is a communication tool.

### Red-green-refactor discipline

```
RED   → Write a test. Run it. It must fail.
GREEN → Write just enough code to pass the test. Run all tests.
CLEAN → Refactor. Run all tests again. All must still pass.
```

If you skip RED (writing the test first), you are not doing TDD. Stop and restart the cycle.

---

## Testing Strategy Requirements

Every plan must contain a testing strategy section. It must answer the following:

**Unit tests**
- Which functions, classes, or modules will be unit tested?
- What are the boundary conditions and edge cases?
- What will be mocked, and why?

**Integration tests**
- Which components need to be tested together?
- What external systems (databases, APIs, queues) will be tested against real or in-memory implementations?

**End-to-end / validation tests**
- What is the full user journey or system flow that must be exercised in the final phase?
- Will this be automated (e2e test suite) or manual (documented test script)?
- If manual: write the test script in the plan before starting the final phase.

**Definition of done**
- State explicitly: "This task is signed off when all of the following are true: ..."
- Must include: all unit tests passing, all integration tests passing, e2e or manual validation complete.

---

## Final Phase: Validation

The last phase of every plan is always a validation phase. It must be planned upfront, not added at the end.

### Structure of the validation phase

```markdown
### Phase N (Final): Validation

**Goal:** Confirm the full solution works end-to-end and meets the original goal.

**Tests first:**
- Write or execute e2e tests covering the complete user journey.
- If automated: list the test cases.
- If manual: paste the test script here before starting.

**Validation checklist:**
- [ ] All unit tests pass with no skips.
- [ ] All integration tests pass.
- [ ] E2e or manual test completed and results documented.
- [ ] No known failing tests exist anywhere in the suite.
- [ ] Behaviour matches the goal stated at the top of this plan.

**Sign-off:**
The task is complete when every item above is checked. Until then, the task remains open.
```

---

## Definition of Done

A task **cannot be signed off as done** unless all of the following are true:

1. A plan exists in the repository before any code was written.
2. Every phase of the plan was started by writing tests first.
3. All unit tests pass.
4. All integration tests pass.
5. The final validation phase has been completed (automated e2e or documented manual test run).
6. No tests are skipped, commented out, or marked `xfail` without a documented reason in the plan.
7. The plan file has been updated to reflect any deviations from the original design.

There are no exceptions. "Tests are passing except for..." is not passing.

---

## Plan Maintenance

- If the implementation deviates from the plan, update the plan file in the same commit.
- If a phase is descoped or split, update the plan and note why.
- The final committed state of the plan should accurately describe what was actually built.
- Plans are a record of decisions, not just intentions.