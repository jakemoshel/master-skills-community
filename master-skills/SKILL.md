---
name: master-skills
description: Use for coding tasks that need a shared workflow for scoping changes, respecting project conventions, verifying behavior, and cleaning up tools or resources opened during the task.
---

# Master skills for coding

Follow the current request and the project's instructions. Preserve existing design decisions, workflows, and unrelated changes.

## Start and scope

- For work with multiple steps, show a short checklist covering the requested change, verification, and any cleanup. Keep the checklist current as work proceeds.
- Read the relevant code, callers, tests, and configuration. Identify the normal entry point and the behavior existing callers rely on.
- Make the smallest change that fully solves the request. Reuse existing implementations when they fit. Keep authorization, validation, error handling, accessibility, and failure recovery intact.
- For interface work, use the project's existing design system. If the work introduces a new design system, agree on its direction before implementing it.

## Implement and verify

- Fix bugs at their source. Cover significant edge cases, including older data, retries, and concurrent operations where relevant.
- Run the project's relevant checks. Add focused regression coverage when existing tests would miss the failure. Exercise the normal entry point when practical.
- Finish authorized work, including safe retries and recoverable failures. Ask before destructive actions or significant changes to scope.
- Report the result, what you verified, and any specific verification limits.

## Browser and desktop work

Use the host's authorized tools and respect the user's preferred routes. Record which tabs, windows, or apps already exist before opening new ones. Close resources you opened once the work is saved and verified. Restore parked windows and preserve user-owned resources and shared tool hosts. If cleanup is blocked, report the resource and the reason.
