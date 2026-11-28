# AI Telegram Work-Log Bot

Field technicians send a short Telegram message after each job. The bot uses AI to turn it into a
structured record, stores it, and lets the team search history, export to Excel and get a weekly summary.

```
Tech:  Plant North, conveyor 3, drive tripping on overcurrent, replaced the cooling fan, OK
Bot:   Saved #42
       Client: Plant North
       Equipment: conveyor 3
       Issue: drive tripping on overcurrent
       Action: replaced the cooling fan
       Parts: cooling fan
       Status: closed
```

## Features
- **AI extraction** of client, equipment, issue, action, parts and status from free text (any language),
  via any OpenAI-compatible API. Falls back to a rule-based parser, so a note is never lost if the AI call fails.
- **Search history**: `/history compressor` shows the last year of jobs for a client or machine.
- **Close jobs**: `/close 42`.
- **Export**: `/export` sends a CSV that opens directly in Excel (UTF-8 BOM).
- **Weekly summary**: `/summary`, plus an automatic post to the team group every Monday.
- **Access control**: only the Telegram user IDs you list can use the bot.
- **SQLite storage** on a Docker volume; no external database needed.

## Run
```bash
cp .env.example .env      # add your bot token and allowed user IDs
docker compose up -d --build
docker compose logs -f
```

## Tests
```bash
pip install pytest && python -m pytest -q
```
The core logic (extraction, storage, summary, CSV export) is covered by tests and has no external dependencies.

## Structure
```
app/extractor.py   AI + rule-based note parsing
app/storage.py     SQLite store, search, CSV export, weekly summary
app/bot.py         Telegram handlers and weekly job
tests/             pytest tests for the core logic
```

## Ideas to extend
Voice notes (speech-to-text), a small web page to browse/edit records, attaching equipment manuals,
or answering questions from the history with retrieval (RAG).
