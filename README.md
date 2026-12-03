# Jarvis - Python Voice Assistant

A desktop voice assistant for Windows, written in Python. Say **"hey Jarvis"**, then give a command. Jarvis listens through your microphone, understands the command, and replies by voice.

Built as a classroom project to teach students how speech recognition, APIs and simple rule-based logic work.

## Features

- Wake word: "hey Jarvis" (standby: "thank you Jarvis", exit: "goodbye Jarvis")
- Open websites and apps: browser, YouTube, Google, GitHub, WhatsApp, VS Code, Notepad, Calculator
- Search Google and YouTube, play the first YouTube result for a song
- Read Wikipedia summaries aloud ("tell me about Einstein")
- Tell the time
- Voice reminders and a drink-water break reminder
- Play random music from your Music folder
- Send email through Gmail (optional)
- Word of the day from `words.txt`

## Requirements

- Windows 10 or 11
- Python 3.12 (PyAudio may not install on very new Python versions)
- A microphone and an internet connection

## Setup

```powershell
git clone https://github.com/Alok199810/jarvis-voice-assistant.git
cd jarvis-voice-assistant
py -3.12 -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python jarvis.py
```

## Example commands

| Say | What happens |
|---|---|
| "hey Jarvis" | Wakes Jarvis up |
| "open browser" / "open YouTube" / "open WhatsApp" | Opens it |
| "search in browser python tutorials" | Google search |
| "play in YouTube Kesariya" | Plays the first result |
| "tell me about Einstein" | Reads a Wikipedia summary |
| "set a reminder" | Asks for a time and a message |
| "thank you Jarvis" | Back to standby |
| "goodbye Jarvis" | Exits |

## Email setup (optional)

Never put your password in the code. Create a Gmail App Password and store it as environment variables:

```powershell
setx JARVIS_EMAIL "yourname@gmail.com"
setx JARVIS_APP_PASSWORD "your-16-letter-app-password"
```

Restart the terminal, then say "send email".

## How it works

1. **Listen** - `takeCommand()` records your voice and converts it to text
2. **Understand** - `handle()` matches keywords in the sentence
3. **Act** - opens a site or app, fetches data, or sets a reminder
4. **Speak** - `speak()` reads the answer aloud using Windows speech

## Customise

- Add websites in the `WEBSITES` dictionary
- Add apps in the `APPS` dictionary
- Add words to `words.txt`

## Credits

Based on an open-source "Jarvis"-style Python desktop assistant tutorial project, with new features and fixes added. <!-- If you are using someone's repo as the base, link it here. -->

## License

MIT
