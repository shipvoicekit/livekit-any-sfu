// @ts-check
// anysfu.shipvoice.dev: a static site rendered from the repository's own Markdown.
// `npm run sync` turns README.md, BUILDS.md and docs/ideas/*.md into src/data/content.json
// before every dev and build run. React renders the ReUI and shadcn components; only the code
// blocks hydrate, for their copy button.
import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  site: 'https://anysfu.shipvoice.dev',
  trailingSlash: 'always',
  integrations: [react()],
  vite: { plugins: [tailwindcss()] },
});
