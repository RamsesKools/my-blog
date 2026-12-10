---
date: 2026-12-10
slug: opensuperwhisper
tags:
  - Tools
  - AI
---

# <img src="/assets/opensuperwhisper.png" alt="OpenSuperWhisper logo" style="height:1.2em; vertical-align:middle; display:inline;"> OpenSuperWhisper

[OpenSuperWhisper](https://opensuperwhisper.com/) is a free, open-source dictation app for macOS that can run completely locally.
Hold a shortcut, start talking, let go, and your words appear wherever you were typing.

<!-- more -->

## Why I went looking

I was sitting with a baby in one hand, working on my laptop with the other, and decided it would be amazing if I didn't need two hands to type a sentence.
Some engineers I respect use speech-to-text too, so I had to give it another chance.
I just needed the right tool!

So far I didn't quite like the options:

- The built-in macOS dictation often got words wrong, especially technical terms and jargon.
- Many tools transcribe *too* precisely. Reading back your exact phrasing, including all the "umms", is not that nice.
- I wanted everything to stay local. I'm not sending my voice to some company that could clone it, or do who knows what else with it.

## What I love about it

- **It just works.** You don't need to manage the underlying models yourself.
- **Quick cleanup.** It strips the "uhmms" and other filler words from your transcript.
- **Local AI polish.** This is where the power comes in: a local Qwen model cleans up the text and aligns its style.
- **Dutch and English.** The multilingual models handle both, without any setup or config changes.

## How it works

```mermaid
flowchart LR
    A["Transcribe"] --> B["Dictionary<br/><i>optional</i>"]
    B --> C["Remove fillers<br/><i>optional</i>"]
    C --> D["AI Cleanup<br/><i>optional</i>"]
    D --> E["Expand snippets<br/><i>optional</i>"]
```

- **Transcribe:** a speech model like Parakeet or Whisper turns your voice into text. I use Parakeet Ultra.
- **Dictionary:** gets names and jargon spelled right.
- **Remove fillers:** strips the "ums" and "uhs".
- **AI Cleanup:** a language model fixes punctuation and casing, and applies your writing style. I use Qwen2.5 7B.
- **Expand snippets:** say a short phrase like "my email", and it types out the full text you saved for it.

Both models can run locally.
I use this setup on my M5 and M1 MacBooks without much latency, though Qwen sometimes has a cold start on the first dictation.

## Hands off, or not

I personally only use push, hold, and release.
But the developers have also been working on going completely hands-free, like ending a dictation with a [spoken stop phrase](https://github.com/my-monkeys/OpenSuperWhisper#everyday-use), or [answering your coding agents by voice](https://github.com/my-monkeys/OpenSuperWhisper#answer-your-coding-agents-by-voice).

## What I hope they improve

- **Resuming music.** My music pauses when I start talking, but it doesn't resume afterwards.
- **Headphones stuck in call mode.** Quite often my headphones stay in the mode they switch to when the mic is in use. Quickly starting and stopping a transcription wakes them up, and they switch back to stereo.

Both are probably more about my laptop and setup than about OpenSuperWhisper, but there's still some room for improvement.

## Try it

```bash
brew install --cask my-monkeys/tap/openmonkeywhisper
```

This is [My-Monkey's community fork](https://github.com/my-monkeys/OpenSuperWhisper) of [Starmel's original OpenSuperWhisper](https://github.com/Starmel/OpenSuperWhisper).
