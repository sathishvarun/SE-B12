title: Setup for owners and admins
audience: admin
lang: en

## Adding people and seats
Setup › Users shows active users against your seat limit. Invite a person or approve a request from Setup › Access requests; they get an email to set their password. Deactivate people who leave: they lose access at once and the seat is freed.

## Departments and heads
Setup › Departments lets you create departments and choose a head for each. Quick help sends unanswered questions to the matching head: billing questions to Accounts, campaign questions to Marketing, customer and deal questions to Sales, everything else to Support.

## Mail setup
Mails go out through Google Workspace SMTP relay from skminimart.com addresses. Set SMTP_HOST=smtp-relay.gmail.com in the .env file and allow the server's IP in the Workspace admin console. Until then, mails are saved in Setup › Mail outbox so you can check them.

## WhatsApp setup
Connect the WhatsApp Cloud API by putting WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_VERIFY_TOKEN and WHATSAPP_APP_SECRET in the .env file, and set the webhook URL to /webhooks/whatsapp. Until then, WhatsApp messages are kept in the inbox marked "WhatsApp not connected".

## Company rules
Setup › Company sets the MQL and SQL scores, the discount limit, the default meeting mode and whether agents are paused.
