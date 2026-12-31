import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { inspectLocalRepository, fetchGitHubRepository, fetchWebsiteMetadata, encodePayloadBase64Url } from "../repo-ingest.mjs";
import { normalizeRepoPayload, bindRepoPayload } from "../runtime/repo-payload.js";

function localRepo(t, pkg, origin) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ingest-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const git = (...args) => execFileSync("git", ["-C", dir, ...args]);
  git("init", "--quiet");
  if (origin) git("remote", "add", "origin", origin);
  fs.writeFileSync(path.join(dir, "package.json"), JSON.stringify(pkg));
  return inspectLocalRepository(dir);
}

test("a scoped package keeps its install name and clones the actual origin", t => {
  const repo = localRepo(t, { name: "@team/tool", repository: "upstream/tool" },
    "git@github.com:open-source/tool-suite.git");
  assert.equal(repo.name, "tool");
  assert.equal(repo.fullName, "open-source/tool-suite");
  assert.equal(repo.cloneCmd, "git clone https://github.com/open-source/tool-suite");
  assert.equal(repo.installCmd, "npm i @team/tool");
});

test("a repository payload replaces the demo captions and narration", t => {
  let receive;
  globalThis.window = {
    location: { search: `?payload=${encodePayloadBase64Url({ owner: "team", name: "tool", tagline: "Ships fast.", stars: 0 })}` },
    addEventListener: (_, listener) => { receive = listener; },
  };
  t.after(() => delete globalThis.window);
  const meta = { title: "Demo", narration: "Demo voice", captions: ["a", "b", "c", "d"].map(text => ({ text })) };
  bindRepoPayload({ meta });
  assert.equal(meta.captions[0].text, "Meet tool: Ships fast.");
  assert.equal(meta.narration, meta.captions.map(cue => cue.text).join(" "));

  receive({ data: { type: "EXPLAINER_REPO_PAYLOAD", payload: null } });
  assert.deepEqual(meta.captions.map(cue => cue.text), ["a", "b", "c", "d"]);
  assert.equal(meta.narration, "Demo voice");
});

test("private package falls back to cloning its monorepo", t => {
  const repo = localRepo(t, { private: true, name: "internal" }, "https://github.com/team/platform.git");
  assert.equal(repo.installCmd, "git clone https://github.com/team/platform");
  assert.equal(repo.cloneCmd, repo.installCmd);
});

test("repository metadata and local names still work without origin", t => {
  const pkg = { name: "@team/cli", bin: "index.js" };
  const repo = localRepo(t, { ...pkg, repository: { url: "git+https://github.com/team/tools.git" } });
  assert.equal(repo.fullName, "team/tools");
  assert.equal(repo.installCmd, "npx @team/cli");
  assert.equal(localRepo(t, pkg).fullName, "open-source/cli");
});

test("a license is shown only when it is known", async t => {
  const known = localRepo(t, { name: "tool", license: "Apache-2.0" });
  assert.equal(known.license, "Apache-2.0");
  assert.equal(known.pills[1], "Apache-2.0 · JavaScript");
  assert.equal(localRepo(t, { name: "tool", license: { type: "ISC" } }).license, "ISC");
  assert.equal(localRepo(t, { name: "tool", license: { url: "https://example.com" } }).license, "");
  const unknown = localRepo(t, { name: "tool" });
  assert.equal(unknown.license, "");
  assert.equal(unknown.pills[1], "JavaScript");

  const slug = { owner: "team", name: "tool", fullName: "team/tool" };
  let reported;
  t.mock.method(globalThis, "fetch", async () => Response.json({ name: "tool", language: "Go", license: reported }));
  const github = license => {
    reported = license;
    return fetchGitHubRepository(slug);
  };
  assert.equal((await github({ spdx_id: "GPL-3.0" })).pills[1], "GPL-3.0 · Go");
  assert.equal((await github({ spdx_id: "NOASSERTION" })).pills[1], "Go");
  assert.equal((await github(null)).pills[1], "Go");

  // The demo's own license must not leak into another repository's film.
  const film = normalizeRepoPayload({ name: "tool", language: "Go", stars: 0 }, { license: "MIT" });
  assert.equal(film.license, "");
  assert.doesNotMatch([...film.pills, ...film.captions].join(" "), /MIT|undefined|under/);
});

const tagline = async html => (await fetchWebsiteMetadata("data:text/html," + encodeURIComponent(html))).tagline;

test("Open Graph descriptions keep apostrophes and take precedence", async () => {
  assert.equal(await tagline(`<meta name="description" content="fallback">
    <meta property="og:description" content="It's the team's toolkit">`), "It's the team's toolkit");
});

test("description attributes can be reversed and use either delimiter", async () => {
  assert.equal(await tagline(`<META content = 'Press "go" to start' NAME="description">`), 'Press "go" to start');
  assert.equal(await tagline(`<meta name='description' content="Don't stop">`), "Don't stop");
  assert.equal(await tagline(`<meta name="description" data-content="ignore"><title>Backup</title>`), "Backup");
});

test("HTML entities in website descriptions are decoded", async () => {
  assert.equal(await tagline(`<meta name="description" content="The world&#39;s R&amp;D toolkit &#x2014; free">`), "The world's R&D toolkit — free");
  assert.equal(await tagline(`<title>Tom &amp; Jerry &constructor; &#0;</title>`), "Tom & Jerry &constructor; &#0;");
  assert.equal(await tagline(`<meta name="description" content="Shows &amp;lt; as text">`), "Shows &lt; as text");
});

test("descriptions lose their markdown but keep symbols inside words", t => {
  const describe = description => localRepo(t, { name: "tool", description }).tagline;
  assert.equal(describe("C# and F# bindings for my_native_lib"), "C# and F# bindings for my_native_lib");
  assert.equal(describe("Runs on Node >= 18 in ~5 ms"), "Runs on Node >= 18 in ~5 ms");
  assert.equal(describe("Use 2*3*4 px when x < 5 and y > 2"), "Use 2*3*4 px when x < 5 and y > 2");
  assert.equal(describe("Keep <b>tags</b><br/> out"), "Keep tags out");
  assert.equal(describe("## A **fast**, *tiny* and _typed_ `parse_args` ~~toy~~ tool"), "A fast, tiny and typed parse_args toy tool");
  assert.equal(describe("> See [the docs](https://example.com) for __more__"), "See the docs for more");
});
