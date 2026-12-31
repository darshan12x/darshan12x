# CardDocket on a Linux mini PC

This repository is a home-network build of [CardDocket](https://github.com/kartikpuri95/CardDocket), Kartik Puri’s MIT-licensed app for Indian credit-card bills. Upstream commit: `f1a731e8df983b07c4cf612fd6a2d85f8e9fa156`. The original README is in [docs/upstream-readme.md](docs/upstream-readme.md). The MIT license and copyright notice are in [LICENSE](LICENSE).

CardDocket reads card mail from Gmail, keeps bills on the machine that runs it, and helps you pay from your own UPI app. It never moves money.

This copy can also listen on your home LAN, behind a login. It is still not meant for the public internet. Do not forward the port on your router.

## What you need

- A Linux mini PC on the home network
- Python 3.10 or newer, or [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Git
- Disk encryption and a login on that machine. CardDocket does not encrypt `~/.carddocket`.

## Run on this computer only

Default behavior is unchanged: localhost, no login.

```sh
git clone https://github.com/darshan12x/darshan12x.git
cd darshan12x
./start
```

Open http://localhost:4840. Demo with made-up cards: `./start demo`.

## Run on the home network

1. Set a login password. It is stored as a hash in `~/.carddocket`.

```sh
./start set-password
```

You can instead set `CARDDOCKET_PASSWORD` for one run. Prefer `./start set-password` so the password is not left in the shell history or a service file.

2. Start LAN mode.

```sh
./start --lan
```

Or:

```sh
CARDDOCKET_LAN=1 ./start
```

CardDocket still listens on `127.0.0.1:4840` for setup on the mini PC. It also listens on this computer’s private LAN address, port 4840. The startup line prints that address, for example `http://192.168.1.10:4840`.

3. From a phone or laptop on the same home network, open that address and log in. Card, bill, Gmail, and payment pages stay closed until the password is accepted.

### Listen address

| Setting | Meaning |
| --- | --- |
| `CARDDOCKET_HOST` | Private LAN address to bind, for example `192.168.1.10`. Required if the machine has no private address CardDocket can see. |
| `CARDDOCKET_PORT` | Port. Default `4840`. |
| `CARDDOCKET_HOSTS` | Extra Host names the app should accept, comma-separated, for example `minipc.home`. |
| `CARDDOCKET_LAN` | Set to `1` to turn LAN mode on without `--lan`. |

`CARDDOCKET_HOST` must be a private address. `0.0.0.0` and public addresses are refused. Requests from outside private, loopback, and link-local addresses are refused. Unknown Host headers are refused, including in LAN mode.

To start at boot after the password is set:

```sh
./start set-password
./start install --lan
```

On a headless mini PC, enable lingering so the user service runs without a desktop login:

```sh
sudo loginctl enable-linger "$USER"
```

## Gmail setup

Google sign-in returns to `http://127.0.0.1:4840/oauth`. That address is the computer whose browser is open, not the mini PC’s LAN IP.

Do first-time Gmail setup in one of these ways:

1. **On the mini PC itself.** Open http://localhost:4840, log in if LAN mode is on, then connect Gmail.
2. **SSH tunnel from your laptop.**

```sh
ssh -L 4840:127.0.0.1:4840 USER@MINI_PC
```

Then open http://localhost:4840 on the laptop, log in, and connect Gmail. Keep the tunnel open until Google sends the browser back.

An app password does not use that callback, but the Gmail key is still typed into the CardDocket page. Do that on the mini PC or through the same tunnel. Do not paste app passwords, Google JSON, birth dates, or card numbers into chat.

After Gmail is connected, phones on the LAN can use the LAN address and the login password.

## Checks

```sh
./start test
```

## Safety

- LAN mode needs the login. Anyone with the password can see the cards.
- `~/.carddocket` holds the Gmail key, statement passwords, UPI IDs, and bills, unencrypted.
- Do not publish this app on the internet.

Upstream CardDocket is a personal project, not a bank or payment service. Check every amount with the bank before you pay. See the disclaimer in [docs/upstream-readme.md](docs/upstream-readme.md).
