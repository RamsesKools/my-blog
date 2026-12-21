---
date: 2026-12-10
image: assets/opensuperwhisper-large.png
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
    A["<b>Transcribe</b>"] --> B["<b>Dictionary<br/><i>optional</i></b>"]
    B --> C["<b>Remove fillers<br/><i>optional</i></b>"]
    C --> D["<b>AI Cleanup<br/><i>optional</i></b>"]
    D --> E["<b>Expand snippets<br/><i>optional</i></b>"]
```

- **Transcribe:** a speech model like Parakeet or Whisper turns your voice into text. I use Parakeet Ultra.
- **Dictionary:** no AI, just case-insensitive find and replace on whole words. You tell it that `git hub` should be written as `GitHub`, and it swaps every match. Regex rules work too.
- **Remove fillers:** a regex that deletes a fixed list of words. The English one is `\b(um|uh|uh huh|er|ah|hmm|mm)\b,?\s*`, and you can edit it.
- **AI Cleanup:** the text goes to a language model, along with instructions to fix punctuation, casing, and style. I use Qwen2.5 7B.
- **Expand snippets:** find and replace again. A trigger phrase like "my email" gets swapped for the text you saved. It runs last, so the AI can't rewrite it.

Both models can run locally.
I use this setup on my M5 and M1 MacBooks without much latency, though Qwen sometimes has a cold start on the first dictation.

## Hands off, or not

I personally only use push, hold, and release.
But the developers have also been working on going completely hands-free, like ending a dictation with a [spoken stop phrase](https://github.com/my-monkeys/OpenSuperWhisper#everyday-use), or [answering your coding agents by voice](https://github.com/my-monkeys/OpenSuperWhisper#answer-your-coding-agents-by-voice).

## What I hope they improve

- **Resuming music.** My music pauses when I start talking, but it doesn't resume afterwards.
- **Headphones stuck in call mode.** Quite often my headphones stay in the mode they switch to when the mic is in use. Quickly starting and stopping a transcription wakes them up, and they switch back to stereo.

Both are probably more about my laptop or headphone setup than about OpenSuperWhisper, but it would be great if this would also just work!

## Try it

```bash
brew install --cask my-monkeys/tap/openmonkeywhisper
```

I've added it to the Brewfile I use for [[computer-setup|my computer setup]], so every new laptop gets it automatically.

This is [My-Monkey's community fork](https://github.com/my-monkeys/OpenSuperWhisper) of [Starmel's original OpenSuperWhisper](https://github.com/Starmel/OpenSuperWhisper).
