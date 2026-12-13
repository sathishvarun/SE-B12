title: Data size, models and accuracy
audience: public
lang: en

## How much storage the CRM needs
A contact with its lead is about 2 KB. A message is about 1 KB. A call with its transcript is 5 to 10 KB. So 10,000 contacts with 20 messages each and some calls needs roughly 250 MB of database space. Backups need the same again.

## Which AI models are used
Qwen 2.5 7B (through Ollama) for agent replies and summaries, needing about 8 GB of server memory. Qwen 2.5 1.5B for quick spoken replies. Speech to text and text to speech run in the browser by default; Whisper and Indic Parler-TTS can be added on the server. If no model is running, agents fall back to fixed, safe replies, so nothing breaks.

## How accuracy is kept
Lead scores use fixed, readable rules, not guesses, so the same facts always give the same score. AI text is only used for wording replies and summaries, never for numbers, prices or discounts. Quick help answers only from help pages and records you can see, and says so when it doesn't know.
