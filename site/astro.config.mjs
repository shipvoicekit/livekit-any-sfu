// @ts-check
// anysfu.shipvoice.dev: a static site rendered from the repository's own Markdown.
// `npm run sync` turns README.md, BUILDS.md and docs/ideas/*.md into src/data/content.json
// before every dev and build run.
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://anysfu.shipvoice.dev',
  trailingSlash: 'always',
});
