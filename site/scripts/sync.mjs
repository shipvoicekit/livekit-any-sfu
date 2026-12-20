// Builds the site's data from the repository. Every word on the site comes from docs/guide/*.md,
// CHANGELOG.md, BUILDS.md, docs/ideas/*.md and the package's docstrings (scripts/api.py); links
// between them become site links, links to anything else in the repository go to GitHub.
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, posix, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Marked } from 'marked';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../..');
const site = resolve(here, '..');
const GH = 'https://github.com/shipvoicekit/livekit-any-sfu';
const RAW = 'https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/';
const SITE = 'https://anysfu.shipvoice.dev/';

// Repository path (relative to the repo root) to a site URL, or null for "send to GitHub".
function sitePath(p) {
  const [file, hash = ''] = p.split('#');
  const h = hash ? `#${hash}` : '';
  if (file === 'README.md' || file === '' || file === 'docs/guide/README.md' || file === 'docs/guide/introduction.md') return `/${h}`;
  if (file === 'CHANGELOG.md') return `/docs/changelog/${h}`;
  const guide = file.match(/^docs\/guide\/([a-z0-9-]+)\.md$/);
  if (guide) return `/docs/${guide[1]}/${h}`;
  if (file === 'BUILDS.md') return `/builds/${h}`;
  if (file === 'docs/ideas' || file === 'docs/ideas/' || file === 'docs/ideas/README.md') return `/ideas/${h}`;
  const idea = file.match(/^docs\/ideas\/([a-z0-9-]+)\.md$/);
  if (idea) return `/ideas/${idea[1]}/${h}`;
  if (file.startsWith('docs/assets/')) return `/assets/${file.slice('docs/assets/'.length)}`;
  return null;
}

function rewrite(url, fromDir) {
  if (url.startsWith(SITE)) return url.slice(SITE.length - 1);
  if (url.startsWith(RAW)) return sitePath(url.slice(RAW.length)) ?? url;
  if (/^[a-z]+:|^#|^\//i.test(url)) return url;
  const target = posix.normalize(posix.join(fromDir, url)).replace(/^\.\//, '');
  return sitePath(target) ?? `${GH}/blob/main/${target}`;
}

const unescape = (s) =>
  s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');

function render(relFile, transform = (x) => x) {
  return renderSrc(transform(readFileSync(resolve(repo, relFile), 'utf8')), relFile);
}

// Code blocks become their own parts, so the page can render each one as a ReUI code block.
// The HTML between them is kept as written; Astro joins the parts back in order.
function splitCode(html) {
  const parts = [];
  let last = 0;
  for (const m of html.matchAll(/<pre><code(?: class="language-([\w-]+)")?>([\s\S]*?)<\/code><\/pre>\n?/g)) {
    if (m.index > last) parts.push({ type: 'html', html: html.slice(last, m.index) });
    parts.push({ type: 'code', language: m[1] ?? '', code: unescape(m[2]).replace(/\n$/, '') });
    last = m.index + m[0].length;
  }
  if (last < html.length) parts.push({ type: 'html', html: html.slice(last) });
  return parts;
}

// <!-- tabs --> ... <!-- /tabs --> with an h3 per tab becomes a tab control on the site; on
// GitHub it reads as plain sections.
function splitTabs(html) {
  const parts = [];
  let last = 0;
  for (const m of html.matchAll(/<!-- tabs -->\n?([\s\S]*?)<!-- \/tabs -->\n?/g)) {
    if (m.index > last) parts.push(...splitCode(html.slice(last, m.index)));
    const tabs = [...m[1].matchAll(/<h3 id="([^"]+)">([\s\S]*?)<\/h3>\n?([\s\S]*?)(?=<h3 id=|$)/g)].map((t) => ({
      id: t[1],
      label: t[2].replace(/<[^>]+>/g, ''),
      parts: splitCode(t[3]),
    }));
    parts.push({ type: 'tabs', tabs });
    last = m.index + m[0].length;
  }
  if (last < html.length) parts.push(...splitCode(html.slice(last)));
  return parts;
}

function renderSrc(src, relFile) {
  const fromDir = posix.dirname(relFile) === '.' ? '' : posix.dirname(relFile);
  const md = new Marked({ gfm: true });
  md.use({
    walkTokens(t) {
      if (t.type === 'link' || t.type === 'image') t.href = rewrite(t.href, fromDir);
    },
  });
  let html = md.parse(src);
  // Diagrams: GitHub picks the light or dark PNG by theme. The site is dark only, so it shows the
  // dark one, wider than the text, linked to the full-size file for phones.
  html = html.replace(/<picture>[\s\S]*?<\/picture>/g, (pic) => {
    const dark = (pic.match(/srcset="([^"]+)"/) || [])[1];
    const alt = (pic.match(/alt="([^"]*)"/) || [])[1] ?? '';
    if (!dark) return pic;
    const url = rewrite(dark, fromDir);
    return `<figure class="diagram"><a href="${url}" target="_blank" rel="noopener"><img src="${url}" alt="${alt}" loading="lazy" decoding="async"></a></figure>`;
  });
  // Raw HTML in the Markdown (the README's header) links the same way.
  html = html.replace(/\b(src|href)="([^"]+)"/g, (_, a, u) => `${a}="${rewrite(u, fromDir)}"`);
  const title = (src.match(/^# (.+)$/m) || [])[1] ?? '';
  // The page's own first paragraph, as plain text, for its meta description.
  const para = (src.match(/## The problem\n\n([\s\S]*?)\n\n/) || src.match(/^(?!#|<|\||!|\s)(.+(?:\n(?!\n).+)*)/m) || [])[1] ?? '';
  const summary = para.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').replace(/[*`]/g, '').replace(/\s+/g, ' ').trim();
  // The body without its own H1: the layout prints the title.
  html = html.replace(/^<h1[^>]*>[\s\S]*?<\/h1>\n?/, '');
  // GitHub-style ids on h2 and h3, so README anchors work and the sidebar can list sections.
  const toc = [];
  const seen = new Map();
  html = html.replace(/<h([23])>([\s\S]*?)<\/h\1>/g, (_, level, inner) => {
    const text = inner.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&quot;/g, '"');
    let id = text.toLowerCase().trim().replace(/[^\w\- ]/g, '').replace(/ /g, '-');
    const n = seen.get(id) ?? 0;
    seen.set(id, n + 1);
    if (n) id = `${id}-${n}`;
    if (level === '2') toc.push({ id, text });
    return `<h${level} id="${id}">${inner}</h${level}>`;
  });
  return { title, summary, toc, parts: splitTabs(html) };
}

const ideaFiles = readdirSync(resolve(repo, 'docs/ideas'))
  .filter((f) => f.endsWith('.md') && f !== 'README.md')
  .sort();
const ideaOrder = [...readFileSync(resolve(repo, 'docs/ideas/README.md'), 'utf8').matchAll(/\]\(([a-z0-9-]+)\.md\)/g)].map((m) => m[1]);
const indexSrc = readFileSync(resolve(repo, 'docs/ideas/README.md'), 'utf8');
const oneLine = Object.fromEntries(
  [...indexSrc.matchAll(/^\| \[[^\]]+\]\(([a-z0-9-]+)\.md\) \| (.+?) \|$/gm)].map((m) => [m[1], m[2]]),
);
const ideas = ideaFiles
  .map((f) => {
    const slug = f.replace(/\.md$/, '');
    const src = readFileSync(resolve(repo, `docs/ideas/${f}`), 'utf8');
    return { slug, oneLine: (oneLine[slug] ?? '').replace(/ \(coming in 0\.5\)$/, ''), soon: /Needs livekit-any-sfu 0\.5/.test(src), ...render(`docs/ideas/${f}`) };
  })
  .sort((a, b) => ideaOrder.indexOf(a.slug) - ideaOrder.indexOf(b.slug));

// Builds listed so far: rows of the BUILDS.md table under its header.
const buildsSrc = readFileSync(resolve(repo, 'BUILDS.md'), 'utf8');
const buildRows = buildsSrc.split('\n').filter((l) => /^\| /.test(l) && !/^\| (Date|---)/.test(l)).length;

const version = (readFileSync(resolve(repo, 'src/livekit_any_sfu/__init__.py'), 'utf8').match(/__version__ = "([^"]+)"/) || [])[1] ?? '';

// The docs: docs/guide/README.md's headings and links are the sidebar, in order.
const guideIndex = readFileSync(resolve(repo, 'docs/guide/README.md'), 'utf8');
const api = JSON.parse(execFileSync('python3', [resolve(here, 'api.py')], { encoding: 'utf8' }));
const API_TITLES = { core: 'livekit_any_sfu', runner: 'runner', cloudflare: 'transports.cloudflare', daily: 'transports.daily' };
const nav = [];
for (const block of guideIndex.split(/^## /m).slice(1)) {
  const [group, ...rest] = block.split('\n');
  const items = [];
  // A bare "- Name" line is an umbrella (an SFU); the indented links under it are its pages.
  let under;
  for (const m of rest.join('\n').matchAll(/^(  )?- (?:\[([^\]]+)\]\(([^)]+)\)|(.+))$/gm)) {
    if (m[4]) { under = m[4].trim(); continue; }
    if (!m[1]) under = undefined;
    if (m[3].endsWith('/docs/api/')) {
      for (const p of api) items.push({ title: API_TITLES[p.slug], href: `/docs/api/${p.slug}/`, code: true });
    } else items.push({ title: m[2], href: rewrite(m[3], 'docs/guide'), ...(under ? { under } : {}) });
  }
  nav.push({ group: group.trim(), items });
}
const guide = {};
for (const f of readdirSync(resolve(repo, 'docs/guide')).filter((f) => f.endsWith('.md') && f !== 'README.md')) {
  guide[f.replace(/\.md$/, '')] = { file: `docs/guide/${f}`, ...render(`docs/guide/${f}`) };
}

// One API page per public module, written as Markdown so it renders like every other page.
function apiMarkdown(p) {
  const out = [`# ${API_TITLES[p.slug]}`, '', p.doc, ''];
  for (const it of p.items) {
    out.push(`## ${it.name}`, '', '```python', it.signature, '```', '', it.doc, '');
    if (it.fields?.length) out.push('```python', ...it.fields, '```', '');
    for (const m of it.members ?? []) out.push(`### ${it.name}.${m.name}`, '', '```python', m.signature, '```', '', m.doc, '');
  }
  return out.join('\n');
}
const apiPages = api.map((p) => ({ slug: p.slug, module: p.module, ...renderSrc(apiMarkdown(p), 'src/livekit_any_sfu/x.py') }));
const changelog = render('CHANGELOG.md');

const content = {
  version,
  nav,
  guide,
  api: apiPages,
  changelog,
  // The card image stays on GitHub; on the site the page explains itself.
  builds: { ...render('BUILDS.md', (src) => src.replace(/^!\[[^\]]*\]\(docs\/assets\/builds\.png\)\n\n?/m, '')), count: buildRows },
  // The index page shows its table as cards, so its HTML is the text around the table.
  ideasIndex: render('docs/ideas/README.md', (src) => src.replace(/^\|.*\n?/gm, '')),
  ideas,
  builtAt: new Date().toISOString(),
};

mkdirSync(resolve(site, 'src/data'), { recursive: true });
writeFileSync(resolve(site, 'src/data/content.json'), JSON.stringify(content, null, 2) + '\n');

mkdirSync(resolve(site, 'public/assets'), { recursive: true });
for (const dir of ['', 'diagrams']) {
  mkdirSync(resolve(site, 'public/assets', dir), { recursive: true });
  for (const f of readdirSync(resolve(repo, 'docs/assets', dir))) {
    if (/\.(png|jpe?g|webp|svg|gif)$/.test(f)) copyFileSync(resolve(repo, 'docs/assets', dir, f), resolve(site, 'public/assets', dir, f));
  }
}
copyFileSync(resolve(repo, 'docs/assets/social-preview.png'), resolve(site, 'public/og.png'));

console.log(`Synced ${Object.keys(guide).length} guide pages, ${apiPages.length} API pages, the changelog, builds (${buildRows} listed), ideas index and ${ideas.length} ideas.`);
