# Session 03 — FastAPI for AI Applications

[Back to the course](../README.md)

This session uses the **Helpdesk Ticket Assistant** to demonstrate an AI application
with a typed FastAPI backend and the Deskflow React frontend. It covers ticket triage,
policy-grounded reply drafts, streaming with Server-Sent Events (SSE), authentication,
agent/viewer authorization, validation, rate limiting, and provider error handling.

| Material | Location |
|---|---|
| Project setup, API examples, and tests | [Project README](helpdesk-ticket-assistant/README.md) |
| Learner notebook | [learner_demo.ipynb](helpdesk-ticket-assistant/learner_demo.ipynb) |
| Backend source | [app](helpdesk-ticket-assistant/app/) |
| React frontend | [frontend](helpdesk-ticket-assistant/frontend/) |
| Synthetic ticket examples | [sample_tickets.json](helpdesk-ticket-assistant/sample_tickets.json) |

From the repository root, open `Session_03__FastAPI_for_AI_Applications/helpdesk-ticket-assistant`.
Follow the project README to create a Python environment, install dependencies, build the
frontend, and create a local `.env` from `.env.example`. Begin in **mock mode**, which needs
no provider credentials. Live mode uses an OpenRouter key stored only on the backend.

Real `.env` files, installed dependencies, caches, and generated builds are ignored by Git.
Build the UI locally after cloning. The API, Swagger, terminal demo, and notebook also work
without a frontend build. Notebook outputs are cleared in the published materials.
