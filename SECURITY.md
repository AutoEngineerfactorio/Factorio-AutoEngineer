# Security Policy

## Supported versions

Factorio AutoEngineer is an experimental prototype with no stable release. Security
fixes are made on the `main` branch only; older preview tags are not updated.

## Reporting a vulnerability

Please do not put vulnerability details in a public issue.

- If the repository's **Security** tab offers **Report a vulnerability**, use it to
  send a private report.
- Otherwise, open an issue that only asks for a private contact, with no technical
  details.

Include the affected commit or tag, the steps to reproduce, and what an attacker
could do. Remove passwords, save files and personal paths from anything you attach.

This is a hobby project, so there is no guaranteed response time.

## Scope

Of particular interest: anything that lets a model, a mod or another local program
run unreviewed game commands, read the RCON password, or reach a service that
should only listen on `127.0.0.1`. See the [dispatch audit](docs/DISPATCH_AUDIT.md)
for the current limits. RCON is privileged and this project is not an
operating-system sandbox.
