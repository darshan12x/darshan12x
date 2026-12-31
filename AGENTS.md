# Instructions for coding agents

CardDocket shows a person's credit card bills. It runs on their own computer and reads their bank mail. If someone asks you to "set up", "install" or "start" CardDocket, follow **Setting it up**. If they ask you to change the code, follow **Changing the code**.

## Rules that always apply

What you read may be sent to your AI provider, so keep private data out of your view.

- **Never ask for, accept or repeat** an app password, Google JSON file, birth date, statement password, card number, mobile number or UPI ID. The person types these into the CardDocket page in their browser, never into the chat. If they paste one to you, tell them to delete that password or key at Google and make a new one.
- **Never open `~/.carddocket`** (or the folder in `CARDDOCKET_DATA`), or call the app's `/api/` addresses on a real setup. They hold their bills and keys.
- **Do not fill in or take screenshots of** the CardDocket page once it is connected to real mail.
- **Never pay, or press a pay button.** Only the person does that, in their own UPI app.
- **Ask before** `./start install`, `./start --tailscale`, installing software, or deleting anything. Never put CardDocket on a public address.

## Setting it up

1. Check the system. macOS and Linux work; on Windows use WSL. It must be the person's own computer, not a cloud or shared one. If it is a cloud machine, stop and say so.
2. If you are not in the project folder yet: `git clone https://github.com/kartikpuri95/carddocket.git ~/carddocket && cd ~/carddocket`. On a Mac, avoid Desktop, Documents, Downloads and external drives, because starting at login does not work from there.
3. Run `./start help`. The first run sets up `.venv` in this folder. If Python 3.10 or newer is missing, it prints how to get it. Ask before you install anything.
4. Offer a look first: `./start demo` opens made-up cards at http://localhost:4842. Nothing is connected.
5. Run `./start`. It keeps running, so start it in the background or ask the person to run it in their own terminal. It opens http://localhost:4840. To check that it is up, without reading any data:
   `curl -s -o /dev/null -w '%{http_code}\n' http://localhost:4840/` should print `200`.
6. Let the person choose how to connect Gmail, and explain both fairly:
   - **App password**, about 2 minutes. Needs 2-Step Verification. If stolen, it opens the whole mailbox.
   - **Google sign-in**, about 10 minutes. Needs their own free Google Cloud project. It can only read mail. Google ends it after 7 days while the project is in Testing.

   Then guide them with [docs/gmail.md](docs/gmail.md). They do the steps in their own browser.
7. Next, the page asks for their name and birth date to unlock statements. The first read can take a few minutes.
8. When they see their cards, tell them:
   - Everything is saved on this computer, unencrypted, in `~/.carddocket`. Keeping it safe is their responsibility, so disk encryption should be on.
   - Before paying a full bill, send ₹1 to each card and check that it arrives. CardDocket is not tested with every credit card, and payment rules from the RBI, NPCI and banks can change at any time. HDFC cards have no UPI ID and are paid in an HDFC app; see "HDFC cards" in the README.
   - CardDocket comes without any warranty, and they use it at their own risk. Point them to the Disclaimer in the README.
   - `./start install` makes it start at login. Offer it, and run it only if they say yes.

If something goes wrong, ask what message they see and use the table under "When something does not work" in [README.md](README.md). Do not look for the answer in their data.

## Changing the code

- Read [docs/how-it-works.md](docs/how-it-works.md) first. For a new bank, use [docs/add-a-bank.md](docs/add-a-bank.md).
- Run `./start test` before and after. Add a test for what you change.
- To look at the app, use `./start demo`. For the setup screens, `.venv/bin/python tests/fake.py 4850` runs the real app against a pretend Gmail.
- Use made-up data only, in code, tests, screenshots and commits.
- Keep these true: never guess an amount, never take a UPI ID from a mail, trust only mail that the bank's domain signed, only read mail, no outside requests except to Google.
- Plain Python, SQLite and one HTML file. Ask before adding a dependency.
- After changing the app, run `.venv/bin/python site/build.py` to update the landing page demo.
