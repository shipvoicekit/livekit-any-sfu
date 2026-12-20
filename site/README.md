# anysfu.shipvoice.dev

The website for livekit-any-sfu. It has no content of its own: `npm run sync` reads
`../README.md`, `../BUILDS.md` and `../docs/ideas/*.md` into `src/data/content.json`, and every
page renders from that. Edit the Markdown and the site follows on the next build.

```
npm install
npm run dev      # sync, then the dev server
npm run build    # sync, then a static build in dist/
```

Served from Cloudflare Workers static assets (`wrangler.jsonc`): root directory `site`, build
command `npm run build`, deploy command `npx wrangler deploy`.
