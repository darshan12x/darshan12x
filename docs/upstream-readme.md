<p align="center"><img src="docs/img/banner.svg" alt="CardDocket" width="100%"></p>

**All your credit cards in one place, on your own computer.** CardDocket reads the bills and spends your banks already mail you, shows them properly, and helps you pay each bill from your own UPI app. Nobody else gets your mailbox, and there is no account to make.

<p align="center">
  <img src="docs/img/home.png" alt="A card with its bill, due date and pay button" width="32%">
  <img src="docs/img/card.png" alt="Inside one card: groups, new spends and the bill" width="32%">
  <img src="docs/img/pay.png" alt="Choosing the full amount or another amount" width="32%">
</p>
<p align="center"><sub>Every card, name and amount in these pictures is made up.</sub></p>

## Try it in one minute

Look around with made-up cards first. Nothing gets connected.

```sh
git clone https://github.com/kartikpuri95/carddocket.git
cd carddocket
./start demo
```

It runs on macOS and Linux. On Windows, use [WSL](https://learn.microsoft.com/windows/wsl/install). You need Python 3.10 or newer, or [uv](https://docs.astral.sh/uv/getting-started/installation/), which brings its own. `./start` tells you if something is missing.

## Set it up with your cards

```sh
./start
```

Your browser opens and takes you through two steps. Everything you type is kept on your own computer. None of it is sent to us, because there is no "us": CardDocket has no server.

### Step 1: connect your Gmail

There are two ways. Both work the same afterwards, so pick the one you are comfortable with.

| | Option A: app password | Option B: Google sign-in |
|---|---|---|
| Time | about 2 minutes | about 10 minutes |
| You need | 2-Step Verification | your own free Google Cloud project |
| If someone steals the saved key | they can open your whole mailbox and send mail | they can read your whole mailbox, but not send or delete |
| Lasts | until you delete it or change your Google password | 7 days while your Google project is in Testing, longer once you publish it |
| Good for | getting started quickly | giving the least access |

**Option A: app password.** This is a 16-letter password that Google makes for one app, so you never type your real Google password into CardDocket.

1. Turn on [2-Step Verification](https://myaccount.google.com/signinoptions/twosv), if it is off.
2. Open [Google app passwords](https://myaccount.google.com/apppasswords), type `CardDocket` as the name, and press **Create**.
3. Paste your Gmail address and the 16 letters into CardDocket, and press **Connect Gmail**.

**Option B: Google sign-in, read-only.** You make a small Google project of your own, so the permission is only between you and Google.

1. Create a project in the [Google Cloud console](https://console.cloud.google.com/projectcreate).
2. Turn on the [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com) for it.
3. Set up the [sign-in screen](https://console.cloud.google.com/auth/overview) as **External**, and add your Gmail address as a test user under [Audience](https://console.cloud.google.com/auth/audience).
4. Under [Clients](https://console.cloud.google.com/auth/clients), create a **Desktop app** client and download its JSON file.
5. In CardDocket, choose **Use read-only Google sign-in instead**, paste what is in that file, and sign in.

The [Gmail guide](docs/gmail.md) explains each step, the warning Google shows, and the 7 days.

### Step 2: open your statements

Type your name and birth date. Banks lock each statement PDF with these, and CardDocket uses them to find the right passwords. Your birth date is not saved. The passwords that worked are, on your computer.

> [!IMPORTANT]
> **It all stays on your computer, so keeping it safe is your responsibility.** Your Gmail key, statement passwords, bills and UPI IDs are saved in `~/.carddocket` and are not encrypted by CardDocket. Use a computer only you use, with a login password and disk encryption on. Do not share or upload that folder, the 16 letters or the JSON file, not even in an issue here.

The first read covers about a year of statements and can take a few minutes. After that, CardDocket looks for new mail every 15 minutes while it is running.

To have it start by itself when you log in:

```sh
./start install      # and ./start uninstall to undo
```

## Or let your coding agent do it

Using Claude Code, Codex or another coding agent on your computer? Paste this:

```text
Set up CardDocket for me from https://github.com/kartikpuri95/carddocket. Read its AGENTS.md first and follow it.
```

It installs and starts CardDocket, then guides you through connecting Gmail. The rules in [AGENTS.md](AGENTS.md) tell it to stay away from your passwords and bills, but they are instructions, not a lock. **Type your passwords, birth date and card details only into the CardDocket page, never into the chat.** What an agent sees may be sent to its AI provider.

## Which banks work

> [!IMPORTANT]
> **CardDocket is not tested with every credit card, so yours may not work.** How card bills can be paid is decided by the RBI, NPCI and the banks, and it can change at any time. Something that works today may stop working tomorrow. Always send ₹1 first, and check the latest rules with your bank.

| Bank | Bills and statements | Spends from mail alerts | Bank mails you when a payment arrives | How you pay |
|---|:-:|:-:|:-:|---|
| ICICI | yes | yes | yes | UPI ID made of your mobile number and last 4 digits |
| IDFC FIRST | yes | yes | yes | UPI ID made of the full card number |
| Axis | yes | no | no | UPI ID made of your mobile number and last 4 digits, as on [Axis's page](https://www.axis.bank.in/blogs/credit-card/how-to-pay-your-loan-emi-and-credit-card-dues-using-upi) |
| HDFC | yes | yes | no | [in an HDFC app](#hdfc-cards), as it has no UPI ID for cards that we know of |

Banks change their mails and statements too, so yours may look different. Every bill is checked: the lines must add up to the total the bank printed, and CardDocket tells you when they do not. If a statement is not read, [open an issue](https://github.com/kartikpuri95/carddocket/issues) without attaching the statement. [Adding a bank](docs/add-a-bank.md) takes one pattern for its mails and one for its PDF.

## Paying a bill

CardDocket never moves money. It fills in a UPI payment, and you approve it in your own UPI app. Please read the [disclaimer](#disclaimer) first.

1. Press **Pay this bill** and choose the full amount or another amount.
2. The first time, type your mobile number or, for IDFC FIRST, the card number. Your bank uses it as the card's UPI ID.
3. On a laptop, scan the QR code with any UPI app. On a phone, the UPI app opens by itself.
4. **Check the name your UPI app shows**, then enter your PIN there.

> [!IMPORTANT]
> Pay ₹1 to each card first, using **Other amount**, and look for it in your bank's app. Pay the full bill only after it arrives. If the UPI app shows a name you do not expect, stop.

### HDFC cards

HDFC has not published a UPI ID for its cards, as far as we know. A form with the card number and `@hdfcbank` is passed around online, but people report that UPI apps refuse it, so CardDocket does not use it. For HDFC, **Pay this bill** works like this:

1. Choose the amount and press **Copy amount**.
2. Pay in HDFC's own PayZapp, under **Bills & Recharges**, then **Credit Card**. HDFC MyCards and the credit card section of any UPI app work too. Payments through other apps can take a few days to reach the card, so do not wait for the last day.
3. Come back and press **I paid**. This only marks the bill as paid. If you paid in CRED, its receipt does this for you.

HDFC cards can also be paid by bank transfer. Take the account details only from HDFC's own website or app.

### Things to note

- **Not every card is tested.** Send ₹1 to each card first, and pay the full bill only after you see it arrive.
- **The rules can change at any time.** The RBI, NPCI, your bank and your UPI app decide what is allowed, not CardDocket.
- **Check the name** your UPI app shows before you enter your PIN. If it is not what you expect, stop.
- **Large amounts can be refused.** Some UPI apps limit payments that start from a link or a saved picture, reportedly to ₹2,000. Use **Copy UPI ID** and enter the payment in your UPI app yourself.
- **UPI has daily limits.** Most bank accounts allow about ₹1 lakh a day, and often only ₹5,000 on the first day with a new phone or UPI app. NPCI allows up to ₹5 lakh for a credit card bill, but your bank decides, and a payment sent straight to a card's UPI ID may not count as a bill.
- **Pay a few days early.** The money can take a day or two to reach the card, and 2 to 4 days through some other apps.
- **Paying only a part costs money.** The minimum due avoids the late fee, but interest still builds on the rest.
- **CardDocket cannot see everything.** HDFC and Axis send no mail when a payment arrives, so "paid" is only what you told it. Check the bank's app.

The limits above are what we knew in December 2026. Check the current ones with your bank.

### After you pay

ICICI and IDFC FIRST mail you when a payment lands, and CardDocket marks it as confirmed. HDFC and Axis send no such mail, so you tell CardDocket yourself. Bills paid in CRED are picked up from its receipts.

## On your phone

CardDocket only listens on your own computer. To open it on your phone too, put both on [Tailscale](https://tailscale.com), a free private network, and run:

```sh
./start --tailscale
```

It prints the address to open. There is no login page, so everyone on your Tailscale network can see your cards. Do not use this on a shared one, and never put CardDocket on the open internet.

## What happens to your data

**It stays on your computer, and looking after it is up to you.**

- Everything stays in one folder, `~/.carddocket`, that only your user account can read. There is no server of ours, no analytics and no account.
- CardDocket connects to Google to read mail, and to nothing else.
- It searches only for card mail from these banks and for CRED payment receipts. It opens your mailbox in read-only mode and never sends, changes or deletes mail.
- A mail counts only when Google confirms that the bank's own domain signed it, so a forged mail cannot add a spend or a payment.
- Your Gmail key is stored unencrypted in that folder, along with your statement passwords and UPI IDs. Anyone who can open the folder can use them.
- You can cut off access at any time: delete the [app password](https://myaccount.google.com/apppasswords), or remove CardDocket from your [Google connections](https://myaccount.google.com/connections).

To remove everything, run `./start uninstall`, delete `~/.carddocket` and this folder, and cut off its access at Google as above.

## When something does not work

| You see | Try this |
|---|---|
| "Gmail did not accept that address and app password" | Make a new app password and paste all 16 letters. A normal Google password never works here. |
| No app passwords page | Turn on 2-Step Verification first. Work and school accounts, and accounts with Advanced Protection, often do not have it. Use [Google sign-in](docs/gmail.md). |
| "No card mail found" | Use the address your bank writes to. Mail forwarded from another account usually works. Mail in Spam or Trash does not. |
| "1 statement is locked" | Tap it and type the password that opens that PDF. Some banks use the last 4 digits of the card. |
| A bill you already paid still shows as due | Open the card and press **Already paid**. |
| An old card that was replaced | **Edit card**, then **Remove card**. Its history is kept. |
| The UPI app refuses to open from the page | Use **Copy UPI ID**, then **Pay to UPI ID** in your UPI app. |
| Your phone cannot open the Tailscale address | Check that Tailscale is on, on both devices. On a Mac with the firewall on, allow CardDocket's Python under **System Settings > Network > Firewall > Options**. `./start --tailscale` prints which file to add. |
| The UPI app refuses a larger amount | See [Things to note](#things-to-note). |
| "Something is already running on port 4840" | It may be CardDocket itself: open http://localhost:4840. To use another port: `CARDDOCKET_PORT=4850 ./start` |

## For developers

```sh
./start test
```

The tests run the whole setup against a pretend Gmail with made-up mails and locked PDFs. The app is plain Python, SQLite and one HTML file. See [how it works](docs/how-it-works.md) and [CONTRIBUTING.md](CONTRIBUTING.md). The landing page is in `site/`; run `.venv/bin/python site/build.py` after changing the app, so its demo stays the same as the app.

## Disclaimer

- **Personal project.** CardDocket is free, open-source software made for personal use and learning. It is not connected with, approved by or supported by the RBI, NPCI, CRED, Google, any bank or any UPI app. Their names and trademarks belong to them.
- **Not financial advice, and not a payment service.** CardDocket shows what your bank mailed you and fills in a payment for you to approve in your own UPI app. It never holds or moves money.
- **It can be wrong.** It is not tested with every credit card. Amounts, due dates and "paid" marks can be missing, late or incorrect. Your bank's app and statement are always right, so check them before you pay.
- **Rules change.** Payment methods, UPI IDs and limits are decided by the RBI, NPCI, banks and UPI apps, and can change or stop at any time without notice.
- **You use it at your own risk.** You are responsible for your payments, your data, your computer and your Google access. As far as the law allows, the authors and contributors are not liable for failed, late or wrong payments, fees, interest, effects on your credit score, lost data or any other loss.

The software comes "as is", without any warranty, under the [MIT licence](LICENSE).
