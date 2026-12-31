# Connecting Gmail

CardDocket can connect in two ways, and only reads mail with either. They differ in setup time, and in what someone could do if they stole the saved key.

**Whichever you choose, the key stays on your computer**, in `~/.carddocket/settings.json`, and is sent only to Google. It is not encrypted by CardDocket, so keeping that computer and folder safe is your responsibility. Never share the key, and never paste it into an issue.

| | App password | Google sign-in |
|---|---|---|
| Time | about 2 minutes | about 10 minutes |
| The saved key can | open your whole mailbox, and send mail | read your whole mailbox |
| Lasts | until you delete it or change your Google password | 7 days, or longer once the project is published |
| Works with work and school accounts | often blocked | often blocked by the administrator |

Gmail has no permission for "only bank mail". With either way, it is CardDocket's own code that asks for card mail and nothing else. The searches are `SEARCH` in [`alerts.py`](../carddocket/alerts.py) and `STATEMENTS` in [`sync.py`](../carddocket/sync.py).

## Option A: app password

1. Turn on [2-Step Verification](https://myaccount.google.com/signinoptions/twosv).
2. Open [Google app passwords](https://myaccount.google.com/apppasswords). Type `CardDocket` as the name and press **Create**.
3. Copy the 16 letters into CardDocket. Spaces do not matter.

To stop it, delete the password on the same page. Google also deletes app passwords when you change your Google password.

## Option B: Google sign-in, read-only

You make your own small Google project, so the permission is between you and Google. Do this on the computer that runs CardDocket.

1. Create a project in the [Google Cloud console](https://console.cloud.google.com/projectcreate). It is free.
2. Turn on the [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com) for it.
3. Set up the [sign-in screen](https://console.cloud.google.com/auth/overview). Choose **External** and use your own email address where it asks.
4. Under [Audience](https://console.cloud.google.com/auth/audience), add your Gmail address as a test user.
5. Under [Clients](https://console.cloud.google.com/auth/clients), create a client of type **Desktop app** and download its JSON file.
6. In CardDocket, choose **Use read-only Google sign-in instead**, paste the contents of that file, and press **Continue to Google**.
7. Google warns that the app is not verified. That is expected, because the app is your own project. Continue and allow it to read your mail.

**The 7 days.** While the project's status is *Testing*, Google ends the sign-in after 7 days, and CardDocket asks you to connect again. You can press **Publish app** under Audience, then connect once more. Google may ask for more details or show limits for unverified apps, and its rules can change. If that gets in the way, use an app password.

The JSON file you downloaded is no longer needed once you are connected. Delete it from your Downloads folder.

To stop it, remove the app from your [Google connections](https://myaccount.google.com/connections), or delete the project in the Google Cloud console.
