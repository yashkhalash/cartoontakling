# Elvo: lower running costs

Thank you for testing the demo and for the detailed feedback. Here are our answers, and what we have already built.

## In short

- **Your target of €2 to €2.50 is realistic**, at about €2.50 per child per month for 1,000 children, by changing the voice service and recording the phrases that repeat. It is not realistic with ElevenLabs at list price, which lands near €6.
- **We suggest starting with Inworld TTS-2 Flash**, with TTS-2 as the warmer alternative. Both list English, French and Arabic, and both send mouth shapes for Rive. Please confirm the choice by ear first.
- **Your current estimate is for 20 minutes of overall interaction**, not 20 minutes of voice. In 20 minutes Elvo speaks for about 6 to 7 minutes. The rest is the child talking, thinking or being quiet.

## Three scenarios

In euros, before tax, per child per month: 20 minutes a day for 30 days, 1,000 children, with 30% of Elvo's words coming from recordings.

| | Premium | Balanced | Economical |
| --- | --- | --- | --- |
| Voice service | ElevenLabs v3 Conversational | Inworld TTS-2 | Inworld TTS-2 Flash |
| Voice | €4.27 | €1.66 | €0.85 |
| Listening (ElevenLabs Scribe v2) | €0.50 | €0.50 | €0.50 |
| AI replies and safety check | €0.98 | €0.98 | €0.98 |
| Animation (Rive) | €0 | €0 | €0 |
| Hosting, storage and traffic (our estimate) | €0.19 | €0.19 | €0.19 |
| **Total** | **about €5.90** | **about €3.30** | **about €2.50** |
| Total if 50% is recorded | about €4.70 | about €2.95 | about €2.30 |
| Effect on quality | The voice you heard in the demo | Each reply can be spoken happily, gently or with excitement | Same service, with real laughter, but the feeling of a reply cannot be directed |

Three things move these numbers most:

- **Length of Elvo's answers.** We assume 68 characters a reply and four replies a minute. With long answers of 125 characters, the economical total becomes about €3.20.
- **Share of recorded speech.** 30% is an assumption. In a first test of ten free questions it was about 14%, which makes the economical total about €2.70. Board lessons lower the cost further, because during them almost nothing is generated. If they fill 5 of the 20 minutes, the economical total falls from about €2.70 to about €2.10. The demo now counts this, so we can replace the assumption with a measurement.
- **Volume.** Inworld advertises enterprise prices from $5 per million characters. At that price, TTS-2 would also reach about €2.35. ElevenLabs offers volume discounts, but would need to be roughly 80% below its list price to reach your target.

## Voice services compared

List prices on 28 December 2026. The total uses the same assumptions as above, with 30% recorded.

| Voice | Price per million characters | Total per child | English, French, Arabic | Expressiveness | Lip sync with Rive |
| --- | --- | --- | --- | --- | --- |
| ElevenLabs v4 | €74.80 | €10.21 | Yes | Follows the meaning of the text | Letter timing |
| ElevenLabs v3 Conversational, v4 Turbo, Flash v2.5 | €37.40 | €5.93 | Yes | Follows the meaning of the text | Letter timing |
| Inworld TTS-2 | €18.70, or €11.22 on a $1,500 monthly plan | €4.43, or €3.32 | Yes | Feeling can be directed for each reply | Mouth shapes from the service |
| Inworld TTS-2 Flash | €14.03, or €7.48 on a $300 monthly plan | €3.26, or €2.52 | Yes | Sounds such as a laugh, but no directed feeling | Mouth shapes from the service |
| Google Neural2 | €14.96 | €3.91 | **No Arabic** | No feelings to choose | Only the start of each word, so less exact |
| Google WaveNet | €3.74 | €2.22 | Yes | No feelings to choose | Only the start of each word, so less exact |
| Amazon Polly Neural | €14.96, charged twice | €5.08 | Yes, Gulf Arabic | No feelings to choose | Mouth shapes from the service |
| Amazon Polly Standard | €3.74, charged twice | €2.52 | Yes | No feelings to choose, oldest technology | Mouth shapes from the service |

- **Cheaper ElevenLabs models:** v4 Turbo and Flash cost the same as the model in the demo, so changing the model saves nothing.
- **Amazon** charges the mouth shapes as a second request of the same length, which doubles its price.
- **Voice quality** is best judged by ear, so we have not given scores.

**Response time.** In one short test, ElevenLabs v3 Conversational and v4 Turbo started speaking about 0.2 to 0.35 seconds after the request, once connected. The first request took about 2 seconds. In a similar test, both Inworld models usually started after about 0.5 seconds, and Flash sometimes took up to 1.4 seconds. Google and Amazon are not tested yet. Recorded phrases do not wait for a voice service at all.

**Audio samples.** The same child-friendly sentence is ready in English, French and Arabic for four ElevenLabs models and both Inworld models. The Google and Amazon samples follow as soon as we have accounts with them. The tool that makes them is ready.

## Growing to 100,000 children

We assume that half of the day's calls fall in the busiest three hours.

| Children | Talking at the same time | New replies a second | What it takes |
| --- | --- | --- | --- |
| 1,000 | about 55 | 4 | Fits the normal limits of Inworld and Google |
| 10,000 | about 550 | 37 | Inworld's $1,500 plan. Google needs a higher quota. Too much for Polly Neural's standard limit of 8 requests a second |
| 100,000 | about 5,500 | 370 | An enterprise agreement with any of them |

The cost per child stays about the same or falls a little as you grow. The demo server is not built for these numbers. The product needs a server that can be multiplied, and compressed audio.

## What we have already built

These are in a new version of the demo:

- **Voice services:** ElevenLabs, Inworld, Google and Amazon can be switched with one setting. ElevenLabs and Inworld are tested live. Google and Amazon still need a first test with a real account.
- **Lessons at the board:** Elvo teaches like a teacher. It opens with a recorded line, then writes and points at the board without speaking. The child taps or says the answer to an exercise, and Elvo praises or encourages with a recorded line. The explanation and tapped answers use no AI, no speech recognition and no newly generated voice, so they cost nothing however many children use them. A loudspeaker button reads a step aloud for children who cannot read yet. Four example lessons (counting, adding, shapes and mixing colours) are ready in English, French and Arabic, and yours can be added the same way.
- **Hybrid voice:** greetings, praise, short lesson lines and safety lines are recorded once, then reused at no voice cost. Only the personal part of a reply is generated.
- **Quiet time:** nothing is sent or charged while the child reads or thinks. Elvo says a recorded "Take your time" after 45 seconds and once more after three minutes, then waits silently. During an exercise it waits longer, two and five minutes.
- **Visual board:** Elvo can show a sum, a word or a shape and say less aloud.
- **French and Arabic:** greetings, recorded lines, listening and mouth shapes. A native speaker should review the wording.

## Is the estimate complete?

It covers voice, speech recognition, AI replies, the safety check, content moderation, animation and hosting. OpenAI's moderation service is free. Hosting is our own estimate of €0.11 to €0.19 per child, to be confirmed with a load test. It does not cover tax, app store fees, customer support, development, or human review of safety reports.

## AI model and safety

[CHECK BEFORE SENDING: say which AI model wrote the replies in the demo the client tested.]

GPT-6 Luna is inexpensive, and we have planned the costs with it. We have not yet measured how well it explains things to children. We propose a test with a fixed set of children's questions in English, French and Arabic, scored for correctness, simplicity and warmth, before you decide.

Yes, limits and guardrails are possible, and these are in the new version:

- **Age:** language adapted to 3 to 5, 6 to 8 or 9 to 12 years.
- **Restricted topics:** a list you choose. Elvo kindly declines and suggests something else.
- **Inappropriate requests:** refused, and every reply is checked by a second AI request before it is spoken. If that check fails, the reply is not used.
- **Moderation:** OpenAI's moderation service checks both what the child says and what Elvo answers.
- **A child in distress:** signs of harm lead to a fixed, caring message to go to a trusted grown-up.

No filter is perfect, so we also recommend testing with adults first and a way for parents to report a reply.

## Permissions needed before children use it

- **ElevenLabs** prohibits products for under-18s unless it has approved them in writing. This also applies to its speech recognition, which all three scenarios use.
- **OpenAI** requires parental consent for minors, and zero data retention before processing personal data of children under 13.
- **Inworld:** we found no ban on children's apps in its terms. It offers zero data retention from its $300 plan. We recommend written confirmation.
- **Amazon** allows Polly in children's apps if the legal duties, including parental consent, are met.
- **Google** bans its generative AI services in apps for under-18s. We need its confirmation of whether WaveNet and Neural2 are covered.

## Next steps

1. We open the Google and Amazon accounts and send you the remaining samples.
2. You choose one or two voices by ear.
3. We run a one-week pilot with adults to measure the real cost and the recorded share.
4. We request the permissions above, and enterprise prices from Inworld and ElevenLabs.

Happy holidays to you and your team!

## Sources

Prices and terms were read on 28 December 2026 and converted at the European Central Bank rate of 24 December (€1 = $1.0695).
[ElevenLabs prices](https://elevenlabs.io/pricing/api), [models](https://elevenlabs.io/docs/overview/models) and [policy](https://elevenlabs.io/use-policy) ·
[Inworld prices](https://inworld.ai/pricing), [models](https://docs.inworld.ai/tts/tts-models), [limits](https://docs.inworld.ai/resources/concurrency-limits) and [data retention](https://docs.inworld.ai/portal/zero-data-retention.md) ·
[Google prices](https://cloud.google.com/text-to-speech/pricing), [quotas](https://docs.cloud.google.com/text-to-speech/quotas) and [terms](https://cloud.google.com/terms/service-terms) ·
[Amazon Polly prices](https://aws.amazon.com/polly/pricing/), [limits](https://docs.aws.amazon.com/polly/latest/dg/limits.html) and [questions](https://aws.amazon.com/polly/faqs/) ·
[OpenAI prices](https://developers.openai.com/api/docs/pricing), [moderation](https://developers.openai.com/api/docs/guides/moderation), [agreement](https://openai.com/policies/services-agreement/) and [rules for minors](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance)
