// Builds the site's data from the repository's Markdown. Every word on the site comes from
// README.md, BUILDS.md and docs/ideas/*.md; links between them become site links, links to
// anything else in the repository go to GitHub.
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, posix, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Marked } from 'marked';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../..');
const site = resolve(here, '..');
const GH = 'https://github.com/shipvoicekit/livekit-any-sfu';
const RAW = 'https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/';

// Repository path (relative to the repo root) to a site URL, or null for "send to GitHub".
function sitePath(p) {
  const [file, hash = ''] = p.split('#');
  const h = hash ? `#${hash}` : '';
  if (file === 'README.md' || file === '') return `/${h}`;
  if (file === 'BUILDS.md') return `/builds/${h}`;
  if (file === 'docs/ideas' || file === 'docs/ideas/' || file === 'docs/ideas/README.md') return `/ideas/${h}`;
  const idea = file.match(/^docs\/ideas\/([a-z0-9-]+)\.md$/);
  if (idea) return `/ideas/${idea[1]}/${h}`;
  if (file.startsWith('docs/assets/')) return `/assets/${file.slice('docs/assets/'.length)}`;
  return null;
}

function rewrite(url, fromDir) {
  if (url.startsWith(RAW)) return sitePath(url.slice(RAW.length)) ?? url;
  if (/^[a-z]+:|^#|^\//i.test(url)) return url;
  const target = posix.normalize(posix.join(fromDir, url)).replace(/^\.\//, '');
  return sitePath(target) ?? `${GH}/blob/main/${target}`;
}

const unescape = (s) =>
  s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');

function render(relFile, transform = (x) => x) {
  const src = transform(readFileSync(resolve(repo, relFile), 'utf8'));
  const fromDir = posix.dirname(relFile) === '.' ? '' : posix.dirname(relFile);
  const md = new Marked({ gfm: true });
  md.use({
    walkTokens(t) {
      if (t.type === 'link' || t.type === 'image') t.href = rewrite(t.href, fromDir);
    },
  });
  let html = md.parse(src);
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
  // Code blocks become their own parts, so the page can render each one as a ReUI code block.
  // The HTML between them is kept as written; Astro joins the parts back in order.
  const parts = [];
  let last = 0;
  for (const m of html.matchAll(/<pre><code(?: class="language-([\w-]+)")?>([\s\S]*?)<\/code><\/pre>\n?/g)) {
    if (m.index > last) parts.push({ type: 'html', html: html.slice(last, m.index) });
    parts.push({ type: 'code', language: m[1] ?? '', code: unescape(m[2]).replace(/\n$/, '') });
    last = m.index + m[0].length;
  }
  if (last < html.length) parts.push({ type: 'html', html: html.slice(last) });
  return { title, summary, toc, parts };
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

const content = {
  version,
  home: render('README.md'),
  builds: { ...render('BUILDS.md'), count: buildRows },
  // The index page shows its table as cards, so its HTML is the text around the table.
  ideasIndex: render('docs/ideas/README.md', (src) => src.replace(/^\|.*\n?/gm, '')),
  ideas,
  builtAt: new Date().toISOString(),
};

mkdirSync(resolve(site, 'src/data'), { recursive: true });
writeFileSync(resolve(site, 'src/data/content.json'), JSON.stringify(content, null, 2) + '\n');

mkdirSync(resolve(site, 'public/assets'), { recursive: true });
for (const f of readdirSync(resolve(repo, 'docs/assets'))) {
  if (/\.(png|jpe?g|webp|svg|gif)$/.test(f)) copyFileSync(resolve(repo, 'docs/assets', f), resolve(site, 'public/assets', f));
}
copyFileSync(resolve(repo, 'docs/assets/social-preview.png'), resolve(site, 'public/og.png'));

console.log(`Synced home, builds (${buildRows} listed), ideas index and ${ideas.length} ideas.`);
