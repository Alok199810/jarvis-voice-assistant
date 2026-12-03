import datetime
import os
import random
import re
import shutil
import smtplib
import subprocess
import sys
import webbrowser
from email.message import EmailMessage
from urllib.parse import quote, quote_plus

import plyer as pl
import pyttsx3
import requests
import speech_recognition as sr
from yt_dlp import YoutubeDL

# ----------------------------------------------------------------------
# SETTINGS - change these for your own PC
# ----------------------------------------------------------------------
MUSIC_DIR = os.path.join(os.path.expanduser("~"), "Music")
WORDS_FILE = "words.txt"

# Email: set these once in PowerShell, then restart the terminal:
#   setx JARVIS_EMAIL "yourname@gmail.com"
#   setx JARVIS_APP_PASSWORD "your-16-letter-app-password"
# Never type the password inside this file.
CONTACTS = {
    "myself": os.environ.get("JARVIS_EMAIL", ""),
    # "friend name": "friend@gmail.com",
}

# Say "open <name>" and the website opens
WEBSITES = {
    "browser": "https://www.google.com",
    "chrome": "https://www.google.com",
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "stack overflow": "https://stackoverflow.com",
    "stackoverflow": "https://stackoverflow.com",
    "github": "https://github.com/Alok199810",
    "portfolio": "https://alok199810.github.io/Alok199810",
    "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
}

# Say "open <name>" and the program opens.
# Each value is a list of things to try, in order.
APPS = {
    "whatsapp": ["whatsapp:", "https://web.whatsapp.com"],
    "vs code": ["code"],
    "visual studio code": ["code"],
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "command prompt": ["cmd"],
    "paint": ["mspaint"],
    "explorer": ["explorer"],
}

# ----------------------------------------------------------------------
# Voice engine
# ----------------------------------------------------------------------
engine = pyttsx3.init("sapi5")
voices = engine.getProperty("voices")
if voices:
    engine.setProperty("voice", voices[0].id)


def clean_for_speech(text):
    """The Windows English voice chokes on Hindi/IPA characters, so remove them."""
    # drop brackets that contain special characters, e.g. pronunciations
    text = re.sub(r"\([^)]*[^\x00-\x7F][^)]*\)", " ", text)
    # drop any remaining non-English characters
    text = text.encode("ascii", "ignore").decode()
    return " ".join(text.split())


def speak_windows(text):
    """Speak using Windows' own speech engine through PowerShell (no pyttsx3)."""
    env = dict(os.environ, JARVIS_TEXT=text)
    cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Speak($env:JARVIS_TEXT)"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        env=env, capture_output=True, text=True, timeout=180,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "PowerShell speech failed")


def speak(text):
    print(f"Jarvis: {text}")
    spoken = clean_for_speech(str(text))
    if not spoken:
        return
    try:
        speak_windows(spoken)
        return
    except Exception as e:
        print(f"Windows speech failed ({e}). Trying pyttsx3...")
    # backup: pyttsx3, one sentence at a time
    for chunk in re.split(r"(?<=[.!?])\s+", spoken):
        if not chunk.strip():
            continue
        try:
            engine.say(chunk)
            engine.runAndWait()
        except Exception as e:
            print(f"Speech error: {e}")


recognizer = sr.Recognizer()
recognizer.pause_threshold = 1
_noise_adjusted = False


def takeCommand():
    """Listen once. Returns lowercase text, or 'none' if nothing was understood."""
    global _noise_adjusted
    try:
        with sr.Microphone() as source:
            if not _noise_adjusted:
                recognizer.adjust_for_ambient_noise(source, duration=1)
                _noise_adjusted = True
            print("Listening...")
            # timeout lets the main loop wake up every few seconds so
            # reminders can fire even when you are silent
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
    except sr.WaitTimeoutError:
        return "none"

    try:
        print("Recognizing...")
        query = recognizer.recognize_google(audio, language="en-in")
        print(f"User said: {query}\n")
        return query.lower()
    except sr.UnknownValueError:
        return "none"
    except sr.RequestError as e:
        print(f"Network error: {e}")
        return "none"


def wishMe(start):
    hour = datetime.datetime.now().hour
    if start:
        if hour < 12:
            speak("Good Morning! Alok")
        elif hour < 18:
            speak("Good Afternoon! Alok")
        else:
            speak("Good Evening! Alok")
        speak("I am Jarvis. Good to see you again. Say hey Jarvis to wake me up.")
    else:
        speak("Goodbye sir")
        if hour < 12:
            speak("Have a good day!")
        elif hour >= 18:
            speak("Have a good night!")


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def notify(title, message):
    try:
        pl.notification.notify(title=title, message=message, timeout=30)
    except Exception as e:
        print(f"Notification failed: {e}")


def open_website(url):
    webbrowser.open(url)


def open_app(options):
    """Try each option until one works."""
    for opt in options:
        try:
            if opt.startswith("http"):
                webbrowser.open(opt)
                return True
            if opt == "code":
                path = shutil.which("code")
                if path:
                    subprocess.Popen([path], shell=True)
                    return True
                continue
            os.startfile(opt)  # works for exe names and protocols like whatsapp:
            return True
        except Exception:
            continue
    return False


def get_meaning(word):
    r = requests.get(
        f"https://api.dictionaryapi.dev/api/v2/entries/en/{quote_plus(word)}",
        timeout=10,
    )
    r.raise_for_status()
    return r.json()[0]["meanings"][0]["definitions"][0]["definition"]


WIKI_HEADERS = {"User-Agent": "JarvisAssistant/1.0 (personal project)"}

# Phrases that make Jarvis look something up
WIKI_TRIGGERS = (
    "wikipedia", "tell me about", "let me know about", "know about",
    "who is", "who was", "what is", "what was", "information about",
    "explain", "search about",
)
# Words removed so only the topic (e.g. "einstein") is left
WIKI_FILLER = (
    r"\b(open|and|then|please|search|find|in|on|for|about|from|wikipedia|"
    r"the|tell|let|me|us|know|who|what|is|was|are|a|an|information|"
    r"explain|give|show|to|can|you|something)\b"
)


def wiki_summary(topic, sentences=2):
    """Search Wikipedia and return a short summary, using the official web API."""
    search = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "query", "list": "search", "srsearch": topic,
                "srlimit": 1, "format": "json"},
        headers=WIKI_HEADERS,
        timeout=10,
    )
    search.raise_for_status()
    hits = search.json()["query"]["search"]
    if not hits:
        return None
    title = hits[0]["title"]
    page = requests.get(
        "https://en.wikipedia.org/api/rest_v1/page/summary/"
        + quote(title.replace(" ", "_"), safe=""),
        headers=WIKI_HEADERS,
        timeout=10,
    )
    page.raise_for_status()
    text = page.json().get("extract", "")
    # keep only the first few sentences so it is not too long to listen to
    parts = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(parts[:sentences])


def youtube_first_video(query):
    with YoutubeDL({"quiet": True, "extract_flat": True}) as y:
        info = y.extract_info(f"ytsearch1:{query}", download=False)
    return info["entries"][0]["url"]


def sendEmail(to, content):
    user = os.environ.get("JARVIS_EMAIL")
    password = os.environ.get("JARVIS_APP_PASSWORD")
    if not user or not password:
        raise RuntimeError("Set JARVIS_EMAIL and JARVIS_APP_PASSWORD first.")
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to
    msg["Subject"] = "Message from Jarvis"
    msg.set_content(content)
    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)


# ----------------------------------------------------------------------
# Reminders
# ----------------------------------------------------------------------
_last_water = None


def waterReminder():
    global _last_water
    now = datetime.datetime.now()
    key = (now.hour, now.minute)
    if now.minute in (0, 30) and key != _last_water:
        _last_water = key
        notify("Break Reminder", "Take a break and drink some water.")
        speak("Sir, time to take a short break and drink some water.")


def parse_time(text):
    """Understands '5:30 p.m.', '5 pm', '17:45'. Returns (hour, minute) or None."""
    m = re.search(r"(\d{1,2})(?:[:\s](\d{2}))?\s*([ap])?\.?m?\.?", text)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2)) if m.group(2) else 0
    ampm = m.group(3)
    if ampm == "p" and hour < 12:
        hour += 12
    elif ampm == "a" and hour == 12:
        hour = 0
    if 0 <= hour < 24 and 0 <= minute < 60:
        return hour, minute
    return None


def setReminder(reminders):
    speak("At what time do you want me to remind you?")
    when = parse_time(takeCommand())
    if not when:
        speak("Sorry, I could not understand the time.")
        return
    speak("What do you want me to remind you of?")
    content = takeCommand()
    if content == "none":
        speak("I did not catch that. Reminder cancelled.")
        return
    reminders.append((when[0], when[1], content))
    speak(f"Reminder set for {when[0]:02d}:{when[1]:02d}")


def checkReminder(reminders):
    now = datetime.datetime.now()
    for item in reminders[:]:  # copy, so removing is safe
        h, m, text = item
        if now.hour == h and now.minute == m:
            notify("Reminder from Jarvis", text)
            speak(f"Sir, here is a reminder to {text}")
            reminders.remove(item)


def wordForTheDay():
    try:
        with open(WORDS_FILE, "r") as f:
            words = [w.strip() for w in f if w.strip()]
        if not words:
            return
        word = random.choice(words)
        meaning = get_meaning(word)
        notify("Word for the Day", f"{word.capitalize()}: {meaning}")
        speak(f"The word for the day is {word}, which means {meaning}")
    except FileNotFoundError:
        print("words.txt not found - skipping word of the day.")
    except Exception as e:
        print(f"Word of the day failed: {e}")


# ----------------------------------------------------------------------
# Command handling
# ----------------------------------------------------------------------
def handle(query, reminders):
    """Returns True if a command was recognised."""

    # --- searches ---
    if "search in browser" in query or "search on google" in query:
        topic = query.replace("search in browser", "").replace("search on google", "").strip()
        open_website(f"https://www.google.com/search?q={quote_plus(topic)}")
        speak(f"Searching Google for {topic}")
        return True

    if "search in youtube" in query:
        topic = query.replace("search in youtube", "").strip()
        open_website(f"https://www.youtube.com/results?search_query={quote_plus(topic)}")
        return True

    if "play in youtube" in query:
        topic = query.replace("play in youtube", "").strip()
        try:
            open_website(youtube_first_video(topic))
            speak(f"Playing {topic}")
        except Exception as e:
            print(e)
            speak("Could not play that video.")
        return True

    if ("what is the time" not in query and "what's the time" not in query
            and any(t in query for t in WIKI_TRIGGERS)):
        # accepts e.g. "open wikipedia and search about einstein",
        # "let me know about einstein", "who is einstein",
        # "search in wikipedia einstein"
        topic = " ".join(re.sub(WIKI_FILLER, " ", query).split())
        if "open" in query and "wikipedia" in query:
            if topic:
                open_website("https://en.wikipedia.org/wiki/Special:Search?search="
                             + quote_plus(topic))
            else:
                open_website("https://en.wikipedia.org")
        if not topic:
            speak("What should I search for on Wikipedia?")
            topic = takeCommand()
            if topic == "none":
                return True
        try:
            speak("Searching Wikipedia...")
            result = wiki_summary(topic)
            if result:
                speak("According to Wikipedia")
                speak(result)
            else:
                speak(f"I found nothing on Wikipedia for {topic}")
        except Exception as e:
            print(f"Wikipedia error: {e}")
            speak("Could not reach Wikipedia. Please check your internet.")
        return True

    # --- open apps / websites ---
    if query.startswith("open ") or " open " in query:
        name = query.split("open", 1)[1].strip()
        # apps first (so "open whatsapp" launches the desktop app)
        for key, options in APPS.items():
            if key in name:
                if open_app(options):
                    speak(f"Opening {key}")
                else:
                    speak(f"Sorry, I could not open {key}.")
                return True
        for key, url in WEBSITES.items():
            if key in name:
                open_website(url)
                speak(f"Opening {key}")
                return True
        speak(f"I do not know how to open {name} yet.")
        return True

    # --- other things ---
    if "play music" in query:
        try:
            songs = [f for f in os.listdir(MUSIC_DIR)
                     if f.lower().endswith((".mp3", ".wav", ".m4a", ".flac"))]
            if not songs:
                speak("I found no songs in your music folder.")
            else:
                os.startfile(os.path.join(MUSIC_DIR, random.choice(songs)))
        except Exception as e:
            print(e)
            speak("Could not find your music folder.")
        return True

    if "what is the time" in query or "what's the time" in query:
        speak("Sir, the time is " + datetime.datetime.now().strftime("%I:%M %p"))
        return True

    if "set reminder" in query or "set a reminder" in query:
        setReminder(reminders)
        return True

    if "introduce yourself" in query:
        speak("Hello! I am Jarvis, your desktop voice assistant.")
        return True

    if query.startswith("send email") or "send an email" in query:
        try:
            speak("To whom? Say myself, or a name from your contacts.")
            who = takeCommand()
            to = CONTACTS.get(who)
            if not to:
                speak("I do not have that contact.")
                return True
            speak("What should I say?")
            content = takeCommand()
            sendEmail(to, content)
            speak("Email has been sent!")
        except Exception as e:
            print(e)
            speak("Sorry, could not send the email.")
        return True

    return False


# ----------------------------------------------------------------------
# Main loop
# ----------------------------------------------------------------------
def main():
    wishMe(True)
    wordForTheDay()
    reminders = []
    awake = False

    while True:
        query = takeCommand()
        waterReminder()
        checkReminder(reminders)

        if query == "none":
            continue

        if "goodbye jarvis" in query:
            wishMe(False)
            sys.exit(0)

        if not awake:
            if "hey jarvis" in query:
                awake = True
                rest = query.split("hey jarvis", 1)[1].strip()
                if rest:
                    # "hey jarvis open browser" in one sentence
                    if not handle(rest, reminders):
                        speak(f"Sorry, I did not understand {rest}")
                else:
                    speak("Hello sir! How can I help you?")
            else:
                print("Not awake. Say 'hey jarvis' first.")
            continue

        if "thank you jarvis" in query:
            speak("You are welcome sir!")
            awake = False
            continue

        if not handle(query, reminders):
            speak(f"Sorry, I did not understand {query}")


if __name__ == "__main__":
    main()
