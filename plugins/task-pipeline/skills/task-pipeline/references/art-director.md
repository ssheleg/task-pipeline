# The art director: one prompt, three judges, one verdict

Load this when a node changes what a person sees (a brief with a `surface_class`) at
stage 3 and stage 10. The owner's standing rule of 2026-12-01 (agents database rule R67,
decision D-141, pattern `art-director` 1.0.0): every design work gets an art director who
gives the final verdict over three or more judges of other model families, and the
harness starts design from one prompt. The persona walk ([`design-review.md`](design-review.md))
asks whether users can use the surface; the art director asks whether it is good enough
to ship and what to change.

## The record

One file per surface, `docs/design/<surface>/art-director.json`, a filled copy of
`templates/art-director.json` (`art-director/1`). The template carries the methodology's
defaults and the field rules; `scripts/visual_gate.py` reads it.

## The protocol

1. Brief, stage 3. The person's prompt, then every typical question answered: their words
   win (`source: person`), the rest take the template's default (`source: default`):
   brand-pack tokens, air, typography, motion with a calm fallback, light and dark, phone
   first, two OG variants, `ttfb` at most 800 ms, at least 50 FPS, low-end
   simplification, reduced motion, contrast 4.5:1 on the real background, SEO and AEO,
   analytics, contacts. Goal, audience and contacts nobody answered stay in `brief.open`
   with the default that applies meanwhile; they never stop the run. Gate:
   `visual_gate.py brief <file> --class <c>` exits 0.
2. Measure. Each checklist item is `pass` with its evidence, `fail`, or `unknown`; an item
   nobody measured is `unknown`, and unknown is never a pass.
3. Judge. Three or more seats, one per model family, none of the generator's family, blind
   to which model made the work, scoring every criterion from 0 to 1 over the screenshots.
   Seats spanning 0.3 or more on a criterion mark it disputed.
4. Verdict. `accept`, `iterate` with directives (each a criterion and a change) or
   `reject` with its reason. An accept with a blocking item failed or unknown is refused;
   an accept decides each disputed criterion with its reason. The art director runs on
   the main tier ([`model-tiering.md`](model-tiering.md)); the spec-only tier only when the
   person asks for it.
5. Iterate on the verdict only. The next iteration lists the directives it carries in
   `applies` and keeps the hero image (a replacement needs `hero_reason`). At most five;
   then the last verdict stands, and an iterate there goes to the board, not to ship.

Each verdict also goes to the run ledger, so the node's own ledger holds it:
`art: <stage id> - surface <name> - iteration <n>/5 - <decision> - <ISO-8601>`;
`scripts/stage_checkpoint.py` carries it into that stage's checkpoint.

## The gates

| Stage | Command | Owed on |
|---|---|---|
| 3, spec | `visual_gate.py brief <file> --class <c>` exits 0 | `flagship`, `product`, `ad` |
| 10, acceptance | `visual_gate.py verdict <file> --class <c>` exits 0 | the same |

On `internal` the record is recommended and a recorded `declined` with its reason passes;
a gated class cannot decline. The `visual` certification tier reads the record beside the
contact sheet ([`certification.md`](certification.md)).

## Rationalizations

| Excuse | Answer |
|---|---|
| "Two judges agreed, a third adds nothing." | Three families is the rule; two seats can share a blind spot. |
| "The generator's family judges best." | It shares the generator's taste; it may direct, never judge. |
| "The page is fast, `ttfb` need not be measured." | Unmeasured is `unknown`, and an accept over it is refused. |
| "A sixth pass would get it right." | Five is the limit; the last verdict stands and the rest goes to the board. |
