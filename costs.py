"""What one child costs a month, for each voice. Prints the tables of README.md and docs/client-reply.md: python costs.py
Change the numbers below when prices or habits change. List prices in US dollars, checked on 28 December 2026."""

DOLLARS = 1.0695  # for one euro, European Central Bank, 24 December 2026
MINUTES = 20 * 30  # of the call, in a month. Not all of it is speech
REPLIES = 4  # a minute
LETTERS = 68  # in a reply. Elvo speaks about a third of the time
CHILD = 16  # seconds a minute that the child speaks
TOKENS = 2100, 450  # in and out for a reply with its safety check. An estimate, until GPT-6 Luna runs with a key

LISTENING = 0.20  # an hour, ElevenLabs Scribe v2
LUNA = 0.10, 0.50  # a million tokens in and out
HOSTING = {1_000: 0.20, 10_000: 0.15, 100_000: 0.12}  # a child, our own estimate: servers, storage, traffic and monitoring

# Inworld's plans have a fixed monthly price that is spent on speech: Developer $300, Growth $1,500. Flash for 1,000 children uses about
# $900 a month, too little for Growth, and TTS-2 uses about $1,800, enough for it.
VOICES = [  # name, dollars a million characters, extra characters a reply, times each character is charged
    ("ElevenLabs v4", 80, 0, 1), ("ElevenLabs v3 Conversational, v4 Turbo or Flash", 40, 0, 1),
    ("Inworld TTS-2, no plan", 20, 14, 1), ("Inworld TTS-2, Growth plan", 12, 14, 1),
    ("Inworld TTS-2 Flash, no plan", 15, 0, 1), ("Inworld TTS-2 Flash, Developer plan", 8, 0, 1), ("Inworld TTS-2 Flash, Growth plan from 10,000 children", 7, 0, 1),
    ("Google Neural2 (no Arabic)", 16, 15, 1), ("Google WaveNet", 4, 15, 1),
    ("Amazon Polly Neural", 16, 0, 2), ("Amazon Polly Standard", 4, 0, 2),
]


def month(price, extra, times, recorded=0.0, children=1_000):
    """Dollars for one child: voice, listening, replies with safety check, hosting."""
    replies = MINUTES * REPLIES
    voice = replies * (LETTERS * (1 - recorded) + extra) * times * price / 1e6
    listening = MINUTES * CHILD / 3600 * LISTENING
    luna = replies * (TOKENS[0] * LUNA[0] + TOKENS[1] * LUNA[1]) / 1e6
    return voice, listening, luna, HOSTING[children]


def euros(dollars):
    return f"€{dollars / DOLLARS:.2f}"


if __name__ == "__main__":
    print("| Voice | Voice only | Total, nothing recorded | Total, 30% recorded | Total, 50% recorded |\n| --- | --- | --- | --- | --- |")
    for name, *voice in VOICES:
        print(f"| {name} | {euros(month(*voice)[0])} | " + " | ".join(euros(sum(month(*voice, share))) for share in (0, 0.3, 0.5)) + " |")
    _, listening, luna, hosting = month(0, 0, 1)
    print(f"\nListening {euros(listening)}, replies and safety {euros(luna)}, hosting {euros(hosting)}. Together {euros(listening + luna + hosting)}.")
    print("\n| Children | Talking at the same time | New replies a second |\n| --- | --- | --- |")
    for children in HOSTING:
        together = children * 20 / 2 / 180  # half of the day's calls fall in the busiest three hours
        print(f"| {children:,} | {together:,.0f} | {together * REPLIES / 60:,.0f} |")
