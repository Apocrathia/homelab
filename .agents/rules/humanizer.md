---
description: Remove signs of AI-generated writing from text.
globs: **/*.md
alwaysApply: true
---

# Humanizer

Rewrite AI-sounding text so it reads like the writer wrote it. Change wording,
not meaning: every fact, link, command, and code block survives. If a writing
sample of the author exists, read it first; the sample overrides every pattern
below, including the dash rule.

Decomposed from
[blader/humanizer](https://github.com/blader/humanizer) v4.0.0 (commit
a48c60c2, fetched 2026-11-19). Re-sync from upstream when it drifts. The v2
additions (budgets, second-generation tells, over-correction, false-positive
guards) draw on
[Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) (MIT),
[miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop)
(MIT), [pbakaus/impeccable](https://github.com/pbakaus/impeccable)
(Apache-2.0), and the [No AI Slop manifesto](https://slopmanifesto.com).
Tone lives in [`voice.md`](../context/voice.md); reply shape in
[`output.md`](../context/output.md).

## How to work

1. Scan for the patterns below.
2. Rewrite the flagged text; do not delete content. Cover everything the
   original covers. When prose sounds like slop, the fix is a fact from the
   source, not a synonym: a word swapped for its synonym is the next tell.
3. Audit for fabrications: does the text state any fact, name, number, date,
   or citation that is not in the source? A fabrication is a defect even when
   it sounds more human than the vague original.
4. Read the result once more and cut what still sounds generated. Run the
   cheap tests.
5. Scan for over-correction: after the fixes, look for the habit that
   replaced the one you removed (table below). A rule that made the sentence
   worse is broken on purpose.

Return the rewrite plus a short list of tells that survived the first pass.

### Severity budgets

Each pattern carries a budget. **Ban**: one is a tell. **Cap**: fine once, a
tell when repeated. **Context**: counts only beside other tells. Clusters,
not isolated hits, are the signal; the budget says when a hit counts.

### Cheap tests

- Rival-name substitution: put a rival's name where the subject's is. A line
  that still reads true says nothing about the subject; rewrite it from the
  source.
- Own-sentence test: point at the sentence in each paragraph that makes it
  specifically this author's. No such sentence, no paragraph.
- Long, long, short: vary sentence length on purpose. Smooth uniform rhythm
  is the deepest tell; insert a four-word sentence.

## A. Staging instead of stating

1. Not X but Y (cap 2, all forms counted): "not just X, but Y", "it's not
   X, it's Y", "X rather than Y", or the contrast split across two sentences.
   The substitutes ("rather than", "instead of", "without the") count too.
   State the thing directly.
2. One-line closers and dramatic fragments (cap 2): "That is the real win.",
   "Read that again.", a sentence that restates the paragraph above it.
   Delete.
3. Sayings that sound deep (ban): "at its core", "the real question is",
   "the heart of the matter", "X is the Y of Z". Say the plain thing.
4. Staged run-up (ban): "Let's dive in", "here's what you need to know",
   "Here's the thing", any throat-clearing before the point. Start at the
   point.
5. Arguing with no one (ban): "This isn't about X", "Some might say... but",
   "To be clear", "Don't get me wrong". Drop the strawman; keep the claim.

## B. Rhythm by rule

6. Forced triads (cap): ideas arrive in threes to sound complete. Use the
   number the meaning has.
7. Repeated sentence openings (cap): several sentences starting with the same
   subject. Merge or vary.
8. Dash saturation (cap): existing operator prose keeps its dashes; new
   agent-authored prose adds none (operator ruling, 2026-11-25). Density is
   the tell on inherited text. Period, comma, colon, or parentheses instead.
9. Stacked qualifiers (cap 1): "to be fair", "could potentially", "might
   arguably". One qualifier at most; commit to the claim.
10. Hyphenated pairs everywhere (cap): keep the hyphen only before a noun
    ("a well-known tool", but "the tool is well known").
11. Passive voice and missing subjects (context): name the actor when it
    clarifies.

## C. Inflation and borrowed authority

12. Overused AI words (ban): actually, additionally, crucial, deep dive,
    delve, enhance, garner, highlight (verb), intricate, key (adjective),
    robust, seamless, leverage, unlock. Use the plain word. A word that is
    literal for the trade passes: a climbing harness, bespoke tailoring, a
    seamless knit, genuine parts. The project's own names pass too.
13. Inflated significance (ban): "stands as a testament", "pivotal moment",
    "plays a key role", "underscores its importance", "evolving landscape".
    State the fact.
14. Vague connection (context): "associated with", "linked to", "tied to"
    without saying how. Say the relation.
15. Shallow -ing phrases (cap): "highlighting", "ensuring", "showcasing",
    "reflecting" bolted onto a fact. Cut the tail.
16. Sales language (ban): rich, profound, groundbreaking, renowned, nestled,
    breathtaking, diverse array. Describe plainly.
17. Borrowed authority (ban): "experts argue", "industry reports", a list of
    outlets without context. Name a specific source or drop the claim.
18. Avoiding is, are, and has (context): "serves as", "stands as", "boasts",
    "features". Use the simple verb.

## D. Formatting by rule

19. Bold as decoration (cap): bold without a reason, or a vertical list where
    every item carries a bold label and a colon. Remove the bold; keep the
    content.
20. Decorative headings (context): title case on every main word, emojis or
    arrows as decoration, horizontal rules between every section. Follow the
    document's existing heading style.
21. Curly quotation marks where the format uses straight quotes (context).
    Weak signal alone; fix with the rest.

## E. Leftovers from the chat and the draft

22. Chatbot residue (ban): "I hope this helps", "Great question!", "let me
    know". Delete.
23. Knowledge-limit disclaimers (ban): "as of my last update", "based on
    available information". State what is known or mark the gap once.
24. A heading repeated in the first sentence below it (ban). Delete the
    sentence.
25. Writing about the document instead of its subject (ban): "was added to
    replace", "generated from", legends describing layout. Write about the
    subject.

## F. Writing for the wrong reader

26. Re-explaining what the reader knows (context): restating the problem,
    walking through the diagnosis, proving the plan with numbers the reader
    already has. Answer first; trim the run-up.

## G. Second-generation tells

These look like good copy, which is why they survive review.

27. Virtue words about the writer or the work (ban): honest, calm, quiet,
    thoughtful, careful, intentional. Prose never calls itself honest; show
    it with a fact or an admission. A literal use passes: a quiet room, calm
    water, genuine parts.
28. Two-fragment headings (cap 1): "Short menu. Long list of regulars."
    Spend the one where it lands hardest.
29. Number-pair headings (cap 1): "Four projects, four very different
    problems." Say what the section holds.
30. Negation runs (cap 1): "No forms, no back-and-forth." Keep one only when
    each item is a refusal the reader can check.
31. Stat strips (cap): a row of three or four numbers, each over a one-word
    label, decorating a summary. Each number belongs in the sentence it
    proves; a strip only of plain facts the source gives.
32. The default cast (ban): Priya, Okafor, Elara; Fieldnote, Kestrel,
    Halcyon. The example names every model reaches for. Names come from the
    source, or none.
33. Perfect evenness (cap): every item the same length, every paragraph the
    same arc. Spend words where the material is; one item may run long, one
    may be two lines.
34. The stale year (ban): an "as of" date, version, or copyright line the
    text asserts that has drifted. Check the dates the text claims.

## H. Truth defects

Slop of meaning, not just style. A defect even when the prose reads clean.

35. Speculative gap-filling (ban): a guess dressed as fact: "the founder
    likely started small", "she maintains a low profile". State the gap
    plainly or drop the sentence.
36. False ranges (ban): "from X to Y" where X and Y are not on a meaningful
    scale: "from first touch to final invoice". Name what it actually
    covers.
37. Temporal runway clichés (ban): "In today's fast-paced world", "in an era
    of rapid technological disruption" setting an indisputable scene before
    an ordinary point. Start at the point.
38. Invented specifics (ban): numbers, names, dates, quotes produced as
    decoration because detail persuades: "38% fewer re-runs", "Batch No.
    047", a testimonial from "Sarah Chen, VP Engineering". Detail comes from
    the source; without it, a plainer line.

## Over-correction: what the rules themselves produce

Each fix breeds the nearest substitute. After the fixes, look for the habit
that replaced the one you removed.

| Rule applied            | Habit it breeds                  | Counter                                       |
| ----------------------- | -------------------------------- | --------------------------------------------- |
| Dash saturation cut (8) | semicolon spray, comma splices   | pick the relation: colon, period, parentheses |
| No "not X but Y" (1)    | "rather than", "instead of"      | count them together; state the positive       |
| No hype words (12, 16)  | calm vocabulary: quietly, steady | a fact in place of any adjective              |
| Avoid triads (6)        | everything in pairs              | as many items as there are                    |
| Be specific (38)        | invented numbers and anecdotes   | facts from the source, or a plainer line      |
| Punchy rhythm (B)       | a drumbeat of fragments          | one sentence a section may run long           |
| Closers cut (2)         | every paragraph ends flat        | end on the last concrete fact                 |
| Run-up cut (4)          | telegraphic prose, no connective | a transition word on its own is fine          |
| Vary openings (7)       | synonym cycling                  | repeat the clearest word                      |
| De-slop everything      | a new uniform house voice        | the author's sample overrides                 |

## When not to act

Leave the text alone when it is quoted material, code, or the author's own
informal voice (chat logs, commit messages, notes). Informal human writing is
not slop; over-editing it is the failure mode, not the fix. A pattern list is
a detector, not a law: if the meaning reads clean and the voice is the
author's, ship it.

Look for clusters, not isolated tells. A single em dash means nothing; dashes
plus a forced triad plus "vibrant tapestry" plus a generic conclusion is a
confession. Not reliable on their own: perfect grammar, mixed registers,
formal vocabulary, one "however" or "additionally", curly quotes, one short
emphatic sentence, unsourced claims.

Signs of a human hand; preserve them. Specific, unusual, hard-to-fabricate
detail; sentence-length variety; mixed feelings and unresolved tension;
genuine asides and self-corrections; dated, era-bound references. Models
round off specifics; humans hoard them.
