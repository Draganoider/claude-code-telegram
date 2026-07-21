# Security Policy

## What this project is

This bot lets an authorized Telegram user drive a headless Claude Code session on
the host machine — which means it can **run shell commands and modify files**.
Treat every deployment as a remote-code-execution surface and secure it
accordingly.

## Hardening checklist

- **Keep `ALLOWED_USER_IDS` tight.** Only add Telegram numeric user IDs you fully
  trust. The bot refuses to start with an empty allowlist and ignores everyone
  not on it.
- **Never commit `.env`.** It's git-ignored by default. Rotate your bot token
  immediately if it leaks (`@BotFather` → `/revoke`).
- **Prefer `ask` or `allowlist` permission modes.** Use `auto` only on a
  locked-down, single-user, trusted host.
- **Run with least privilege.** Point `DEFAULT_CWD` at a specific project, run the
  process under a low-privilege user, and consider a container or VM.
- **The bot owns permissions.** It runs with `setting_sources=[]` so local
  settings files can't silently pre-approve tools.

## Reporting a vulnerability

Please report security issues privately via GitHub's **"Report a vulnerability"**
(Security advisories) rather than opening a public issue. Include reproduction
steps and impact. You'll get an acknowledgement as soon as possible.
