# WhatsApp headlines (with links)

Each morning, right after the picture goes to Telegram, a WhatsApp text arrives with every headline and a link to the full story.
It uses **CallMeBot**, a free service that sends messages to your own WhatsApp number.

## Step 1: get your CallMeBot key (2 minutes, on your phone)
1. Save **+34 644 51 95 23** in your contacts (any name, e.g. *CallMeBot*).
   (If that number doesn't answer, check https://www.callmebot.com/blog/free-api-whatsapp-messages/ for the current one.)
2. Send it this WhatsApp message exactly: `I allow callmebot to send me messages`
3. Within a minute or two it replies with your **apikey** (a number like `1234567`).

## Step 2: add two GitHub secrets (in this folder's terminal)
```
gh secret set WHATSAPP_PHONE --body "+9779XXXXXXXXX"
gh secret set WHATSAPP_APIKEY --body "1234567"
```
Use your own number with `+977` and the key from step 1.

## Step 3: test it
```
gh workflow run daily.yml -f force=true
```
About 2 minutes later you get the picture on Telegram and the headlines on WhatsApp.

Notes
- WhatsApp shows links as full web addresses (it has no hidden "click here" links); tapping one opens the story.
- If WhatsApp sending fails, the picture is still sent and Telegram tells you WhatsApp didn't go out.
- Preview the text without sending: `.venv/bin/python send_whatsapp.py preview work/news.json`
