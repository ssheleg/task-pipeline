#!/usr/bin/env node
/*
 * task-pipeline installer CLI.
 *
 * Installs the plugin's three skills (task-pipeline, evidence-docs,
 * project-audit) into ~/.claude/skills/<name> and the /task-pipeline slash
 * command into ~/.claude/commands/ (same layout as install.sh), and names the
 * agents and hooks a plain copy cannot carry. Idempotent: existing installs are
 * skipped unless --force.
 *
 * Zero dependencies, non-interactive. For other agents (Cursor, Codex, 70+)
 * use: npx skills add ssheleg/task-pipeline
 */
'use strict';

const fs = require('fs');
const path = require('path');
const os = require('os');

const ROOT = path.resolve(__dirname, '..');
const REPO = 'ssheleg/task-pipeline';

function usage() {
  console.log(`task-pipeline installer

Usage:
  npx task-pipeline-skill [--force]   install the three skills (task-pipeline,
                                      evidence-docs, project-audit) + /task-pipeline
                                      command into ~/.claude (skip existing unless
                                      --force); agents and hooks need the plugin
  npx task-pipeline-skill --help

  npx task-pipeline-skill migrate-artifacts [--dry-run]
                                      move this project's paperwork from the legacy
                                      docs/superpowers/ to docs/evidence/. Optional:
                                      the legacy name is supported forever and no run
                                      warns about it. Moves the directory, LISTS every
                                      other file that names the old path, and edits
                                      none of them.

  npx task-pipeline-skill doc-graph <init|build|check|heal|prune|search|cite|neighbours|detect|refactor-note>
                                      the documentation graph's starter pack in this
                                      folder (python3 required): init sets it up in one
                                      command; see references/doc-graph.md

Other install paths:
  Claude Code plugin:  /plugin marketplace add ${REPO}
                       /plugin install task-pipeline@task-pipeline
  Any agent (70+):     npx skills add ${REPO}`);
}

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, entry.name);
    const d = path.join(dest, entry.name);
    if (entry.isDirectory()) copyDir(s, d);
    else fs.copyFileSync(s, d);
  }
}

function verifyTree(src, staged, isDir) {
  if (!isDir) {
    if (!fs.readFileSync(src).equals(fs.readFileSync(staged))) {
      throw new Error(`staged ${path.basename(staged)} does not match its source`);
    }
    return;
  }
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, entry.name);
    const d = path.join(staged, entry.name);
    if (entry.isDirectory()) verifyTree(s, d, true);
    else if (!fs.readFileSync(s).equals(fs.readFileSync(d))) {
      throw new Error(`staged ${entry.name} does not match its source`);
    }
  }
}

/**
 * A TRANSACTIONAL install (FIX-UP-05.02): the writer contract from UP-05
 * applied to this member's installer. The old code deleted `dest` and THEN
 * copied into it, so a crash mid-copy left nothing (with --force) or a partial
 * tree. Now the payload is staged into a same-filesystem sibling and VERIFIED
 * first; only then is the old install moved aside (recoverable) and the staged
 * one renamed into place. A stage crash leaves the ACTIVE install untouched;
 * --force=false still skips, preserving the user's bytes.
 */
function installOne(label, src, dest, isDir, force) {
  if (fs.existsSync(dest) && !force) {
    console.log(`skip: ${label} already installed at ${dest} (rerun with --force to overwrite)`);
    return;
  }
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  const staging = `${dest}.staging-${process.pid}`;   // same fs as dest
  const prev = `${dest}.prev-${process.pid}`;
  fs.rmSync(staging, { recursive: true, force: true });
  try {
    // 1. STAGE + VERIFY, before touching the active install.
    if (isDir) copyDir(src, staging);
    else { fs.mkdirSync(path.dirname(staging), { recursive: true }); fs.copyFileSync(src, staging); }
    verifyTree(src, staging, isDir);
    // 2. SWITCH: move the old aside (recoverable), rename staged into place.
    fs.rmSync(prev, { recursive: true, force: true });
    if (fs.existsSync(dest)) fs.renameSync(dest, prev);
    fs.renameSync(staging, dest);
    fs.rmSync(prev, { recursive: true, force: true });
    console.log(`Installed ${label} -> ${dest}`);
  } catch (err) {
    // Abort: leave the active install intact, remove the half-built staging.
    fs.rmSync(staging, { recursive: true, force: true });
    if (fs.existsSync(prev) && !fs.existsSync(dest)) fs.renameSync(prev, dest);
    throw new Error(`install aborted, previous install intact: ${err.message}`);
  }
}

/**
 * Ask the family launcher to write the routing block, for this member only.
 *
 * Delegated rather than reimplemented, for three reasons. The block describes
 * what the machine actually has, so a lone member rendering the whole thing
 * would produce a table for routers nobody installed. `--member` limits this to
 * the `task-pipeline` section and leaves everyone else's alone, which is what
 * lets the bundle and a single installer both write. And the launcher is the
 * only writer that copies the operator's global instruction file before touching
 * it — that file has no version control behind it, and two defects in this
 * family's history destroyed it.
 *
 * It never downloads: only an installed launcher copy runs (see `localLauncher`).
 * When the launcher is absent, print the one command instead of
 * failing: an installer that ends in an error because an OPTIONAL follow-up is
 * missing reads as a failed install.
 */
/**
 * Say what this path does NOT install, and what runs instead.
 *
 * `agents/` and `hooks/` are Claude Code plugin capabilities; `main()` copies the three
 * skills and the command and nothing else. That is the design — the brief chose plugin
 * agents with honest degradation — and it was silent about the hooks, which is the part
 * that was not. An operator reading doctrine that names `task-pipeline:verifier` or
 * `hooks/memory-nudge.sh` would find a name that resolves to nothing. The notice lists
 * the agents' count and every hook by name, says what runs instead, gives the plugin
 * command, and points at the optional Observatory engine.
 */
function discloseAgents() {
  const base = path.join(ROOT, 'plugins', 'task-pipeline');
  const list = (dir, ext) => {
    try { return fs.readdirSync(path.join(base, dir)).filter((f) => f.endsWith(ext)).sort(); }
    catch (e) { return []; }
  };
  const agents = list('agents', '.md');
  const hooks = list('hooks', '.sh').map((f) => f.replace(/\.sh$/, ''));
  if (!agents.length && !hooks.length) return;
  const lines = ['', 'Not installed — Claude Code plugin capabilities a plain copy cannot carry:'];
  if (agents.length) {
    lines.push(`  - plugins/task-pipeline/agents/ (${agents.length} role agents): every role still runs, on the`,
               '    main thread instead of in its own context — context and speed, not doctrine.');
  }
  if (hooks.length) {
    lines.push(`  - hooks: ${hooks.join(', ')}. Without them the gates`,
               '    are checked by the doctrine and the run ledger, not by the harness.');
  }
  lines.push('  For both, install the plugin instead (then remove these plain copies):',
             `    claude plugin marketplace add ${REPO}`,
             '    claude plugin install task-pipeline@task-pipeline',
             '  Optional companion for checkpoints, handoffs and shared lessons: Project Observatory,',
             '    https://github.com/passioncode-ai/project-observatory-dashboard (README: Install, MCP).');
  console.log(lines.join('\n'));
}

/**
 * The family launcher's own installed copy, run with node: no npm, no registry, no network.
 *
 * Until 1.121.1 this spawned `npx --no-install sshlg-skills routers`. Every run of this
 * installer in a fresh HOME (the install tests run it five times per `npm test`) started a
 * cold npm that asked the registry for the launcher and then gave up. On 2026-12-02 about
 * 15:18 UTC dozens of those ran at once on the Mac Studio (load 231 on 16 cores) while
 * agents ran this suite in parallel (Fabric CEO order 698). The launcher keeps a stable
 * copy of itself under `~/.sshlg-skills/launcher/<version>-<digest>` with a `.complete`
 * marker (sshlg-skills `lib/selfcopy.js`); the newest complete copy is the one to run.
 * `SSHLG_SKILLS_LAUNCHER` names a launcher script explicitly.
 */
function localLauncher(home, env) {
  const named = (env || process.env).SSHLG_SKILLS_LAUNCHER;
  if (named) return fs.existsSync(named) ? named : null;
  const base = path.join(home, '.sshlg-skills', 'launcher');
  let best = null;
  let names = [];
  try { names = fs.readdirSync(base); } catch (e) { return null; }
  for (const n of names) {
    const dir = path.join(base, n);
    const bin = path.join(dir, 'bin', 'sshlg-skills.js');
    if (!fs.existsSync(path.join(dir, '.complete')) || !fs.existsSync(bin)) continue;
    const t = fs.statSync(path.join(dir, '.complete')).mtimeMs;
    if (!best || t > best.t) best = { bin, t };
  }
  return best ? best.bin : null;
}

/**
 * Load per core above which the follow-up is printed, never run (W: 1.5; a busy machine is
 * the moment a child process costs most). `TASK_PIPELINE_ROUTERS_MAX_LOAD` overrides it.
 */
const ROUTERS_MAX_LOAD = 1.5;

function routersSkipReason(env) {
  const e = env || process.env;
  if (e.TASK_PIPELINE_NO_ROUTERS) return 'TASK_PIPELINE_NO_ROUTERS is set';
  const max = e.TASK_PIPELINE_ROUTERS_MAX_LOAD !== undefined
    ? Number(e.TASK_PIPELINE_ROUTERS_MAX_LOAD) : ROUTERS_MAX_LOAD;
  const cores = Math.max(1, os.cpus().length);
  const load = os.loadavg()[0] / cores;
  if (Number.isFinite(max) && load > max) return `machine load ${load.toFixed(2)} per core is above ${max}`;
  return null;
}

function offerRouters() {
  const printCommand = (why) => {
    console.log(
      `\nRouting block not written here (${why}). To have this skill apply by default in every\n` +
      "project, add the family's routing block to your agent's global instructions:\n\n" +
      '  npx --yes sshlg-skills routers --member task-pipeline\n'
    );
  };
  const skip = routersSkipReason(process.env);
  if (skip) return printCommand(skip);
  const bin = localLauncher(os.homedir(), process.env);
  if (!bin) return printCommand('no installed sshlg-skills launcher');
  const { spawnSync } = require('child_process');
  const r = spawnSync(process.execPath, [bin, 'routers', '--member', 'task-pipeline'],
    { stdio: 'inherit', timeout: 60000 });
  if (r.status !== 0) printCommand('the launcher did not finish');
}

/**
 * `migrate-artifacts` — the one verb this installer grew.
 *
 * Kept here rather than in a second binary because the package ships one `bin`, and a
 * project that wants the move should not have to learn a second command name. The work
 * itself is in `lib/migrate-artifacts.js`, which is pure up to the moment it copies.
 */
function migrateArtifacts(args) {
  const mig = require('./lib/migrate-artifacts.js');
  const project = process.cwd();
  const dry = args.includes('--dry-run');
  const unknown = args.filter((a) => a !== '--dry-run');
  if (unknown.length) {
    console.error(`unknown argument(s) for migrate-artifacts: ${unknown.join(' ')}`);
    return 2;
  }

  const p = mig.plan(project);
  console.log(mig.render(p));
  if (p.action === 'refused') return 3;
  if (p.action === 'nothing') return 0;
  if (dry) {
    console.log('\n--dry-run: nothing was written.');
    return 0;
  }

  let r;
  try {
    r = mig.apply(project, { stamp: new Date().toISOString().replace(/[:.]/g, '-') });
  } catch (e) {
    // A copy that cannot be taken cancels the move, and says so instead of
    // degrading to "moved anyway".
    console.error(`\nmove cancelled: ${e.message}`);
    return 1;
  }
  console.log(`\nbackup: ${r.backupDir}`);
  console.log(`moved:  ${r.moved} file(s)`);
  if (r.plan.collisions.length) {
    console.log(`kept:   ${r.plan.collisions.length} file(s) left in `
                + `${mig.LEGACY}/ — their targets already existed`);
  }
  if (r.plan.mentions.length) {
    console.log(`review: ${r.plan.mentions.length} file(s) still name ${mig.LEGACY}/ `
                + '— listed above, none edited');
  }
  return 0;
}

// The bundled HostContext resolver (FIX-UP-08.02) — one contract, a local
// copy per member because these installers run via `npx` with no shared lib.
// A host's config root is: an explicit root > the documented host env var >
// the platform default `~/<dir>`. Used verbatim (spaces preserved), never
// through a shell. Host EXISTENCE is a separate probe on the returned path.
const HOST_ENV = { claude: 'CLAUDE_CONFIG_DIR', codex: 'CODEX_HOME', gemini: 'GEMINI_CONFIG_DIR' };
const HOST_DIR = { claude: '.claude', codex: '.codex', gemini: '.gemini' };
function hostRoot(agent, home, env, explicit) {
  if (explicit) return explicit;
  const e = (env || process.env)[HOST_ENV[agent]];
  if (e) return e;
  return path.join(home, HOST_DIR[agent]);
}

// The documentation graph's starter pack (references/doc-graph.md): one command runs the
// bundled docgraph.py in the current folder, so a project with Node but no skill install
// gets it with `npx --yes task-pipeline-skill doc-graph init`.
function docGraph(rest) {
  const script = path.join(ROOT, 'plugins/task-pipeline/skills/task-pipeline/scripts/docgraph.py');
  if (!fs.existsSync(script)) {
    console.error(`error: ${script} missing: corrupted package?`);
    return 1;
  }
  const { spawnSync } = require('child_process');
  const r = spawnSync('python3', [script, ...(rest.length ? rest : ['--help'])], { stdio: 'inherit' });
  if (r.error) {
    console.error(`error: python3 is required for doc-graph (${r.error.message})`);
    return 1;
  }
  return r.status === null ? 1 : r.status;
}

function main(argv) {
  const args = argv.slice(2);
  if (args.includes('--help') || args.includes('-h')) {
    usage();
    return 0;
  }
  if (args[0] === 'migrate-artifacts') return migrateArtifacts(args.slice(1));
  if (args[0] === 'doc-graph') return docGraph(args.slice(1));

  const force = args.includes('--force');
  const unknown = args.filter((a) => a !== '--force');
  if (unknown.length) {
    console.error(`unknown argument(s): ${unknown.join(' ')}`);
    usage();
    return 2;
  }

  // All three skills the plugin ships: task-pipeline names evidence-docs as its doc
  // doctrine and runs project-audit as wave 0's sidecar (CHANGELOG, Unreleased).
  const SKILLS = ['task-pipeline', 'evidence-docs', 'project-audit'];
  const skillSrcs = SKILLS.map((s) => path.join(ROOT, 'plugins/task-pipeline/skills', s));
  const cmdSrc = path.join(ROOT, 'plugins/task-pipeline/commands/task-pipeline.md');
  // Every source is checked before anything is copied: a skill counts as present only
  // with its SKILL.md, the same test install.sh makes.
  for (const [p, what] of [...skillSrcs.map((p) => [path.join(p, 'SKILL.md'), 'skill sources']),
                           [cmdSrc, 'command source']]) {
    if (!fs.existsSync(p)) {
      console.error(`error: ${what} missing at ${p} — corrupted package?`);
      return 1;
    }
  }

  const home = os.homedir(); // respects $HOME on POSIX — tests override via env

  // One channel per agent. This installer writes a PLAIN copy to
  // ~/.claude/skills/<id>, and while the Claude Code PLUGIN channel is active that
  // copy SHADOWS the plugin — silently serving whatever version was copied, forever.
  // The family launcher (sshlg-skills) prunes exactly these copies for that reason,
  // so creating one without saying so undoes the thing it is paired with.
  const claude = hostRoot('claude', home, process.env);
  const pluginDirs = [
    path.join(claude, 'plugins', 'marketplaces', 'task-pipeline'),
    path.join(claude, 'plugins', 'cache', 'task-pipeline'),
  ];
  if (!force && pluginDirs.some((d) => fs.existsSync(d))) {
    console.error(`refusing: task-pipeline is already installed as a Claude Code PLUGIN.

A plain copy in ~/.claude/skills/ shadows the plugin and keeps serving the version
it was copied from — the failure this family prunes for. Prefer the plugin:

  claude plugin marketplace update task-pipeline
  claude plugin update task-pipeline@task-pipeline

Rerun with --force if you deliberately want the plain copy instead.`);
    return 3;
  }

  // Mixed versions: an earlier install left some of the three skills and not the others.
  // Installing only the missing ones would pair skills from two releases — refuse, name both
  // sets, and let --force bring all three to this version (install.sh does the same).
  if (!force) {
    const present = SKILLS.filter((s) => fs.existsSync(path.join(claude, 'skills', s)));
    const absent = SKILLS.filter((s) => !present.includes(s));
    if (present.length && absent.length) {
      console.error(`refusing: mixed versions — ${present.join(', ')} already installed, ` +
                    `${absent.join(', ')} not. Rerun with --force to install all three at this ` +
                    'version. Nothing was written.');
      return 4;
    }
  }
  SKILLS.forEach((s, i) => installOne(
    `${s} skill`.padEnd(22),
    skillSrcs[i],
    path.join(claude, 'skills', s),
    true,
    force
  ));
  installOne(
    '/task-pipeline command',
    cmdSrc,
    path.join(claude, 'commands', 'task-pipeline.md'),
    false,
    force
  );
  discloseAgents();
  offerRouters();
  return 0;
}

module.exports = { localLauncher, routersSkipReason, ROUTERS_MAX_LOAD };

if (require.main === module) {
  process.exit(main(process.argv));
}

module.exports = { installOne, copyDir, verifyTree, hostRoot };
