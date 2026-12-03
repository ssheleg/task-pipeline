#!/usr/bin/env python3
"""spec_protocol.py: stages 0-4 as a protocol a script checks, not prose a model recalls.

`references/spec-protocol.md` is the doctrine. This file makes four of its rules
mechanical, standard library only; only `research validate` calls a model:

    loop      [--json]
              The spec loop at hand: analysis, definition, research planning,
              research by other agents, verification; who does each step, what it
              takes and what it leaves. Meanings by the thinker on tokens
              (`meanings.py write`), the text by a writer on the subscription.
    size      --reqs N --files N [--surfaces N] [--contract] [--outward]
              [--irreversible] [--cross-project] [--new-domain] [--unknowns N] [--json]
              The spec's size (S, M, L) from the brief's facts: which sections it owes,
              how deep the research goes. Small is shorter, never incomplete.
    questions SPEC [--json]
              The grill's question ledger: every question carries a class (strategy,
              tactics, known-domain, unknown). Tactics and known domains are decided
              by the agent and recorded; only strategy and a researched unknown reach
              the owner, as one batch, each with a recommended default.
    research  init DIR --tier T --question Q --author FAMILY/TIER
              plan --tier T [--json]
              check DIR [--tier T] [--json]
              validate DIR --model ID --family F [--endpoint URL] [--key-env NAME]
              The research dossier: skeleton first, sources with what was actually
              read, citations that resolve, validators of another model family.
              `validate` is the one verb that calls a model: it sends the dossier,
              blind to other verdicts, to an OpenAI-compatible endpoint and records
              the verdict in ONE call, never retried, and books its cost to the
              spend ledger (`spend.py`). The model id and endpoint come from the caller.
    check     SPEC [--tier T] [--layers FILE] [--now ISO] [--json]
              The spec is complete for its size: sections, ledger, research, no TBD;
              size M and L name their meanings (`Meanings: <file>`, a warning for now).
              Two gates, warnings until GATES_ON, findings from then: every domain in
              `Domains:` carries a passing layer-verdict/1 row of its responsible layer
              (`## Layer verdicts`), and `## Authors` names at least three actors of two
              model families (researcher, author, thinker, two reviewers of another
              family than the author) over `Iterations:` of at least 2; else the spec is
              "written by one".
              Decisions carry their origin and a better way found owes `## Exceeded`
              (order 807, spec-protocol.md section 5).
    gate      SPEC [--plan PLAN] [--board FILE] [--layers FILE] [--now ISO]
              The order spec -> board -> build: the spec passes, the board rows and
              the plan cite it; a spec with an `## Exceeded` block has the plan announce it.

Exit 0 pass, 1 findings, 2 usage.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spend  # noqa: E402  (the shared spend ledger)
import sys
import time
import urllib.error
import urllib.request

TIERS = {
    "S": {
        "sections": ["Goal", "Scope", "Requirements", "Design", "Questions", "Tests"],
        "research": {"scouts": 0, "validators": 0, "sources": 0, "primary": 0},
        "note": "short but complete: every section present and filled",
    },
    "M": {
        "sections": ["Goal", "Scope", "Requirements", "Design", "Contracts",
                     "Edge cases", "Questions", "Decisions", "Tests", "Rollout"],
        "research": {"scouts": 2, "validators": 1, "sources": 6, "primary": 1},
        "note": "two scouts in parallel, one decider, one validator of another family",
    },
    "L": {
        "sections": ["Goal", "Scope", "Requirements", "Architecture", "Data",
                     "Contracts", "Edge cases", "Non-functional", "Alternatives",
                     "Risks", "Questions", "Decisions", "Tests", "Rollout"],
        "research": {"scouts": 4, "validators": 2, "sources": 12, "primary": 2},
        "note": "up to four scouts, one decider, two blind validators of two other families",
    },
}
# A new domain owes research even in a small spec: one scout, three sources read.
DESK = {"scouts": 1, "validators": 0, "sources": 3, "primary": 1}

CLASSES = ("strategy", "tactics", "known-domain", "unknown")
BY = ("owner", "agent", "pending")
PRIMARY_KINDS = {"docs", "paper", "code", "standard", "benchmark", "measurement"}
KINDS = PRIMARY_KINDS | {"article", "community", "model"}
VERDICTS = ("agree", "partial", "disagree")
VAGUE = re.compile(r"\b(TBD|TODO|to be decided|decide later|later decide)\b|\?\?\?", re.I)
CITE = re.compile(r"\[(S\d+)\]")
# Words that usually mean a question is the owner's, or the agent's. A mismatch warns.
STRATEGIC = re.compile(r"\b(vision|concept|positioning|price|pricing|audience|brand|"
                       r"promise|business model|who is it for|meaning|naming|name the product)\b", re.I)
TACTICAL = re.compile(r"\b(library|framework|schema|format|port|endpoint|database|index|"
                      r"cache|retry|timeout|refactor|test|lint|file layout|algorithm|queue)\b", re.I)


# ---------------------------------------------------------------- size

def size(reqs, files, surfaces=1, contract=False, outward=False, irreversible=False,
         cross_project=False, new_domain=False, unknowns=0):
    score, why = 0, []
    for cond, pts, text in (
            (reqs > 8, 2, "%d requirements" % reqs), (3 < reqs <= 8, 1, "%d requirements" % reqs),
            (files > 20, 2, "%d files" % files), (5 < files <= 20, 1, "%d files" % files),
            (surfaces > 1, 1, "%d surfaces" % surfaces), (contract, 1, "a contract changes"),
            (outward, 1, "an outward effect"), (irreversible, 2, "hard to reverse"),
            (cross_project, 1, "other projects depend on it"),
            (new_domain, 1, "a domain the project has not worked in"),
            (unknowns > 0, 1, "%d material unknown(s)" % unknowns)):
        if cond:
            score += pts
            why.append(text)
    tier = "S" if score <= 1 else "M" if score <= 4 else "L"
    research = dict(TIERS[tier]["research"])
    if tier == "S" and new_domain:
        research = dict(DESK)
    return {"tier": tier, "score": score, "why": why or ["nothing raises it"],
            "sections": TIERS[tier]["sections"], "research": research,
            "note": TIERS[tier]["note"]}


# ---------------------------------------------------------------- markdown helpers

def sections(text):
    """{heading lowercased: body} for level-2 headings."""
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m and not line.startswith("###"):
            if cur is not None:
                out[cur] = "\n".join(buf)
            cur, buf = m.group(1).strip().lower(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf)
    return out


def find_section(secs, name):
    name = name.lower()
    for h, body in secs.items():
        if h == name or h.startswith(name + " ") or h.startswith(name + ":") or h.startswith(name + " ("):
            return body
    return None


def table(body):
    """Rows of the first Markdown table in body, as dicts keyed by lowercased header."""
    rows, header = [], None
    for line in (body or "").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
        elif all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        else:
            rows.append(dict(zip(header, cells + [""] * (len(header) - len(cells)))))
    return rows


def header_value(text, key):
    m = re.search(r"^\s*(?:\*\*)?%s(?:\*\*)?\s*:\s*(.+?)\s*$" % re.escape(key), text, re.M | re.I)
    return m.group(1).strip().strip("`") if m else None


# ---------------------------------------------------------------- questions

def questions(text):
    """(owner_batch, errors, warnings) for the spec's `## Questions` ledger."""
    body = find_section(sections(text), "questions")
    if body is None:
        return [], ["no `## Questions` section: the grill's ledger is owed even when empty "
                    "(write `none: <why>`)"], []
    rows = table(body)
    if not rows:
        if re.search(r"\bnone\b", body, re.I):
            return [], [], []
        return [], ["`## Questions` has no ledger table and does not say `none`"], []
    need = {"id", "question", "class", "answer", "by", "basis"}
    missing = need - set(rows[0])
    if missing:
        return [], ["ledger columns missing: " + ", ".join(sorted(missing))], []
    owner, errors, warns = [], [], []
    for r in rows:
        qid, q, cls, ans, by, basis = (r[k] for k in ("id", "question", "class", "answer", "by", "basis"))
        cls, by = cls.lower(), by.lower()
        if cls not in CLASSES:
            errors.append("%s: class %r is not one of %s" % (qid, cls, ", ".join(CLASSES)))
            continue
        if by not in BY:
            errors.append("%s: by %r is not one of %s" % (qid, by, ", ".join(BY)))
            continue
        if cls in ("tactics", "known-domain"):
            if by == "pending":
                errors.append("%s: a %s question never waits on the owner: decide it, record "
                              "the answer and its basis" % (qid, cls))
            elif not ans or not basis:
                errors.append("%s: a decided %s question needs its answer and its basis" % (qid, cls))
            elif cls == "known-domain" and not re.search(r"https?://|\[S\d+\]|[\w./-]+\.\w+|#L\d+", basis):
                errors.append("%s: a known-domain answer cites its source (URL, [Sn] or a path)" % qid)
            if cls == "tactics" and STRATEGIC.search(q) and not TACTICAL.search(q):
                warns.append("%s: reads like strategy (%s); is it the owner's?" % (qid, STRATEGIC.search(q).group(0)))
        else:  # strategy, unknown
            if cls == "unknown" and not re.search(r"research|\[S\d+\]|https?://", basis, re.I):
                errors.append("%s: an unknown is researched before it is asked: link the "
                              "research that could not answer it" % qid)
            if by == "pending":
                if not ans:
                    errors.append("%s: a question to the owner carries a recommended default "
                                  "in `answer`; the work goes on with it" % qid)
                owner.append({"id": qid, "class": cls, "question": q, "default": ans})
            elif by == "agent" and cls == "strategy":
                errors.append("%s: strategy is the owner's: mark it `pending` with a default, "
                              "or record the owner's words with `by: owner`" % qid)
            if cls == "strategy" and TACTICAL.search(q) and not STRATEGIC.search(q):
                warns.append("%s: reads like tactics (%s); can the agent decide it?" % (qid, TACTICAL.search(q).group(0)))
    return owner, errors, warns


# ---------------------------------------------------------------- decision origin and «превзошли» (order 807)

# Owner order 807 (2026-12-03): references/spec-protocol.md, section 5.
ORIGINS = ("decided", "undecided")
EXCEEDED_PARTS = ("Decided", "Found better", "How it works now")


def decision_findings(text):
    """Every decision names its origin: decided before this task (by whom, when, why) or undecided until now (who
    decides it here, when, on what basis). A spec without a `## Decisions` section owes none (size S)."""
    body = find_section(sections(text), "decisions")
    if body is None:
        return []
    rows = table(body)
    if not rows:
        if re.search(r"\bnone\b", body, re.I):
            return []
        return ["`## Decisions` has no table: each decision with its origin (decision, origin, by, when, why), "
                "or `none: <why>`"]
    need = {"decision", "origin", "by", "when", "why"}
    missing = need - set(rows[0])
    if missing:
        return ["decision origin: columns missing: %s (was it decided before, by whom, when and why)"
                % ", ".join(sorted(missing))]
    out = []
    for n, r in enumerate(rows, 1):
        name = r["decision"] or "row %d" % n
        if r["origin"].lower() not in ORIGINS:
            out.append("decision %r: origin %r is not decided or undecided" % (name, r["origin"]))
            continue
        empty = [k for k in ("by", "when", "why") if not r[k].strip()]
        if empty:
            out.append("decision %r: %s empty (an origin names who, when and why)" % (name, ", ".join(empty)))
    return out


def exceeded_body(text):
    secs = sections(text)
    body = find_section(secs, "exceeded")
    return body if body is not None else find_section(secs, "превзошли")


def exceeded_findings(text):
    """A present `## Exceeded` block names its three parts with something after each label."""
    body = exceeded_body(text)
    if body is None:
        return []
    out = []
    for part in EXCEEDED_PARTS:
        m = re.search(r"^\s*[-*]?\s*(?:\*\*)?%s(?:\*\*)?\s*:\s*(\S.*)$" % re.escape(part), body, re.M | re.I)
        if not m:
            out.append("`## Exceeded` lacks `%s:` (what was decided, what better was found, how it works now)" % part)
    return out


def better_found(dossier_dir):
    """The dossier's `## Better than decided` names a better option (present, filled and not `none`)."""
    readme = os.path.join(dossier_dir, "README.md")
    if not os.path.isfile(readme):
        return False
    body = find_section(sections(open(readme).read()), "better than decided")
    return bool(body and body.strip() and not re.match(r"\s*none\b", body, re.I))


# ---------------------------------------------------------------- research

SKELETON = """# Research: {question}

Question: {question}
Tier: {tier}
Author: {author}

## Findings

## Options

## Recommendation

## What would refute it

## Rejected

## Validation

| validator | family | verdict | note |
|---|---|---|---|
"""


def research_init(d, tier, question, author):
    os.makedirs(d, exist_ok=True)
    readme, src = os.path.join(d, "README.md"), os.path.join(d, "sources.json")
    if os.path.exists(readme):
        return "kept " + readme
    open(readme, "w").write(SKELETON.format(question=question, tier=tier, author=author))
    if not os.path.exists(src):
        open(src, "w").write("[]\n")
    return "wrote " + readme + " and sources.json"


AUTHOR_RULE = ("money by role (the owner, 2026-11-23): the thinker, the strongest model through "
               "the API, decides the meanings and key features (`meanings.py write`, tokens, no "
               "stinting); a writer agent on the subscription writes the text from them; scouts "
               "and code or mathematics specialists run on the subscription; validators answer by "
               "tokens, one call each. Every token call is booked to the spend ledger.")

LOOP = [
    {"step": 1, "name": "analysis", "stages": "0-2", "who": "the author",
     "takes": "the request, the brief, the documents stage 1 read",
     "leaves": "the gap list, the spec's size (`size`), the classed question ledger (`questions`)"},
    {"step": 2, "name": "definition", "stages": "2-3",
     "who": "the thinker on tokens writes the meanings (`meanings.py write`, `check`); for size M "
            "and L the council judges them (`consilium.py review`, `meanings.py review-brief`); a "
            "writer on the subscription writes the spec's text from them (`meanings.py writer-task`)",
     "takes": "the brief, the size, the ledger",
     "leaves": "the meanings (goal, key features, decisions with reasons, contracts, non-goals, "
               "risks, strategy questions with defaults) and the spec draft that cites them"},
    {"step": 3, "name": "research planning", "stages": "3", "who": "the author",
     "takes": "the ledger's unknown and known-domain rows, the size",
     "leaves": "the dossier skeleton (`research init`) and the roles (`research plan`): "
               "one question a scout"},
    {"step": 4, "name": "research", "stages": "3",
     "who": "other agents than the author, on the subscription: working-tier scouts with web "
            "search, and a specialist agent for code, mathematics or science",
     "takes": "one question and the dossier skeleton each",
     "leaves": "Findings, Options and sources.json with what was read; no recommendation"},
    {"step": 5, "name": "verification", "stages": "3-4",
     "who": "the author rechecks; validators of other families by tokens, one call each, blind; "
            "the council's final verdict by the strongest model on tokens; then the scripts",
     "takes": "the dossier and the spec",
     "leaves": "Recommendation, validator verdicts and Resolution; `research check`, `check` "
               "and `gate` pass"},
]


def research_plan(tier):
    r = TIERS[tier]["research"] if tier in TIERS else DESK
    roles = []
    if r["scouts"]:
        roles.append({"role": "scout", "count": r["scouts"], "tier": "work", "route": "subscription",
                      "does": "another agent than the author (a specialist for code, mathematics "
                              "or science where the host has one); web search and reading; fills Findings, Options and sources.json; "
                              "recommends nothing; what it could not open it did not read"})
        roles.append({"role": "decider", "count": 1, "tier": "thinker",
                      "does": "the thinker (the strongest model, by tokens) decides; rechecks numbers "
                              "and citations, writes Recommendation, What would refute it and Rejected; "
                              "sends gaps back to a scout, never fills them from memory"})
    if r["validators"]:
        roles.append({"role": "validator", "count": r["validators"], "tier": "deep", "route": "tokens, one call",
                      "family": "another model family than the author, each blind to the other",
                      "does": "verdict agree, partial or disagree with evidence in Validation"})
        roles.append({"role": "merge", "count": 1, "tier": "fast",
                      "does": "on any disagree: Resolution, whose evidence is stronger and why"})
    return {"tier": tier, "minimums": r, "roles": roles,
            "budget": "every token call in the spend ledger (`spend.py summary`); the host's per-run "
                      "line binds; an unknown cost is never counted as zero"}


def research_check(d, tier=None):
    errors, warns = [], []
    readme, src = os.path.join(d, "README.md"), os.path.join(d, "sources.json")
    if not os.path.isfile(readme):
        return ["no README.md in " + d], warns
    text = open(readme).read()
    tier = tier or (header_value(text, "Tier") or "").upper()[:1]
    if tier not in TIERS:
        errors.append("no `Tier: S|M|L` header and no --tier")
        tier = "S"
    mins = TIERS[tier]["research"] if tier != "S" else DESK
    author = (header_value(text, "Author") or "").lower()
    if not author:
        errors.append("no `Author: <family>/<tier>` header")
    fam = author.split("/")[0]
    secs = sections(text)
    for name in ("Findings", "Options", "Recommendation", "What would refute it", "Rejected", "Validation"):
        body = find_section(secs, name)
        if body is None or not body.strip():
            errors.append("section `%s` missing or empty" % name)
    try:
        sources = json.load(open(src)) if os.path.isfile(src) else None
    except ValueError as e:
        sources, _ = None, errors.append("sources.json does not parse: %s" % e)
    if sources is None:
        errors.append("no sources.json")
        sources = []
    by_id = {}
    for s in sources:
        miss = [k for k in ("id", "kind", "title", "url", "read", "claim") if k not in s]
        if miss:
            errors.append("source %s lacks %s" % (s.get("id", "?"), ", ".join(miss)))
            continue
        if s["kind"] not in KINDS:
            errors.append("source %s: kind %r unknown" % (s["id"], s["kind"]))
        by_id[s["id"]] = s
    counted = [s for s in by_id.values() if s.get("read") is True and s.get("kind") != "model"]
    primary = [s for s in counted if s["kind"] in PRIMARY_KINDS]
    if len(counted) < mins["sources"]:
        errors.append("%d source(s) read, tier %s needs %d (a model's answer is not a source)"
                      % (len(counted), tier, mins["sources"]))
    if len(primary) < mins["primary"]:
        errors.append("%d primary source(s), tier %s needs %d" % (len(primary), tier, mins["primary"]))
    for sid in sorted(set(CITE.findall(text))):
        s = by_id.get(sid)
        if s is None:
            errors.append("[%s] is cited and not in sources.json" % sid)
        elif s.get("read") is not True:
            errors.append("[%s] is cited but was not opened: what was not read is not evidence" % sid)
        elif s.get("kind") == "model":
            errors.append("[%s] is a model's answer cited as evidence" % sid)
    rows = table(find_section(secs, "validation") or "")
    other = [r for r in rows if r.get("family", "").lower() and r.get("family", "").lower() != fam]
    fams = {r["family"].lower() for r in other}
    if len(other) < mins["validators"]:
        errors.append("%d validator(s) of another family than %r, tier %s needs %d"
                      % (len(other), fam or "?", tier, mins["validators"]))
    if mins["validators"] >= 2 and len(fams) < 2:
        errors.append("tier %s needs validators of two different families" % tier)
    for r in rows:
        if r.get("verdict", "").lower() not in VERDICTS:
            errors.append("validator %s: verdict %r is not agree, partial or disagree"
                          % (r.get("validator", "?"), r.get("verdict")))
    if any(r.get("verdict", "").lower() == "disagree" for r in rows):
        body = find_section(secs, "resolution")
        if body is None or not body.strip():
            errors.append("a validator disagrees and there is no `## Resolution` "
                          "(whose evidence is stronger and why)")
    return errors, warns


VALIDATOR_BRIEF = """You are a blind validator of a research dossier. Another model wrote it;
you see neither its author's reasoning nor other validators' verdicts. Check that the
Recommendation follows from the Findings and the sources that were read, that numbers and
citations hold, and that What would refute it is a real test. A source with read: false
or kind: model is not evidence. Answer with one JSON object and nothing else:
{"verdict": "agree" | "partial" | "disagree", "evidence": "<the reason, one paragraph,
naming source ids>", "gaps": ["<what is missing or wrong>", ...]}"""


def blind_dossier(text):
    """The dossier without other validators' rows and without Resolution."""
    out, section = [], ""
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip().lower()
        elif section == "resolution":
            continue
        elif (section == "validation" and line.startswith("|")
              and not re.match(r"^\|\s*(validator\b|-)", line)):
            continue
        if section != "resolution" or not line.startswith("## "):
            out.append(line)
    return "\n".join(out) + "\n"


def parse_verdict(content):
    m = re.search(r"\{.*\}", content or "", re.S)
    if not m:
        return None, "the answer holds no JSON object"
    try:
        obj = json.loads(m.group(0))
    except ValueError as e:
        return None, "the answer's JSON does not parse: %s" % e
    v = str(obj.get("verdict", "")).lower()
    if v not in VERDICTS:
        return None, "verdict %r is not agree, partial or disagree" % obj.get("verdict")
    return {"verdict": v, "evidence": str(obj.get("evidence", "")).strip(),
            "gaps": [str(g) for g in obj.get("gaps", []) if g]}, None


def add_validation_row(text, row):
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip().lower() == "## validation"), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    last = max((i for i in range(start, end) if lines[i].startswith("|")), default=None)
    if last is None:
        return None
    lines.insert(last + 1, row)
    return "\n".join(lines) + "\n"


def research_validate(d, model, family, endpoint, key_env, timeout=180, dry_run=False):
    """Returns (result, error). Writes nothing unless a verdict came back."""
    readme, src = os.path.join(d, "README.md"), os.path.join(d, "sources.json")
    if not os.path.isfile(readme):
        return None, "no README.md in " + d
    text = open(readme).read()
    author = (header_value(text, "Author") or "").lower().split("/")[0]
    if not author:
        return None, "no `Author: <family>/<tier>` header: a validator's family cannot be compared"
    # B-176: the author's family caught the most plants and did not favour its own text, so it
    # is recorded with a warning; research_check still counts only other families.
    same = family.lower() == author
    sources = open(src).read() if os.path.isfile(src) else "[]"
    prompt = "%s\n\n--- README.md ---\n%s\n--- sources.json ---\n%s" % (
        VALIDATOR_BRIEF, blind_dossier(text), sources)
    if dry_run:
        return {"prompt": prompt, "model": model, "family": family}, None
    if not endpoint:
        return None, "no endpoint: pass --endpoint or set SPEC_PROTOCOL_ENDPOINT"
    key = os.environ.get(key_env, "")
    if not key:
        return None, "the key variable %s is empty: run under the host's secret runner" % key_env
    body = json.dumps({"model": model, "temperature": 0,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            reply = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return None, "the endpoint answered HTTP %d: no verdict recorded" % e.code
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, "the endpoint failed (%s): no verdict recorded" % type(e).__name__
    try:
        content = reply["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None, "the reply has no choices[0].message.content: no verdict recorded"
    usd, source = spend.cost_of(reply.get("usage"))
    u = reply.get("usage") or {}
    spend.record("research.validate", model, usd, source, None, u.get("prompt_tokens"),
                 u.get("completion_tokens"), reply.get("model"))
    verdict, err = parse_verdict(content)
    if err:
        return None, err + ": no verdict recorded"
    slug = re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")
    if not slug.startswith(re.sub(r"[^a-z0-9]+", "-", family.lower())):
        slug = re.sub(r"[^a-z0-9]+", "-", family.lower()) + "-" + slug
    rec_rel = "validation/%s.json" % slug
    record = dict(verdict, model=model, family=family, same_family=same,
                  at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  seconds=round(time.time() - started, 1), usage=reply.get("usage"), cost_usd=usd,
                  cost_source=source,
                  answered_by=reply.get("model", model))
    note = re.sub(r"[|\n]+", " ", verdict["evidence"])[:200].strip() or "no evidence given"
    if same:
        note = "the author's family, not counted; " + note
    new = add_validation_row(text, "| %s | %s | %s | %s; %s |" % (model, family, verdict["verdict"], note, rec_rel))
    if new is None:
        return None, "no `## Validation` table to record into: no verdict recorded"
    os.makedirs(os.path.join(d, "validation"), exist_ok=True)
    with open(os.path.join(d, rec_rel), "w") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=1)
    with open(readme, "w") as fh:
        fh.write(new)
    out = dict(record, record=rec_rel)
    if same:
        out["warning"] = ("validator family %r is the author's: recorded, never counted toward "
                          "the tier's validators of another family" % family)
    return out, None


# ---------------------------------------------------------------- layers and authors

GATES_ON = "2026-12-05T12:00:00Z"  # (W) the two gates below block from here; before it they warn
LAYER_SCHEMA = "responsible-layers/1"
LAYER_FIELDS = ("domain", "layer", "verdict", "by", "model", "at", "ref")  # layer-verdict/1
LAYER_PASS = ("pass", "pass-with-fixes")
LAYER_VERDICTS = LAYER_PASS + ("fail",)
AUTHOR_ROLES = ("researcher", "author", "thinker")
MIN_ACTORS, MIN_FAMILIES, MIN_REVIEWERS, MIN_ITERATIONS = 3, 2, 2, 2


def parse_now(now):
    if isinstance(now, dt.datetime):
        return now
    if now:
        return dt.datetime.fromisoformat(now.replace("Z", "+00:00"))
    return dt.datetime.now(dt.timezone.utc)


def gates_on(now=None):
    return parse_now(now) >= parse_now(GATES_ON)


def load_layers(spec_path, layers=None):
    """The responsible-layers/1 registry: --layers, $TASK_PIPELINE_LAYERS, or the nearest
    .task-pipeline/layers.json above the spec. None when there is none; an unreadable one
    is a finding, never an empty registry."""
    path = layers or os.environ.get("TASK_PIPELINE_LAYERS")
    if not path:
        d = os.path.dirname(os.path.abspath(spec_path))
        while True:
            cand = os.path.join(d, ".task-pipeline", "layers.json")
            if os.path.isfile(cand):
                path = cand
                break
            parent = os.path.dirname(d)
            if parent == d:
                return None, None
            d = parent
    try:
        reg = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, "the layers registry %s cannot be read (%s): nothing is proven against it" % (path, e)
    if reg.get("schema") != LAYER_SCHEMA or not isinstance(reg.get("domains"), dict):
        return None, "the layers registry %s is not %s with a `domains` map" % (path, LAYER_SCHEMA)
    return reg["domains"], None


def layer_findings(text, registry=None):
    """Gate (a): each domain the change touches carries a passing verdict of its layer."""
    out = []
    raw = header_value(text, "Domains")
    if raw is None:
        return ["no `Domains:` header: name the domains the change touches, or `none`"]
    if raw.strip().lower().startswith("none"):
        return out
    domains = [d.strip().lower() for d in re.split(r"[,;]", raw) if d.strip()]
    rows = table(find_section(sections(text), "layer verdicts"))
    if not rows:
        return ["domains %s touched and no `## Layer verdicts` table (layer-verdict/1: %s)"
                % (", ".join(domains), ", ".join(LAYER_FIELDS))]
    for d in domains:
        mine = [r for r in rows if r.get("domain", "").strip("` ").lower() == d]
        want = (registry or {}).get(d)
        if registry is not None and want is None:
            out.append("domain `%s` is not in the layers registry: add it with its layer first" % d)
        if not mine:
            out.append("domain `%s` carries no layer verdict: its responsible layer validates it first" % d)
            continue
        why = []  # one passing row (the last round) clears the domain; else every row says why not
        for r in mine:
            verdict = r.get("verdict", "").strip("` ").lower()
            missing = [f for f in LAYER_FIELDS if not r.get(f, "").strip()]
            if missing:
                why.append("layer verdict for `%s` lacks %s" % (d, ", ".join(missing)))
            elif verdict not in LAYER_VERDICTS:
                why.append("layer verdict for `%s` is `%s`, not one of %s" % (d, verdict, "|".join(LAYER_VERDICTS)))
            elif want and r.get("layer", "").strip("` ").lower() != str(want.get("layer", "")).lower():
                why.append("domain `%s` was judged by `%s`; its responsible layer is `%s`"
                           % (d, r.get("layer"), want.get("layer")))
            elif verdict == "fail":
                why.append("the layer `%s` failed `%s`: the change waits for its pass" % (r.get("layer"), d))
            else:
                why = []
                break
        out += why
    return out


def authorship_findings(text):
    """Gate (b): the spec is collaborative, never written by one."""
    out = []
    rows = [r for r in table(find_section(sections(text), "authors"))
            if r.get("role", "").strip() and r.get("actor", "").strip()]
    if not rows:
        return ["written by one: no `## Authors` table (role, actor, model, family)"]
    norm = lambda r, k: r.get(k, "").strip("` ").lower()  # noqa: E731
    actors = {norm(r, "actor") for r in rows}
    families = {norm(r, "family") for r in rows if norm(r, "family")}
    if len(actors) < MIN_ACTORS:
        out.append("written by one: %d distinct actor(s), the standard asks %d" % (len(actors), MIN_ACTORS))
    if len(families) < MIN_FAMILIES:
        out.append("written by one: %d model family(ies), the standard asks %d" % (len(families), MIN_FAMILIES))
    roles = {norm(r, "role") for r in rows}
    for role in AUTHOR_ROLES:
        if role not in roles:
            out.append("no `%s` in the Authors table" % role)
    author = [r for r in rows if norm(r, "role") == "author"]
    a_actors = {norm(r, "actor") for r in author}
    a_fams = {norm(r, "family") for r in author}
    reviewers = {norm(r, "actor") for r in rows if norm(r, "role") == "reviewer"
                 and norm(r, "actor") not in a_actors and norm(r, "family") and norm(r, "family") not in a_fams}
    if len(reviewers) < MIN_REVIEWERS:
        out.append("%d reviewer(s) of another family than the author, the standard asks %d"
                   % (len(reviewers), MIN_REVIEWERS))
    it = header_value(text, "Iterations")
    n = int(re.match(r"\d+", it).group(0)) if it and re.match(r"\d+", it) else 0
    if n < MIN_ITERATIONS:
        out.append("`Iterations: %s`: the standard asks at least %d review rounds" % (it or "absent", MIN_ITERATIONS))
    return out


def collab_gates(path, text, now=None, layers=None):
    """Both gates; before GATES_ON their findings come back as warnings."""
    registry, reg_err = load_layers(path, layers)
    found = ([reg_err] if reg_err else []) + layer_findings(text, registry) + authorship_findings(text)
    if gates_on(now):
        return found, []
    return [], ["would fail from %s: %s" % (GATES_ON, f) for f in found]


# ---------------------------------------------------------------- spec check and gate

def check(path, tier=None, now=None, layers=None):
    text = open(path).read()
    errors, warns = [], []
    declared = (header_value(text, "Size") or "").upper()[:1]
    tier = (tier or declared or "").upper()[:1]
    if tier not in TIERS:
        return ["no `Size: S|M|L` header and no --tier (run `spec_protocol.py size`)"], warns, []
    if declared and declared != tier:
        errors.append("the spec says Size %s, the check was asked for %s" % (declared, tier))
    secs = sections(text)
    for name in TIERS[tier]["sections"]:
        body = find_section(secs, name)
        if body is None:
            errors.append("section `%s` missing (size %s owes it; a skip says why in one line)" % (name, tier))
        elif not body.strip():
            errors.append("section `%s` is empty" % name)
    for n, line in enumerate(text.splitlines(), 1):
        if VAGUE.search(line) and not line.lstrip().startswith("|"):
            errors.append("line %d leaves a decision open (%s): decide it or put it in "
                          "the Questions ledger" % (n, VAGUE.search(line).group(0)))
    owner, qerr, qwarn = questions(text)
    errors += qerr
    warns += qwarn
    meanings = header_value(text, "Meanings")
    if meanings:
        mp = meanings if os.path.isabs(meanings) else os.path.join(os.path.dirname(path), meanings)
        if not os.path.isfile(mp) and not os.path.isfile(meanings):
            errors.append("`Meanings: %s` names no file" % meanings)
    elif tier in ("M", "L"):
        warns.append("size %s: no `Meanings: <file>` header; the meanings are thought on tokens "
                     "(`meanings.py write`) and the text written from them (a warning in this release)" % tier)
    research = header_value(text, "Research")
    if tier in ("M", "L") or research:
        if not research or research.lower().startswith("none"):
            errors.append("size %s owes research: a `Research: <dossier dir>` header" % tier)
        else:
            d = research if os.path.isabs(research) else os.path.join(os.path.dirname(path), research)
            if not os.path.isdir(d):
                d = research if os.path.isdir(research) else d
            rerr, rwarn = research_check(d, tier if tier != "S" else None)
            errors += ["research: " + e for e in rerr]
            warns += ["research: " + w for w in rwarn]
    errors += decision_findings(text)
    errors += exceeded_findings(text)
    if research and not research.lower().startswith("none") and os.path.isdir(d) and better_found(d) \
            and exceeded_body(text) is None:
        errors.append("the research found a better option than the one decided (`## Better than decided` in %s) "
                      "and the spec has no `## Exceeded` block: what was decided, what better was found, how it "
                      "works now (order 807)" % research)
    gerr, gwarn = collab_gates(path, text, now, layers)
    errors += gerr
    warns += gwarn
    return errors, warns, owner


def gate(spec, plan=None, board=None, now=None, layers=None, warns=None):
    errors, w, _ = check(spec, now=now, layers=layers)
    if warns is not None:
        warns.extend(w)
    slug = os.path.splitext(os.path.basename(spec))[0]
    for label, f in (("board", board), ("plan", plan)):
        if f and slug not in open(f).read():
            errors.append("the %s %s does not cite the spec (%s): spec, then board, then build"
                          % (label, f, slug))
    if plan and exceeded_body(open(spec).read()) is not None and exceeded_body(open(plan).read()) is None:
        errors.append("the spec exceeds what was decided and the plan %s does not announce it: copy its "
                      "`## Exceeded` block into the plan (order 807)" % plan)
    return errors


# ---------------------------------------------------------------- cli

def emit(obj, as_json, lines):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=1))
    else:
        for line in lines:
            print(line)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("size")
    s.add_argument("--reqs", type=int, required=True)
    s.add_argument("--files", type=int, required=True)
    s.add_argument("--surfaces", type=int, default=1)
    s.add_argument("--unknowns", type=int, default=0)
    for f in ("contract", "outward", "irreversible", "cross-project", "new-domain"):
        s.add_argument("--" + f, action="store_true")
    s.add_argument("--json", action="store_true")
    lp = sub.add_parser("loop")
    lp.add_argument("--json", action="store_true")
    q = sub.add_parser("questions")
    q.add_argument("spec")
    q.add_argument("--json", action="store_true")
    r = sub.add_parser("research")
    rs = r.add_subparsers(dest="rcmd", required=True)
    ri = rs.add_parser("init")
    ri.add_argument("dir")
    ri.add_argument("--tier", required=True, choices=list(TIERS))
    ri.add_argument("--question", required=True)
    ri.add_argument("--author", required=True, help="family/tier of the model that writes it")
    rp = rs.add_parser("plan")
    rp.add_argument("--tier", required=True, choices=list(TIERS))
    rp.add_argument("--json", action="store_true")
    rc = rs.add_parser("check")
    rc.add_argument("dir")
    rc.add_argument("--tier", choices=list(TIERS))
    rc.add_argument("--json", action="store_true")
    rv = rs.add_parser("validate")
    rv.add_argument("dir")
    rv.add_argument("--model", required=True, help="the validator's model id, as the endpoint names it")
    rv.add_argument("--family", required=True, help="its model family; the author's own is recorded with a warning, never counted")
    rv.add_argument("--endpoint", default=os.environ.get("SPEC_PROTOCOL_ENDPOINT"),
                    help="an OpenAI-compatible base URL (default: $SPEC_PROTOCOL_ENDPOINT)")
    rv.add_argument("--key-env", default="SPEC_PROTOCOL_API_KEY",
                    help="the environment variable holding the key; the key itself is never an argument")
    rv.add_argument("--timeout", type=int, default=180)
    rv.add_argument("--dry-run", action="store_true", help="print the blind prompt, call nothing")
    rv.add_argument("--json", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("spec")
    c.add_argument("--tier", choices=list(TIERS))
    c.add_argument("--json", action="store_true")
    g = sub.add_parser("gate")
    g.add_argument("spec")
    g.add_argument("--plan")
    g.add_argument("--board")
    for x in (c, g):
        x.add_argument("--layers", help="a responsible-layers/1 registry (default: $TASK_PIPELINE_LAYERS "
                       "or the nearest .task-pipeline/layers.json)")
        x.add_argument("--now", help="ISO time the gates are judged at (default: now; tests and replays)")
    a = p.parse_args(argv)

    if a.cmd == "size":
        out = size(a.reqs, a.files, a.surfaces, a.contract, a.outward, a.irreversible,
                   a.cross_project, a.new_domain, a.unknowns)
        res = out["research"]
        emit(out, a.json, [
            "size %s (score %d): %s" % (out["tier"], out["score"], "; ".join(out["why"])),
            "sections: " + ", ".join(out["sections"]),
            "research: %d scout(s), %d validator(s) of another family, %d sources read, %d primary"
            % (res["scouts"], res["validators"], res["sources"], res["primary"]),
            out["note"]])
        return 0
    if a.cmd == "loop":
        emit({"author": AUTHOR_RULE, "steps": LOOP}, a.json,
             ["the spec loop, stages 0 to 4:"]
             + ["  %d. %s (stage %s). Who: %s. Takes: %s. Leaves: %s."
                % (x["step"], x["name"], x["stages"], x["who"], x["takes"], x["leaves"]) for x in LOOP]
             + ["author: " + AUTHOR_RULE])
        return 0
    if a.cmd == "questions":
        owner, errors, warns = questions(open(a.spec).read())
        emit({"owner": owner, "errors": errors, "warnings": warns}, a.json,
             ["owner batch: %d question(s)" % len(owner)]
             + ["  %s [%s] %s (default: %s)" % (o["id"], o["class"], o["question"], o["default"]) for o in owner]
             + ["FAIL " + e for e in errors] + ["warn " + w for w in warns])
        return 1 if errors else 0
    if a.cmd == "research":
        if a.rcmd == "init":
            print(research_init(a.dir, a.tier, a.question, a.author))
            return 0
        if a.rcmd == "plan":
            out = research_plan(a.tier)
            emit(out, a.json, ["research plan, size %s: minimums %s" % (a.tier, json.dumps(out["minimums"]))]
                 + ["  %d x %s (%s tier%s): %s" % (x["count"], x["role"], x["tier"],
                                                  ", " + x["family"] if "family" in x else "", x["does"])
                    for x in out["roles"]] + ["budget: " + out["budget"]])
            return 0
        if a.rcmd == "validate":
            res, err = research_validate(a.dir, a.model, a.family, a.endpoint, a.key_env,
                                         a.timeout, a.dry_run)
            if err:
                print("FAIL " + err)
                return 1
            if a.dry_run:
                print(res["prompt"])
                return 0
            emit(res, a.json, (["WARN " + res["warning"]] if res.get("warning") else [])
                 + ["%s (%s): %s; recorded in %s" % (a.model, a.family, res["verdict"], res["record"])]
                 + ["  gap: " + g for g in res["gaps"]])
            return 0
        errors, warns = research_check(a.dir, a.tier)
        emit({"errors": errors, "warnings": warns}, a.json,
             ["FAIL " + e for e in errors] + ["warn " + w for w in warns]
             + ([] if errors else ["PASS research " + a.dir]))
        return 1 if errors else 0
    if a.cmd == "check":
        errors, warns, owner = check(a.spec, a.tier, a.now, a.layers)
        emit({"errors": errors, "warnings": warns, "owner": owner}, a.json,
             ["FAIL " + e for e in errors] + ["warn " + w for w in warns]
             + ([] if errors else ["PASS spec %s; owner batch: %d question(s)" % (a.spec, len(owner))]))
        return 1 if errors else 0
    if a.cmd == "gate":
        warns = []
        errors = gate(a.spec, a.plan, a.board, a.now, a.layers, warns)
        for e in errors:
            print("FAIL " + e)
        for w in warns:
            if w.startswith("would fail"):
                print("warn " + w)
        if not errors:
            print("PASS gate: spec complete%s%s; build may start"
                  % (", board cites it" if a.board else "", ", plan cites it" if a.plan else ""))
        return 1 if errors else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
