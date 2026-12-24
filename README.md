# Reo — Autonomous Operating Assistant

**Reo** is a local-first Windows desktop AI assistant you talk to. It opens apps, builds files and websites, searches the web and remembers what you tell it - with a **React + TypeScript** interface, a **FastAPI + WebSocket** core, **tiered tool safety (T0-T3)**, **multi-provider model routing**, and its own **offline brain (`reo-brain`)** trained for Reo.

![Reo's Talk screen in the Ember theme](docs/assets/reo-talk-dark.png)

*The same screen in the Paper theme - Reo follows your Windows light/dark setting, or you can pick one:*

![Reo's Talk screen in the Paper theme](docs/assets/reo-talk-light.png)

*Settings: privacy mode, theme, and how much Reo does on its own:*

![Reo settings with the Guarded, Trusted and Hands-free autonomy levels](docs/assets/reo-settings-autonomy.png)

### What Reo Does
- **A calm, readable interface:** Talk, Memory, Runs, Audit, Repair and Settings screens, a Steps panel that shows every action Reo takes, live system stats, and the provider that actually answered each reply. Ember (dark) and Paper (light) themes.
- **You choose how much it asks first:** Guarded, Trusted or **Hands-free**. In Hands-free Reo just gets on with files, projects and commands, and still asks before deleting, sending things in your name, or running code a web page suggested. Replaced files go to the Recycle Bin, so nothing is lost.
- **Listens until you stop:** take your time - Reo acts once you pause, not after a fixed number of seconds.
- **Multi-provider routing with an offline brain:** benchmarks the providers you have keys for (Gemini, Groq, OpenRouter, NVIDIA, Anthropic and more), sends big jobs to the most capable one that answers, and falls back to `reo-brain` on your own laptop when the cloud is busy or you are offline. Setup downloads the 3B brain on laptops with a graphics card and the lighter 1.5B one without.
- **Voice, vision and automation:** wake word or hotkey, local speech, screen reading/OCR, browser automation, routines, timers and background tasks.

### What Reo Does Not Do (Yet)
- **macOS / Linux:** Currently Windows-focused (Windows 10/11, Python 3.11+).
- **Unattended destructive actions:** High-risk (`T3`) operations never execute silently without explicit approval.

### Platform Support Matrix

| OS | Status | Supported Capabilities |
|---|---|---|
| **Windows 10 / 11** | Full | App launch, window control, volume/media, screenshot, clipboard, trash, notifications, wake word |
| **macOS** | Experimental | App launch, `open_path`, volume, notifications, `screencapture` (when available) |
| **Linux (X11 / Wayland)** | Experimental | App launch, `xdg-open`, `pactl`/`wpctl` volume, `notify-send`, `grim`/`scrot` |

---

A voice assistant that runs on your own Windows laptop. Hold a key, say
something, and it answers out loud. It opens programs, searches the web,
writes files, remembers what you tell it, and knows what it said to you
yesterday.

Nothing runs in the cloud except the model it thinks with, and it falls back
to a model on the machine when the network or the free allowance is gone.

## Installing it

Right-click **install.ps1** and choose "Run with PowerShell".

That one file does everything: finds Python or offers to install it, fetches
reo if you do not have it yet, builds its own private environment, asks for a
free model key without ever showing it on screen, checks your microphone and
speaker actually work, and offers to start reo when you sign in.

It is safe to run again at any time - every step checks before it acts.

```powershell
# the usual way, from inside the folder
.\install.ps1

# on a machine that has nothing at all
irm https://raw.githubusercontent.com/Nandan2008/reo-ai/HEAD/install.ps1 | iex

# ask nothing, start nothing - how it gets tested
.\install.ps1 -Unattended

# everything except downloading the offline brain
.\install.ps1 -NoBrain
```

Then double-click **run.bat**, press **Ctrl+Alt+J**, and talk.

The only thing it needs from you is a model key. Groq's free tier is enough
and takes no card. `set-key.ps1` reads it as a secure string, so it is never
echoed, never in your shell history, and never in any log - and `.env` is
gitignored, so it stays on your machine.

### The offline brain

Reo thinks with a hosted model first. When that model is busy, rate-limited or
you are offline, it falls back to **reo-brain**, a small model trained for Reo
that runs on your own laptop through [Ollama](https://ollama.com).

Setup picks the brain for your hardware and downloads it once:

| Your laptop | Brain | Reply time (measured) |
| --- | --- | --- |
| NVIDIA graphics card with 4 GB or more | `reo-brain:3b` (3.3 GB) | about 0.5 s |
| No graphics card, or a smaller one | `reo-brain:1.5b` (1.6 GB) | about 1 s on a fast processor |
| No Ollama installed | none - Reo stays cloud only | - |

On its tool-use test the 3B brain gets 49 of 51 tasks right and answers all
10 casual messages without reaching for a tool. A brain you already chose in
`.env` (`REO_OLLAMA_MODEL`) is never replaced. Installed Ollama later? Run:

```powershell
.venv\Scripts\python.exe -m reo.brain_setup          # pick, download, switch Reo to it
.venv\Scripts\python.exe -m reo.brain_setup --check  # only say what it would do
```

### How much Reo asks first

Every tool has a tier: **T0** looks, **T1** is easy to undo, **T2** has
consequences, **T3** destroys. Choose how much Reo does on its own in
**Settings -> General -> Autonomy**:

| Level | Runs without asking | Still asks |
| --- | --- | --- |
| Guarded (default) | T0 and T1 | T2 and T3, and T1 after reading untrusted web content |
| Trusted | T0, T1 and everyday T2 | shell, files, email, calls, external servers, and every T3 step |
| Hands-free | T0, T1 and T2 | sending messages or posts as you, running code a web page suggested, and every T3 step |

Replacing a file is not destructive: the old version goes to the Recycle Bin
first, so Reo can rewrite a project without stopping to ask. Commands that
could wreck the machine are always refused, at every level.

### Listening

Reo listens until you stop talking, not for a fixed number of seconds. Take
your time - once you have been quiet for a moment (2.5 s by default), it acts.
A 60-second cap keeps a stuck microphone from listening forever. Both the
"wait for me to start" time and the pause are in **Settings -> Voice**.

### If you would rather do it by hand

1. Install Python 3.11 or newer from python.org (tick "Add to PATH"). Tested on 3.14.
2. In this folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Get a free API key at https://console.groq.com (no card needed), paste it into `.env` as LLM_API_KEY.
4. Run:
   ```
   python -m reo
   ```

Press **Ctrl+Alt+R** anywhere, ask your question, and press it again to stop.
The combination works whatever window you are in. Say "goodbye" to quit.

Three ways to summon it, set by `REO_MODE` in `.env`:

| mode | how |
| --- | --- |
| `hotkey` | Ctrl+Alt+R toggles listening. The default. |
| `wake` | Always listening, answers to "Reo, what time is it?" |
| `push` | Press Enter in its window first. |

In `wake` mode, Reo listens for its name using local speech recognition by default.
The transcript is matched against `REO_WAKE_WORDS` (which defaults to Reo and a few
common recognition variants). No audio or transcript is sent to a service.

### Being woken by its own name

Reo recognizes its name with local speech recognition by default. The optional bundled
`hey_jarvis` model is a third-party model whose trigger is "Hey Jarvis". openWakeWord
also ships `alexa`, `hey_mycroft` and `hey_rhasspy`, but no Reo model.

| | how | works today |
| --- | --- | --- |
| Hotkey | Ctrl+Alt+R. No wake word at all. | yes, reliably |
| A pretrained phrase | `REO_WAKE_PHRASE=hey_jarvis` | yes, but it is not its name |
| A model trained on "reo" | `REO_WAKE_PHRASE=C:\path
eo.onnx` | once you train one |

If you want a dedicated phrase detector, openWakeWord's training notebook generates
synthetic examples of a phrase and trains a model on a free Colab GPU; point
`REO_WAKE_PHRASE` at the resulting `.onnx` file. Training locally needs PyTorch,
which is a ~2GB download.

`REO_WAKE_ENGINE=whisper` is the fallback that allows any name with no training, by
transcribing and matching `REO_WAKE_WORDS`. It needs a cleaner microphone than a
laptop array usually gives.

The microphone is only open while it is listening, nothing is transcribed until you
stop speaking, and the transcription happens on this machine. Only a command you
actually ask is sent anywhere.

## Start it when I sign in

Double-click **install-startup.bat**. reo starts minimized whenever you sign in.
**uninstall-startup.bat** undoes it. Both just add or remove one shortcut in your
Startup folder - nothing is installed into Windows itself.

## Languages

Speak to it in any of the ~99 languages Whisper knows and it answers in the same
one. Nothing to configure: reo works the language out from the first thing it
hears and then reuses it. That matters for speed - on a 3.2 second clip,
recognition takes 2.2s with the language known and 4.5s without, so detecting
it every time was costing more than the recognition itself. If a recording
comes back empty the guess is dropped, so changing language still works.

Pin it with `REO_LANGUAGE=hi` (or `en`, `te`, `es` ...) to skip even the first
detection.

Detection only ever chooses from `REO_LANGUAGES` (`en,te,hi` by default). Left
to choose from all ninety-nine, Whisper read an Indian accent as Russian and
Spanish and wrote fluent nonsense - "Ð‘Ð»Ð°Ð³Ð¾Ð´Ð°Ñ€ÑŽ!" for a question asked in
English. It cannot now answer in a language you do not speak.

## Things you did not say

Whisper does not return nothing when it hears nothing. It invents, usually
something from its training data: "Thanks for watching!", "Subtitles by the
Amara.org community", or a phrase stuttering - "again and again and again and
again". reo used to answer these as though they had been said.

Three things stop it, because no one of them is enough. A recording whose
loudest moment never approaches speech is thrown away before transcription
(`REO_SPEECH_FLOOR`). Whisper's own judgement that a segment is silence is
believed (`REO_NO_SPEECH_PROB`). And text that loops is discarded - with the
threshold depending on how long the repeated run is, so "no no no, stop"
survives and "you you you you" does not.

## Hearing you properly

Accents are where Whisper struggles, and proper nouns are most of what it gets
wrong. "Hyderabad" came back as "Bunt", then "Abad", then "chydra bad"; "Claude"
as "cloth", "claw" and "CLA UDE"; "Reo" as "Real".

The fix that works is `REO_VOCABULARY`: a list of names it should expect. It
cannot spell a word it has never been told, and telling it costs nothing
measurable. `REO_BEAM=5` widens the search for about 0.2s.

A bigger model is the obvious other answer, and a bigger model running *here*
did not survive measurement. `small` hears an accent better, but on this laptop
it takes about 7s against `base`'s 2.3s on the same clip, and neither thread
count nor `int8_float32` moved it. Seven seconds is slower than the problem it
solves.

### How long you may talk for

Reo used to stop recording after twenty seconds. Twice in one session it did
that while he was still talking, and then answered the first half of what he
had said as though that were all of it - saying nothing about having stopped,
because the only place it said so was a console he never looks at.

Twenty seconds turned out not to be about him at all. Measured on his own
recording, grown by repeating it:

| he talks for | Groq hears it in | this laptop hears it in |
|---|---|---|
| 20s | 0.45s | 1.68s |
| 28s | 0.48s | 4.71s |
| 29s | - | **38.19s** |
| 45s | 0.82s | - |
| 60s | 1.44s | - |

Groq barely notices. The model here falls off a cliff between 28 and 29
seconds, where the clip stops fitting in one Whisper window and recognising
it takes longer than he took to say it. So twenty seconds was the *local*
model's limit, charged to him even when nothing local was going to hear him.

It is now two numbers - `REO_MAX_RECORD_SECONDS=45` when Groq is listening,
`REO_MAX_LOCAL_RECORD_SECONDS=24` when this laptop is - and reo picks by
whichever ear answered last, not by which one was configured. With Groq
unreachable every recording falls back here, and a forty-five second clip
would then take longer to recognise than it took to say.

When the limit does end a recording, that goes in the window: *"(I stopped
listening at 45 seconds, so that is all I heard)"*. The answer that follows
is to the first part of what you said, and you should not have to work that
out from the answer being odd.

### Where the hearing happens

`REO_HEARING=hosted`, the default, sends the recording to Groq's
`whisper-large-v3-turbo` - the biggest whisper there is, already on the key,
and nothing to install. Measured on the same six seconds of speech, from the
last word to the words being ready:

| | |
|---|---|
| hosted `large-v3-turbo` | **0.27s** |
| local `base` | 3.37s |

It also kills the local model's swing. The same transcription here costs 0.66s
warm and 2.4s once the laptop has been sitting idle - three and a half times,
for reasons outside reo.

**This sends your voice to Groq.** That is the trade, and it is the only part
of reo that leaves the machine apart from the questions themselves. If you
would rather it did not, `REO_HEARING=local` in `.env` puts it back: nothing
goes anywhere, at the cost of those three seconds.

The local model is loaded either way, because it is the fallback. No network,
a spent key, a bad day at Groq - anything at all that goes wrong with the
hosted ear, including failing to build the client, and reo uses the model
already sitting in memory. It says so in the console when it does.

One thing the hosted ear does better for free: it works the language out
itself. Locally that costs about as much as the transcription, so reo guesses
once and reuses the guess - which means the first English sentence of a
session would force the Telugu after it through an English model. The hosted
path is only told a language if you pinned one yourself in `REO_LANGUAGE`.
Set `REO_WHISPER_MODEL=small` if you would rather wait than repeat yourself.

To choose for yourself rather than take my word for it:

```
.venv\Scripts\python.exe diagnose.py
```

It records six seconds of you, then prints what `tiny`, `base` and `small` each
heard, with and without the vocabulary hint, and how long each took. Pick the
smallest model that gets your words right and put it in `.env`.

The voice is the limit, not the understanding: Windows only has English voices
installed here, so a Hindi reply is spoken by an English voice. Adding a language
pack in Windows Settings gives it a real one, and `REO_VOICE` picks it.

## Emotions

Reo tags each reply with a feeling ([happy], [sad], [amused], [apologetic], ...) and
speaks it at a matching pace and volume. The tag is stripped before it talks, so you
only ever see it in the printed line.

For a genuinely expressive voice instead of the flat offline one:

1. Accept the model terms at
   https://console.groq.com/playground?model=canopylabs/orpheus-v1-english
2. Set `REO_TTS=orpheus` in `.env`.

It costs a second or two per reply. If the model is unreachable Reo says so once and
falls back to the offline voice, so this is safe to leave switched on.

## Tests

```
python -m unittest discover -s tests -t .
```

That runs both suites: 497 tests, no API key needed.

`tests/test_reo.py` is the fast one - 482 tests, no microphone, no model. It
covers the things that actually broke: exit phrases with punctuation inside
them, noise transcriptions, emotion tags and repeated answers, tool failures,
history trimming keeping tool calls paired, contractions reaching the fast
path, sticky language detection, names that would write a file outside reo's
folder, and falling over to a second key, an offer of further help being cut off
the end of a reply while a real question is not, and a written program
not being kept in the conversation, and how long you may talk for
following whichever ear answered last.

The suite writes to a temp folder, deliberately and for the whole run. It
drives the main loop, and the main loop records every exchange and lets
the model remember things - which went into the real `chats.jsonl` and
`memory.json` until someone noticed "write me a game" in there twice.

`tests/test_voice.py` is the slow one, and the one that matters most. Fifteen
tests that put six seconds of real recorded speech in through a stand-in sound
card, through the real voice detector and the real speech model, and check what
comes out: he speaks straight away, he takes three seconds to begin, something
was said before he pressed the key, he presses again to stop, his empty room is
not turned into words.

That file exists because the same bug got in twice. Everything in the fast
suite that touches listening fakes the hard part - the detector is a script, or
the transcription is a lambda - so a change that broke listening entirely left
all of them green. The rule it enforces: a test of the pre-roll whose pre-roll
contains the words it then asserts on is not a test. It passes whatever the
code does. The two have to hold different words, or the test cannot tell the
outcomes apart.

It needs `diagnose.wav`, which is a recording of the owner's voice and is not
in the repository. Without it these skip. Make your own with `python
diagnose.py`.

## The window

reo opens a reactor, dead centre of the screen, with the conversation down one
side and a panel of counters down the other. `REO_UI=0` in `.env` runs it in the
console alone.

Six layers on one canvas, and the effect is in them disagreeing. The body does
not move - eighteen windings round a hub, a containment ring, and the triangle -
while four rings of instrumentation turn at different rates, two of them
backwards, and three orbits tilted out of the plane give it a near side. A sweep
runs round the graduated scale and light falls inwards into the core. The
stillness of the body is the point: a reactor that spins is a loading spinner,
and it is the still centre that makes everything round it read as
instrumentation rather than decoration.

Ice blue at rest, brighter when listening, amber when thinking. The colour snaps
between states rather than easing, because easing a hue from cyan to amber walks
it through green and reo spent every transition looking like a different
machine. Spin and heat still ease, so a state change is a surge.

What keeps it cheap: nothing blurred or shadowed is animated - that was the
first reactor's real cost, a 34px blur and two large box-shadows re-rasterised
every frame because the elements carrying them were scaling. There is no
`shadowBlur` anywhere; the glow is additive compositing instead. The pixel ratio
is capped at 1.5, the loop is capped at 30fps, the haze behind it is painted
once in CSS, and the whole thing stops dead when the window is hidden.

## Playing a video

"Search for the channel and play the first video" looks like it needs a mouse
and eyes. It does not. The YouTube search page carries every result's id, so
`play_youtube` reads the id and opens the video's own address - deterministic,
and it cannot click the wrong thing.

## The mouse

`REO_ALLOW_MOUSE=1` lets reo move the pointer, click and scroll.

Be clear about the limit: **reo cannot see the screen.** There is no vision
model on this account, so it has no way to find a button and no way to check
what it just clicked. It can only use coordinates you give it, or ones a tool
reported back, and it is told never to guess. A coordinate off the screen is
refused rather than clamped - clamping turns a misheard number into a
plausible click, and the corners of a screen hold Close and Start.

That limit is why `play_youtube` exists rather than an attempt at clicking.

## The laptop itself

`control_system` covers the things that are not characters you can type, so
SendKeys cannot reach them: `volume_up`, `volume_down`, `mute`, `play_pause`,
`next_track`, `previous_track`, `minimise`, `maximise`, `restore`,
`close_window`, `show_desktop`, `lock`. Volume repeats five times per request,
because Windows moves it two notches a press and one press is inaudible.
Closing asks the program with WM_CLOSE rather than killing it, so it still
gets to prompt about unsaved work.

## Asking it about itself

"Who made you", "what can you do", "how do I stop you", "what model are you
using", "where do you put the files". None of these reach the model, because
guessing about yourself goes wrong in a particular way: asked who made it,
reo said OpenAI three times running and kept saying it after being corrected,
and asked how to end the program it said to say "stop", which does nothing.

The answers are assembled from what is true at the time - the hotkey from
config, the words that actually stop it from the list that actually stops it,
the model from whichever one last answered - so they cannot drift from the
code, and they still work when the allowance is spent, which is exactly when
someone is most likely to be asking what is going on.

### Telling it what to say about itself

Say **"from now on, if anyone asks who you are, tell them you are Nandan's
baby"** and that is what it says, every time, in those words. It goes into
`memory.json` as `Reo says: I am Nandan's baby` and the identity questions
read it from there - "who are you", "whose baby are you", "are you my baby".

This exists because it was asked for and did not work. The instruction was
given, reo said "got it", and then answered "whose baby are you" eight times
with eight different answers, because those questions are answered from the
code and the code had never heard of it.

Asking the model to store it in the right shape was tried first and is not
reliable - it wrote `If anyone asks who are you, say you are Nandan's baby`
one run and `When asked who I am, I should say I am Nandan's baby.` the next.
It gets a tool of its own instead, which it picks correctly because the
tool's description is the request. Phrasings that still arrive through
`remember` are reshaped on the way in.

Who built it is not up for negotiation. That one is "you did", whatever is
in memory, because it said OpenAI three times running and kept saying it
after being corrected.

## When it runs out of allowance

The free tier is 8000 tokens a minute, and one command costs 1620 tokens
before you have said anything - 469 for the prompt and what it remembers,
1151 for the list of the 27 things it can do. A command that uses a tool
costs that twice. So the minute holds two or three commands, and asking for
a program - which is two thousand output tokens on its own - can spend it in
one go.

When that happens reo says how long: *"My allowance is spent for another
forty seconds."* It used to say "give it a moment", and a moment is not
seven minutes. Then say **"try again"** and it asks the question again - he
asked for a game twice, word for word, because the first attempt spent the
allowance and took the question with it.

Three things keep it out of the way:

- A second key, or the local model, answers while the first is benched.
  `qwen2.5` on this laptop is never rate limited, only slower.
- A program reo writes is not kept in the conversation afterwards. The whole
  file used to sit in the history and be resent on every request for the
  next four turns, so writing a game made the next four questions fail too.
  The file is written in full; what is kept is a note of its length.
- The tools go on every request, even the ones reo is not allowed to use
  them in. Leaving them off saves 1151 tokens and was tried; asked five
  ordinary questions with no tools attached, gpt-oss tried to call one twice
  and groq answered 400 "Tool choice is none, but model called a tool", which
  reaches you as "Something went wrong reaching my brain". A third came back
  empty. With the tools attached, nothing failed.

## Taking it back

Reo is driven by speech, and speech mishears. "Turn it down" comes back as
"turn it up". Say **"undo that"** and it goes back.

What it will put back: the volume, mute, the media keys, a window it
minimised or maximised, showing the desktop, and a file it wrote over. The
window one remembers *which* window - by the time you change your mind
something else is in front, and restoring "the window in front" would be the
wrong window.

What it will not: locking the screen, and closing a program. Reo cannot
unlock anything, and a program that has closed has already decided what to do
about unsaved work. Doing either of those also clears the record, so "lock
the screen" then "undo that" does not quietly put the volume back to where it
was five minutes earlier.

It is one step, not a stack, and undoing is not itself undoable - saying it
twice tells you there is nothing left rather than turning the volume up
again. It never reaches the model, so it still works when the allowance is
spent.

## Running things on the machine

Set `REO_ALLOW_SHELL=1` in `.env` and reo can run PowerShell: files, folders,
settings, programs, system information - whatever the dedicated tools do not cover.

It is off by default, and that is deliberate. reo is driven by speech transcription
that has, on this machine, produced whole sentences out of room noise; and it reads
web pages, where text can be written to steer a model. Either can put a command in
front of it that nobody asked for. So there are three tiers:

| | what happens |
| --- | --- |
| Catastrophic | Always refused. Formatting a drive, repartitioning, deleting a system or user root, editing the boot config, deleting shadow copies. Being confirmed does not help. |
| Destructive | reo says what it is about to do and waits for you to say yes. Deleting or moving files, killing processes, shutting down, uninstalling, registry edits, downloads. |
| Everything else | Runs. |

Every command is written to `reo.log`.

## The quick answers

Asked the time, reo used to make a round trip to Groq, a tool call, and a
second round trip - about two seconds for something the machine knows
instantly. So anything deterministic is routed here first and the model is
only paid for when the phrasing is genuinely fuzzy.

Then the log was checked against it. Of **164 things actually said to reo,
the fast path answered two.** Every other plain instruction went to the
model.

What it was missing was not routes. It was that nobody talks the way
patterns are written:

| what he said | what the route wanted |
|---|---|
| "Open the brave **browser**." | `open brave` |
| "Open Google Chrome **browser**." | `open google chrome` |
| "Open the claw app **for me**." | `open claw` |
| "Close it **for me**." | `close it` |
| "Open YouTube!" | a program called YouTube |

So the manners come off before a route is matched - a leading "can you",
"hey reo", "please"; a trailing "for me", "right now", "please" - and an
article and a kind-of-thing noun come off a program's name. His Start menu
says "Brave" and "Google Chrome", and `open_app` matches it with `*name*`,
so "brave browser" matched nothing at all.

**The trim is only ever used to decide whether a route matches.** What goes
to the model is what he said, untouched; trimming that would hand it
fragments like "is that" and make the hard cases harder.

Two more things changed with it:

- A route that declines now lets the next one try. It used to end the
  search, so "open youtube" - no such program - never reached the route that
  knows YouTube is a website.
- Sites said by name with no ".com" open in the browser. Not Instagram,
  LinkedIn, ChatGPT or Google, because on this laptop those *are* installed
  programs and "open instagram" should open the one you have.

"Open chrome" deliberately still goes to the model: it matches both Google
Chrome and Chrome Remote Desktop, and picking one for you is worse than
being asked which.

### The one answer the model kept getting wrong

"What did we talk about yesterday", when nothing was said yesterday, is
answered here and never reaches the model. Asked it three times with the
real model it searched correctly, was told nothing was said, searched again
with no day at all, and reported the week before as yesterday. Being told
"nothing was said", then "do not answer with another day's conversation",
then which days *did* have something on them - none of it stopped the second
search.

A day that *does* have something on it still goes to the model, because
summarising a conversation is a thing only the model can do.

### What they cover

Time, date, battery, memory, disk, uptime and arithmetic, straight from the
machine. The volume, mute, the media keys, the windows, locking the screen.
Opening a program or a website. Undoing the last thing. What reo is, who
built it, how to stop it. And the day nothing was said on.

Each pattern has to match the whole sentence, so "what time is it" is instant
while "what time is it in Tokyo" still goes to the model, where it belongs.

## What it knows

It answers from its own knowledge, and searches the web when the answer could have
changed - who holds an office now, today's news, a current price. When the search
snippets do not hold the answer it opens one of the results and reads it, so it can
tell you a live figure rather than handing you a browser tab.

For a fact that does not change it reads Wikipedia instead, through Wikipedia's
own API rather than by scraping the article: about 0.3s, and a written summary
rather than navigation furniture. An ambiguous word reaches the article and not
the list of articles, so "Mercury" gets the planet and "Python" the language.

It is told today's date, and told never to put a remembered year into a search. That
one rule matters: asked for the most recent World Cup it used to search for the year
it half-remembered, so the web only ever confirmed what it already believed.

## What it remembers from before

Closing reo used to throw the conversation away. Ask it something on Tuesday,
follow it up on Wednesday, and it had no idea what "it" was - and "what did we
talk about yesterday" was simply unanswerable.

Every exchange is now kept in `chats.jsonl`, and two different things are done
with it, because they want different storage.

**Carrying on.** The last three exchanges go back into the conversation at
startup, so a follow-up after a restart still has something to follow. That is
deliberately a handful of turns and not a diary: every carried message is
resent on every request, against an 8000 token minute. Anything from a
previous day is marked with its date, or "open it again" means something reo
thinks happened a minute ago.

**Looking back.** Everything ever said stays on disk and `past_chats` searches
it, which costs nothing until reo actually goes looking. That is what answers
"what did I tell you about my sister" a week later.

Three questions, not one, and they took three goes to get right:

| you ask | it searches by |
|---|---|
| "what did I tell you about my sister" | the words |
| "what did we talk about yesterday" | the day |
| "what have we been talking about" | neither - the most recent |

Only the first has a word to look for. Asked the second, reo called the
search with nothing, got "say what to look for" back, and asked *him* what he
wanted to know.

The day is reo's own idea. Given only a word to pass it invented the
parameter anyway - `past_chats({'about': '', 'day': '2026-11-10'})` - and
when that was ignored it asked for everything and answered "what did we talk
about yesterday" with a conversation from the week before. It had the right
shape and nowhere to put it.

Two more things it got wrong, both fixed by changing what comes back rather
than by telling it harder:

- Asked what was said a week ago it searched correctly, got the right
  exchanges, and then answered with what had been said *today* - which was
  also in its history, undated, because it happened today. What comes back
  now says what it is and which day it is from.
- Told "nothing was said yesterday", it searched again with no day, got the
  most recent, and dated that to yesterday. Adding "do not answer with
  another day's conversation" did not stop it. So the answer now lists the
  days that *do* have something on them, and a second search tells it
  nothing it was not just given.

And reo volunteers the day when you did not ask for one, so a word that finds
nothing inside a day is looked for outside it before giving up: asked what
you had said about Goa it searched today, found nothing, and said there was
no note about Goa - when Goa was the whole of a conversation the week before.

What gets written down is what was said out loud, not the string the model
produced. The file was holding `[neutral] She lives in Bangalore.`, and that
tag came back into the next session as something reo had said.

One line of JSON per exchange, appended. Not a single JSON array: reo is
killed by closing its window, and a half-written array is an unreadable file
where a half-written last line is one lost exchange.

It is your conversation, so `chats.jsonl` is not committed.

## What it remembers

Tell it something about yourself and it keeps it. "My name is Nandan", "I prefer
short answers", "I live in Hyderabad" - these go into `memory.json` beside the log
and travel with every request afterwards, so reo simply knows them rather than
having to go and look. Say "forget that I live in Hyderabad" to drop one.

The file is capped: 24 facts go in front of the model and 60 are kept on disk,
because every one of them is resent on every request and the free tier counts
tokens by the minute. The file is yours - plain JSON, gitignored, delete it to
start over.

What it still cannot do: see your screen or your email.

## Keeping it short

Spoken, a sentence costs about two and a half seconds, and speaking is the
most expensive part of an exchange. Reo's own prompt says "no offers of
further help" and reo made them anyway, in 13% of the replies in the log:
*"Google is now open in your browser. Let me know if you need anything
else."* *"This phrase is from the song by The Foundations. Would you like
more information about the song or the artist?"*

That last sentence is cut off before it is spoken. Measured by synthesising
both versions and comparing the audio: 2.5 seconds a reply, 52 seconds
across one session.

A real question is never cut. "Should I overwrite it?", "Celsius or
Fahrenheit?", "Which file did you mean?" - those are reo doing its job, and
there is a test holding each of them. An offer that is the *whole* reply is
left alone too, because saying something useless beats saying nothing. And
the warmth stays: trimming "Sure thing," off the front was tried, saved a
third of a second, and turned "Sure thing, digital son" into "Digital son".

## Try saying
- "Who is the prime minister of India?"
- "Explain quantum entanglement simply"
- "Open notepad"
- "What time is it?"
- "How's my battery?"
- "Open YouTube"
- "Search for best Python books"
- "From now on, if anyone asks who you are, tell them you are my baby"
- "What did we talk about yesterday?"
- "What did I tell you about my sister?"
- "Why are you slow?"
- "Remember my voice"
- "Forget my voice"
- "Try again"

## What was taken from where

Three ideas came from open-source assistants rather than from here. Each one
is named in the file that uses it, so it is findable from the code and not
only from this list.

**reo-py** - the fast path, in `reo/fastpath.py`. Route deterministically
first and only pay for the model when the phrasing is actually fuzzy. Asked
the time, reo was making a round trip to Groq, a tool call and a second round
trip, for something the machine already knew. The version here is its idea
with whole-utterance matching added, because a keyword search hijacks "what
time is it in Tokyo", and later extended from answering to acting: "turn it
up" was 1.90s through the model and is 0.00s now.

**OpenJarvis** - the SYSTEM panel beside the conversation, in `reo/stats.py`.
Counters for what the session has cost, where a plain assistant shows
nothing.

**stark-systems** - one rule about the window, which is in the comments of
`reo/hud/index.html`: never animate anything blurred or shadowed. The first
reactor here ignored it and paid for a 34px blur and two large box-shadows
being re-rasterised every frame, because the elements carrying them were
scaling. The reactor now has no `shadowBlur` anywhere and uses additive
compositing for the glow instead.

Everything else - the voice detection, the pre-roll, transcribing inside the
pause, the provider pool, the workspace, undo - is this project's own, and
most of it exists because something measurable was wrong.

## Only answering you

Say **"remember my voice"**. Reo asks for three short recordings, checks they
sound like each other, and from then on answers you and nobody else - not the
television, not someone else in the room, and not itself. **"Forget my
voice"** puts it back.

It is off until you ask for it.

A 192-number voiceprint is taken from the speech itself and compared with the
one you enrolled. Measured here before any of it was written, on two voices
saying five different sentences each:

| | score |
|---|---|
| same voice, different words | 0.684 to 0.855 |
| different voices | 0.214 to 0.283 |

A gap of 0.40, on clips of 1.8 to 3.7 seconds - which is the length of the
things you actually say. The threshold sits at 0.45, nearer the stranger's
end on purpose.

The model is SpeechBrain's ECAPA-TDNN converted to ONNX, so it runs on
`onnxruntime` alone: no PyTorch, 84MB, Apache-2.0. It needs nothing new
installed - `onnxruntime` and `huggingface_hub` already come with the speech
model - and downloads itself on first use.

### How much speech it needs

Measured, rather than guessed at - the same voice against itself and against
another, at increasing amounts of actual speech:

| voiced speech | same voice | another | margin |
|---|---|---|---|
| 0.51s | **0.454** | 0.237 | 0.22 |
| 0.70s | 0.586 | 0.291 | 0.30 |
| 1.09s | 0.706 | 0.350 | 0.36 |
| 1.41s | 0.756 | 0.283 | 0.47 |
| 2.88s | 0.891 | 0.271 | 0.62 |

Half a second of speech puts your own voice at 0.454 against a threshold of
0.45 - one hundredth from being turned away, before any of the noise and
distance of a real room. Past about a second it is never close. So anything
with under 1.2 seconds of speech in it is not judged at all.

For scale, `diagnose.wav` is six seconds long and holds **1.73 seconds** of
speech; its two halves have 1.02s and 0.77s. Both are under the bar, so reo
declines to judge either - which is the right answer, and is why they score
0.07 against each other. A sparse diagnostic recording is not what an
ordinary command sounds like, but it is a good reminder that the length of a
clip and the amount of speech in it are different numbers.

Enrolment asks for at least as much speech as verification will later get,
and tells you the number its takes agreed on. That number is the only thing
that says whether this works in your room, and you are the only one who can
hear it.

**The one thing this must never do is make reo deaf to you.** So:

- A clip too short to judge is let through, not refused. Your own
  `diagnose.wav` has a 1.7 second stretch that scores 0.086 against the rest
  of your own voice; guessing from that would make reo deaf at random.
- Anything it cannot decide - no model, no network, nothing enrolled - is
  let through.
- Enrolment checks itself. If your three takes do not agree, nothing is
  stored and reo says so, rather than locking you out.
- When it does turn something down it says so, with the score, so reo is
  never quietly ignoring you.

`voiceprint.json` is not committed. It is your voice.

## Not answering itself

He said "open youtube", once, and said nothing else at all. Then he watched
this:

```
REO  All set. Enjoy!
YOU  Enjoy!
REO  Thanks! You're welcome.
YOU  You're welcome
REO  Likewise.
YOU  Likewise
REO  Same here.
YOU  Same here
REO  Glad to be of help!
YOU  Glad to be of help!
```

Reo was hearing its own voice and answering it, around and around, until it
had spent eighteen thousand tokens and fallen back to the model on the
laptop.

The microphone is held open, because opening one costs half a second. The
moment before the key press is kept, because that half second used to be
sliced off the front of the first word. And in hotkey mode the key stays on
between commands, because having to press it for every sentence is worse.
Each of those is right on its own. Together they meant the ring that feeds
the next recording its pre-roll was filling up with reo's own voice while reo
was speaking - and then handing it back as though he had said it.

**The fix is that the ring keeps nothing while reo is talking.** The speaker
and the microphone are the same loop; reo simply stops writing to it while
its own voice is in the room, plus 0.2s for what is still on its way out of
the sound card.

**The second line is recognising its own words coming back.** Every line in
that transcript is a piece of the line above it, so a reply that reo just
said is ignored rather than answered - for fifteen seconds, which is longer
than a turn of that loop took. What he actually says gets through: "open
youtube" after "Chrome is open.", "yes" after "Should I overwrite it?",
"run it" after "I wrote game.py."

## Not quitting because whisper said so

He did not say bye:

```
You: Search MBD in the YouTube search bar.
Reo: Done. Results are showing.
You: Bye
Reo: Goodbye.
===== reo stopped: you said goodbye =====
```

"Bye" is one of the handful of phrases whisper falls back on when handed a
quiet room - with "Thank you", "you", "Okay" and "Thanks for watching" - and
it is also how reo is told to stop. So an invented word ended a session he
was in the middle of using.

Two things let it through.

**The loudness floor was being skipped.** It exists for exactly this - the
comment above it reads "whisper does not return nothing for silence, it
invents" - but it only ran when the voice detector was missing, on the
grounds that silence had already been ruled out block by block. It had not.
Silero says where speech starts and stops, not whether there was ever
anything there, and a sharp noise is enough to start it. The floor is
unconditional now.

**And quitting took a single word on trust.** It is the one thing reo does by
voice that cannot be taken back, so it now wants a voice behind it: either
the recording was loud enough and had real speech in it, or the phrase is
more than one word and not one of whisper's stock answers. "Goodbye reo" and
"stop listening" still work whispered. "Bye" out of a silent room does not.

## When something goes wrong

Reo used to die without saying anything. Every session in the log ended on
`[Press Ctrl+Alt+R to start listening]` and then simply stopped - no goodbye,
no error, no traceback. Four separate things made that possible:

- **Only stdout was being logged.** A traceback goes to stderr, so a real
  crash left the log looking like a clean startup followed by nothing. Both
  go in now.
- **No exception hook on any thread.** A crash in the barge-in watcher or the
  microphone pump printed to a stderr nobody was reading and the thread died
  on the spot, which looks like reo going deaf rather than like a bug.
- **`handle()` sat outside the main loop's try/except.** One bad reply ended
  the session.
- **The voice was unguarded.** `pyttsx3` talks to SAPI over COM, which fails
  on Windows for its own reasons, and that failure came all the way up. Reo
  is allowed to lose its voice; it is not allowed to die of it.

It now writes down why it stopped - `===== reo stopped: you said goodbye =====`
- so the log distinguishes being closed from falling over.

## Asking it where the time goes

Say **"why are you slow"** and it tells you, from its own counters, without
asking a model anything:

```
You: why are you slow
  [time] over 14 replies: heard 4.5s, thought 1.5s, spoke 3.2s, total 9.2s
  [time] the hosted voice costs about 1.15s of that per reply
Reo: About 9 seconds a reply, and most of that is listening. That is mostly
     you talking, which I cannot speed up.
```

The breakdown is printed rather than read out: spoken in full it ran to about
twenty-five seconds, which is a strange thing to sit through from something
being asked why it is slow.

Measured across 117 real replies from the log, the time divides as 4.5s
listening, 1.5s thinking, 3.2s speaking. Most of the listening is you
talking. Of the rest:

- **1.5s is the pause that means "done talking"**, waited out at the end of
  every command. Two attempts at shortening it safely are in the next section
  and neither worked.
- **The hosted voice costs about 1.15 seconds a reply.** Measured against the
  offline one on the same five sentences: 2.72s median against 1.91s. Almost
  none of that is the network - the first audio arrives in 0.21-0.50s -
  Orpheus simply speaks more slowly. `REO_TTS=pyttsx3` gets it back, and
  `REO_SPEECH_SPEED` is the dial in between.

## What a long session found

The unit suite had 435 tests passing when the real brain was driven through
twenty commands, the way he actually uses it, with every side effect stood in
for and recorded. Two things came out of that which no test had noticed.

**Reo was mispronouncing every filename it had ever written.** It said
"Opened https://youtube. com" and "Put the earlier print_primes. py back".
The function that stops gpt-oss saying its answer twice was splitting on
every dot rather than on a full stop followed by a space, then rejoining the
pieces with a space - so URLs, filenames, decimals and abbreviations all came
apart. "Version 2.0.1" was read as "version 2. 0. 1".

**Eight of the twenty-eight tools crashed on what the model actually sends.**
Fuzzed with the arguments a misheard command turns into - nothing, an empty
string, a null, a number where a word belongs - eight raised. `run_tool`
catches it, so reo does not die, but the exception becomes the answer: what
he heard was "Tool search_web failed: 'NoneType' object has no attribute
'strip'". They say what is missing now. An empty command was also being
handed to the shell and run.

The window had no tests at all, which is a strange gap for the whole visible
part of the thing. `poll()` is the page's only way in and it asks four times
a second; anything raising in there failed the call on the JavaScript side
and the window stopped updating for good, because the page cannot tell a
broken bridge from a slow one. `stats.rows()` had already frozen there once.
Each panel is fetched separately now, and a panel that fails is simply
missing for that tick.

## Tried, measured, and not shipped

Three ideas from reading around the problem. All three were measured on this
laptop, and none of them is in the code. They are written down because each
one looks obviously right until you measure it.

**Ending the wait early when the words look finished.** 1.5 seconds is waited
out after every command and the transcription is already done by then, so the
words were the obvious signal. They are not one. Whisper put a full stop on a
clip cut mid-word - *and completed the word* - while a genuinely finished
"Hello, hello" got no punctuation at all:

| audio | what came back | ends with `.?!` |
|---|---|---|
| "I am from Hyderabad." whole | `I am from Hyderabad.` | yes |
| cut at "Hyd-" | `I am from Hyderabad.` | yes |
| cut at "Hell-" | `Hello?` | yes |
| "Hello, hello" whole | `Hello, hello` | **no** |

**A model that hears whether a sentence is finished.** Pipecat's Smart Turn
v3.2 is exactly the right shape - 8M parameters, an 8.7MB int8 ONNX file,
BSD-2-Clause, 16kHz mono, one number out, `onnxruntime` already installed
here, and 28ms a check on this laptop. It was tried properly and it is a no.

The first attempt at measuring it was wrong twice over, and both mistakes are
worth recording because they both made it look broken when it was not:

- The output is named `logits` but is already a probability - every value
  comes back inside (0, 1). Putting a sigmoid on it squashed everything into
  0.50-0.73, which looks exactly like a model that has no opinion.
- The clips labelled "truncated" were cut by eye, and several of them
  contained the whole word. `faster-whisper` gives word timings, so the real
  boundaries in his recording are: I 0.00-1.12, am 1.12-1.26, from 1.26-1.42,
  Hyderabad. 1.42-1.90, Hello. 3.94-4.74, Hello. 5.42-5.82.

Relabelled from those timings, with every clip contiguous from 0.0, it scores
**11 of 14** - a model that works. But that test cuts the audio dead at the
stopping point, and that is not what reo has in hand. Reo asks this question
after hearing 0.45s of quiet. Appending the real room tone that follows in
his own recording, which is what the recorder would actually pass it:

| what he had said | says finished | should be |
|---|---|---|
| "...Hyderabad." then quiet | 0.928 | finished |
| the whole thing then quiet | 0.765 | finished |
| "I" then quiet | **0.979** | unfinished |
| "I am" then quiet | 0.031 | unfinished |
| "I am from" then quiet | **0.979** | unfinished |
| mid-"Hyderabad" then quiet | **0.882** | unfinished |
| mid-"Hello" then quiet | **0.985** | unfinished |

Four of eight, and the failures are the ones that matter: it is 98% sure he
has finished after "I am from". That is the "Abad" bug - reo stopping
recording mid-sentence and transcribing half of it - with a model's
confidence behind it, and no threshold separates 0.979 from 0.928.

`transformers` was installed to settle whether this was a feature mismatch.
It is not: its `WhisperFeatureExtractor(chunk_length=8)` and faster-whisper's
own extractor produce the same (80, 800) log-mel and **identical** scores to
three decimal places, on every clip. So the features were never the problem,
no dependency was needed, and `transformers` has been uninstalled again.

One honest caveat on the other side: this is one six-second diagnostic
recording, and an odd one - the word "I" occupies 1.12 seconds of it. The
model may well do what it says on ordinary conversational speech. But it
would have to be measured on recordings of him actually pausing mid-sentence
before it could be trusted to end a recording, and there are none. The
published 94% figure is measured on the model's own test distribution.

**Groq's prompt caching.** The docs say cached tokens do not count towards
rate limits, which would matter enormously: the limit reo actually hits is
8000 tokens a minute against 1620 a request, 1151 of that being the list of
the 27 things it can do. Caching is real - `usage.prompt_tokens_details.
cached_tokens` came back as 1536 of 1731 on one request, 89% of it free. But
it fires when it feels like it, and it cannot be steered:

| request | as it is | static prose first |
|---|---|---|
| 1 | 0 | 0 |
| 2 | 0 | 256 |
| 3 | 0 | 0 |
| 4 | **1536** | 256 |
| 5 | 0 | 0 |
| 6 | 0 | 0 |

The theory was that today's date and everything reo remembers - both of which
change - sat in front of the static prose and broke the exact prefix match. So
they were moved after it. It cached *less*. The change was reverted.

Measured free-tier limits for `openai/gpt-oss-120b`: 30 requests a minute,
8000 tokens a minute, 1000 requests a day.

## Troubleshooting
- Reo doesn't hear you: lower REO_SILENCE_THRESHOLD in .env (e.g. 0.005).
- It cuts you off or never stops listening: raise it (e.g. 0.02).
- Wrong mic: set your default input device in Windows Sound settings.
- "Rate limit" errors: the free tier allows 8000 tokens a minute, which one
  tool-heavy question can spend by itself. Add a second key - LLAMA_API_KEY,
  OPENROUTER_API_KEY or GEMINI_API_KEY in `.env`, or run `set-key.ps1` - and reo
  benches the spent one for a minute and asks the next instead. The window's
  KEYS row shows how many are live.
- "Model does not exist" errors: Groq retires models. Pick a current chat model from
  https://console.groq.com/docs/models and set LLM_MODEL in .env.
- Reo mishears words: set REO_WHISPER_MODEL=small in .env (more accurate, slower).
- Only ever speaking English? Set REO_LANGUAGE=en to skip even the first detection.
- To switch providers (Gemini, OpenRouter, local Ollama), change LLM_BASE_URL / LLM_MODEL in .env. No code changes needed.

## Contributing & Security

- See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, test commands (`pytest -q` and `cd ui && npm test && npm run build`), and PR guidelines.
- See [SECURITY.md](SECURITY.md) for vulnerability reporting and our loopback/redaction security model.

## License

Released under the [MIT License](LICENSE).

