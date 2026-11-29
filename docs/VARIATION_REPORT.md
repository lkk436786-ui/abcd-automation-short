# Variation report: how to read it

Run it any time:

```
python -m shorts_engine.gate report-variation
python -m shorts_engine.gate review-sample      # copies 5 recent Shorts to .work/review/ and prints a checklist
```

Both read `.shorts_work/fingerprints.jsonl`, which holds one compact line per Short (look vector, music vector, objects,
spoken script, title and description, and after rendering: 8 frame hashes and a pitch summary). It keeps the last 500.

There is **no official threshold** from YouTube for repetitive or template content. These numbers measure how much your own
Shorts resemble each other, so you can see drift early. They do not promise anything about how YouTube will judge the channel.

## Part 1: diversity per dimension (newest 30 Shorts)

Each row is a normalised Shannon entropy: 1.00 means the values are as spread out as 30 Shorts and the number of options allow,
0.00 means every Short used the same value.

| Row | What it counts | Bad value means |
|---|---|---|
| format | which of the 8 formats | the channel is leaning on one or two formats |
| layout | where objects stand | scenes look arranged the same way |
| transition | wipe, iris, confetti, bounce-out | every cut looks alike |
| intro look | the ABC pop-in style | the opening is a fixed template |
| camera style | orbit, dolly, sway, push | same camera feel in every video |
| stage scheme | colour harmony of the stage | backgrounds share a palette logic |
| ambient items | balloons, stars, bubbles, petals, confetti | same floating decorations |
| palette family | hue sixth of the colour wheel | every video is the same colour |
| tempo band | four BPM ranges | the music always has the same speed |
| music key | 12 keys | the music always sits in one key |
| progression | 19 chord progressions | same harmonic pattern |
| title pattern | the title template used | titles read the same |

Flags: `good` is 0.85 or more, `watch` is 0.60 to 0.85, `LOW` is below 0.60. Fix a `LOW` row first.
`title pattern` often reads `watch`: each theme only has 4 to 6 title templates (26 in total), so more templates would help.

## Part 2: template similarity

Average over every pair in the newest 30. 0 means unrelated, 1 means identical.

| Row | How it is measured | Bad value means |
|---|---|---|
| look | distance between look vectors (stage colours, camera, dance, format, layout, transition, intro) plus how many objects two Shorts share, scaled by the typical distance of two unrelated Shorts (6.70) | videos look like the same video |
| music | distance between music genomes (tempo, key, progression, timbres, groove, melody contour), scaled by the typical distance (4.26) | the music sounds alike |
| text | share of a Short's word trigrams that also appear in another Short's title and description | titles and descriptions are boilerplate |
| script | overlap of the spoken clips (words and phrases) | the voice says the same things |

Verdict per row and overall: under 0.15 `good`, 0.15 to 0.30 `watch`, above 0.30 `BAD`.
A real channel of identical Shorts scores above 0.9 on every row (this is a unit test).

## The gates that decide whether a Short is made

A planned Short is re-planned up to 5 times, and skipped (with the reasons printed) if it still fails. The pipeline never falls back to
an older template style.

| Gate | Rule | Why this value |
|---|---|---|
| look | distance of at least 3.5 from each of the last 200 Shorts | the closest two unrelated Shorts in 16,000 pairs were 3.83 apart |
| music | genome distance of at least 2.6 from each of the last 200 | the closest unrelated pair was 2.72 |
| script | the same ordered words and phrases must not appear in the last 200 | an exact repeat is the clearest sign of a template |
| text | at most 30% of its trigrams may appear in any of the last 100 | unrelated pairs score a median of 0.0 and a 95th percentile of 0.20 |
| frames (after rendering) | no frame within 14 bits (of 64) of a frame in the last 200 videos | catches two renders that look the same despite different plans |
| batch (one day) | no two Shorts share format, palette family, music key, tempo band, camera style or intro look | the daily batch must look like different videos |

The first four are checked before rendering, from the plan, so a rejected plan costs milliseconds, not minutes.
The frame check needs the rendered video.

## Simulation

`python tools/simulate_batches.py 2000` plans 2,000 daily batches of 3 without rendering and re-checks every accepted Short.
The results of the run on this laptop are in `PROGRESS.md`.

## Limits

- The thresholds are calibrated on this planner's own output, not on any outside data.
- "Look" is built from the plan, not from pixels. The frame hashes cover the pixels, but only for a coarse 9x8 grid per frame.
- The voice composer has only your existing word clips today. Script variety will grow when you record the phrases in `docs/RECORD_LIST.md`.
