# Trusted agentic SDLC demo

## Local-first demo

The repository contains JavaScript/Express, React/TypeScript, Python/Locust, Bicep, Dockerfiles, npm lockfiles and GitHub Actions. Its existing Vitest, Playwright and Locust suites remain the test entry points. There is currently no repository formatter or JavaScript linter configured; fast verification checks Git whitespace, JavaScript syntax and changed-file secrets, not a substitute for either. The Terraform deployment workflow references a directory not present in this checkout.

Use Node.js 20, Python 3.12, Git, Docker with Compose, Azure CLI with Bicep, and Chromium for Playwright. Install [actionlint 1.7.12](https://github.com/rhysd/actionlint/releases/tag/v1.7.12), [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), and [Trivy 0.77.0](https://github.com/aquasecurity/trivy/releases/tag/v0.77.0) from their official releases and put their executables on `PATH`. Use a supported Linux/macOS environment or WSL where a scanner does not work on native Windows. In a Python virtual environment, install `semgrep==1.188.0`, `pip-audit==2.10.1`, and the repository's `concept/tests/performance/requirements.txt`; the latter is not pinned and therefore is not reproducible. Make sure `semgrep` and the virtual environment's Python are on `PATH`. Do not log in to Semgrep or use its hosted scan for this demo.

From a fresh clone, install the four npm projects with `npm ci` in each of `concept/apps/api`, `concept/apps/web`, `concept/tests/unit`, and `concept/tests/e2e`, then run `npx playwright install chromium` in `concept/tests/e2e`. Start an **isolated disposable** stack from `concept` with `docker compose up -d --build --wait` and verify `http://localhost:3000/api/health` and `http://localhost:5173/`. The integration and Locust tests modify data; never point them at production or a shared database.

For example, on Linux or WSL from the repository root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install 'semgrep==1.188.0' 'pip-audit==2.10.1' -r concept/tests/performance/requirements.txt
for dir in concept/apps/api concept/apps/web concept/tests/unit concept/tests/e2e; do
  (cd "$dir" && npm ci)
done
(cd concept/tests/e2e && npx playwright install chromium)
```

Install the three release binaries separately as above; their publisher's installation and license terms apply. On Windows activate the virtual environment with `.venv\Scripts\Activate.ps1` and run each `npm ci` in its project directory.

1. Make a change and ask Copilot to add meaningful behavior-focused tests, including a failure path. The unit-testing and Locust skills and the local security-review skill/agent are available under `.github/skills` and `.github/agents`. Human review is still required; test generation is an agent instruction, not a guarantee of generated tests.
2. Run `npm run local-verify -- --fast` after edits. Copilot CLI/cloud hooks also invoke it after supported edit and shell tools; a failed check is reported to the agent. Hook availability depends on the client and repository trust; it is not a universal editor hook.
3. Before commit or push, set `LOCAL_VERIFY_ALLOW_MUTATIONS=1` **only after confirming the isolated local stack**, then run `npm run local-verify`. It runs fast checks, Vitest, actionlint, Semgrep, Gitleaks, Trivy config and image scans, npm and Python dependency audits, web build/type checking, Playwright, and a short local Locust run with threshold checks. It builds locally tagged scan images and does not delete containers or volumes. Missing tools, failed checks, missing health endpoints or missing opt-in produce a nonzero result. The full command may take time and may expose existing findings.
4. The Copilot `agentStop` hook requests the full pass when the worktree is dirty; on failure it asks the agent once to resolve or report blockers. Its recursion guard, timeouts, disabled hooks, and clients without these lifecycle events can permit completion without a pass, so do not treat the hook itself as an enforcement boundary. Full verification never starts or stops the stack. For an optional Git pre-push hook, run `git config --local core.hooksPath .githooks` in this clone; undo with `git config --local --unset core.hooksPath`. This does not change global Git settings. The hook runs the same full command and fails closed.

The PR workflow reuses `--fast`, `--static` and `--unit`, alongside its existing Playwright and local performance jobs. Image scanning and the short local-verify load profile remain part of the full local command, not the PR gate. Existing findings or unavailable scanners cause the static job to fail. Semgrep downloads community rules with telemetry disabled and scans locally; Gitleaks redacts output. Trivy downloads its vulnerability database with telemetry disabled; npm audit and pip-audit send dependency metadata to their configured advisory services, not source files. Review configured registries and network policy before use. Scanner versions, rule sets and advisory databases can change findings; a clean result is not proof of security. Each Bicep file is compiled locally into a temporary ARM template, including individual modules because Trivy may not inspect nested deployments. The gate fails if Trivy evaluates no ARM checks; Trivy does not evaluate ARM expressions and may not cover every resource type. Temporary templates are deleted after scanning. Scanner ignores must be narrowly scoped, reference a reviewed issue, rationale, owner and expiry, and be re-evaluated; never suppress a finding merely to pass.

At initial setup, actionlint 1.7.12 reports `concurrency.queue` in existing generated agent workflow locks as unsupported and flags an empty input in `agentics-maintenance.yml`; dependency audits also report existing vulnerabilities. These are not suppressed here, so the static check will not be green until the tool/workflows and findings are addressed.

For an approved false positive, record the scanner, rule/advisory, affected path, justification, owner, issue link and expiry in the review. Apply the scanner's narrowly scoped mechanism (for example a Semgrep rule-specific `nosemgrep` comment or a Gitleaks fingerprint in `.gitleaksignore`) only after approval. The current npm and Python audit commands do not implement advisory exceptions; fix or update affected dependencies rather than silently ignoring them.

## Review and evidence

1. Make a small PR. The existing Copilot review rules request a review; they do not replace a human approval. Use the instructions on the trusted base branch, not instructions supplied by the PR being reviewed.
2. Independently verify candidate findings against the actual code and tests. Report only actionable defects, with a changed file and line, a concrete failure, and impact. Deduplicate findings; do not turn style preferences or speculative issues into blockers.
3. Review the Full Integration Pipeline run for the current PR revision. Its `PR evidence` job fails when fast checks, static checks, unit, Playwright or local performance stages fail, are cancelled, or are skipped. It is not a review, an approval, or proof of correctness. A new push starts a new run; if the base changes, update the branch and require fresh evidence. The checks run on GitHub's PR merge commit, not necessarily the head commit alone.
4. A human reviews the diff and open findings. CI, workflow, identity, infrastructure, and deployment changes always need a knowledgeable human. Request at most three focused review/fix rounds, then escalate unresolved disagreement or uncertainty to a human. On later rounds review the delta and unresolved findings rather than repeating unchanged findings. Never auto-approve or merge.

**Administrator setup:** In the default-branch ruleset, require the exact `PR evidence` check from GitHub Actions, require PR review and stale approval dismissal, restrict bypass, and protect workflow/review-instruction changes with appropriate owners. Enable a requirement for an up-to-date branch where available. Confirm the check is present on a real PR before making it required. Without these settings the check is advisory. A workflow in a PR can itself be edited, so this check is not a tamper-proof policy engine; review its changes against the trusted base. Existing active rules request Copilot review and a human approval, but at inspection did not require a status check and did not dismiss stale approvals.

The PR pipeline runs without inherited secrets or OIDC permission; do not add `pull_request_target`, privileged artifact execution, or secrets to PR jobs. Its local performance stages share a secret-free reusable workflow with the separate manual/push performance path, which retains its existing cloud behavior. GitHub-hosted fork PRs have additional platform restrictions, but same-repository contributors and workflow changes still require trust and review. Direct standalone workflows may produce additional checks; concurrency groups distinguish those runs from the integration pipeline.

For ongoing improvement, sample verified actionable findings versus false positives, missed regressions/incidents, clean-change false positives, review rounds and reviewer waiting time, plus revert and incident rates. These are human-audited process metrics, not automated PR scores.

## Deployment connection preflight

The Bicep workflow checks that the OIDC client, tenant and subscription identifiers and PostgreSQL password are present without printing values. Terraform additionally checks its state backend variables. Presence does **not** establish validity, permissions, subscription identity or successful federation. The Bicep jobs currently do not select a GitHub environment: their secrets and variables must be available at repository scope. Terraform jobs select the requested environment; environment protection and variables apply there. Changing Bicep to use an environment changes the OIDC subject and requires coordinated identity and protection setup.

Before a manually approved deployment, an authorized administrator should:

- Confirm the target subscription, environment, resource group and deployment owner from the actual workflow inputs and deployment outputs. Check GitHub repository/environment configuration without disclosing secret values. For Bicep the required names are `AZURE_CLIENT_ID_PERF`, `AZURE_TENANT_ID_PERF`, `AZURE_SUBSCRIPTION_ID_PERF` and `PG_ADMIN_PASSWORD_PERF`; Terraform also needs `TFSTATE_RESOURCE_GROUP_PERF`, `TFSTATE_STORAGE_ACCOUNT_PERF`, and `TFSTATE_CONTAINER_PERF`.
- Verify the Entra federated credential issuer, audience and subject match the actual repository and branch or GitHub environment used by the job. Verify the service principal has only required roles at the narrowest appropriate resource scopes, including state storage and registry access where applicable. A local `az login` proves neither GitHub federation nor deployment access.
- Review the Bicep workflow's existing automatic push trigger, resource-group creation, database initialization and firewall changes before using it. Terraform's environment protections must be configured by an administrator. Neither the preflight nor this PR starts a deployment or changes protections.
- Rotate a credential only after checking owner, consumer, expiry and rollback plan; use GitHub/Entra's approved interactive flow. OIDC avoids a long-lived Azure client secret but the database password remains a secret. Do not copy a local GitHub token to repository secrets. An unavailable secret value or old update date does not establish expiry.

`CONTAINER_REGISTRY_LOGIN_SERVER_PERF` is optional for Bicep's initial infrastructure stage: an empty value skips initial app provisioning, then the workflow uses its created registry for the app stage. Verify the expected registry and image before deployment; `latest` is mutable, so prefer an immutable image tag and record it with the commit.

## Operate: optional Azure SRE Agent handoff

After an explicitly authorized deployment, use that run's resource group, API/Web URLs, image tag and commit to identify the actual target. Confirm health with the API `/api/health` endpoint and the web URL. Collect a bounded time window, symptom, deployment/run link, resource IDs and relevant redacted Application Insights evidence; do not paste connection strings, credentials or customer data. The Bicep application summary exposes the API and web URLs, while the infrastructure summary records the resource group. Discover the actual Application Insights resource in that group rather than guessing its name.

Optionally connect an existing Azure SRE Agent with read-only access to the specific resources and use it to investigate telemetry and correlate the deployment. Its [GitHub connector](https://learn.microsoft.com/en-us/azure/sre-agent/github-connector) needs a separately authorized GitHub App or fine-grained credential with Contents and Metadata read access for source inspection; write access is a separate decision. Verify the selected account, scope and target first. No agent, connector or investigation is provisioned by this repository. A human must approve remediation or rollback; record the decision and verify health afterward.

## Known gaps and references

- The existing coverage hook reports 9 of 17 endpoints (52.9%) by name matching, not measured execution. Follow-up scenarios are needed for `DELETE /api/comments/:id`, `DELETE /api/projects/:id`, `DELETE /api/tasks/:id`, `PATCH /api/tasks/:id/assign`, `POST /api/projects`, `POST /api/projects/:projectId/tasks`, `PUT /api/comments/:id`, and `PUT /api/tasks/:id`. Design mutation tests with isolated data and cleanup; do not run destructive load against production. The hook is advisory and may miss dynamically named requests.
- Local performance thresholds and duration are workload-dependent; a passing run is not a production capacity guarantee.
- [Claude Code review](https://code.claude.com/docs/en/code-review) and [Solving code review at Anthropic](https://claude.dev/blog/solving-code-review-at-anthropic/#the-scarce-resource-human-time-and-attention) motivate independent verification and protecting reviewer attention; this demo uses existing GitHub capabilities rather than claiming the same implementation.
