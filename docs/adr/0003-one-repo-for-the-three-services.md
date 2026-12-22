# One repo for the three services

The frontend, backend and assistant were first built as three repos. They now live in one repo, as `frontend/`, `backend/` and `assistant/`, with their commit history kept. They are still separate services that only talk over HTTP, with the one-way dependencies from [ADR 0002](0002-three-services-backend-fronts-chat.md).

## Considered Options

- **Keep three repos.** Rejected: one person works on all three, the frontend's API types are generated from the backend, and the tool names must match between the backend and the assistant. A change across that line needed two commits in two repos, and running the project needed three clones side by side.

## Consequences

- No service imports code from another. The folders share nothing but HTTP contracts, so one can still be moved out later.
- Each service keeps its own dependencies, `.env`, tests and README, and can be deployed from its own folder.
- The glossary, ADRs and Docker Compose file are shared, at the root.
- Commits from before the merge show paths without the service folder (`app/main.py`, not `backend/app/main.py`).
