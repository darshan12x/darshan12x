# Contributing

Help is welcome, most of all with new banks and with statements that are not read well. Start with [how it works](docs/how-it-works.md) and [adding a bank](docs/add-a-bank.md).

- Using a coding agent? It should read [AGENTS.md](AGENTS.md).
- **No real data, ever.** No card numbers, mobile numbers, names, amounts, mails, PDFs or screenshots from a real account, not even with parts hidden. This goes for issues, tests and commits.
- Run `./start test` before you send a change. Add a test for what you changed.
- Keep it small: standard Python where possible, no new services, no tracking.
- Never let the app guess an amount, take a UPI ID from a mail, or send anything to a server.
