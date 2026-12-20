import content from './data/content.json';

export type Idea = (typeof content.ideas)[number];
export type Page = { title: string; summary: string; toc: { id: string; text: string }[]; parts: unknown[] };
export type NavItem = { title: string; href: string; code?: boolean; under?: string };
export const { builds, ideasIndex, ideas, nav, guide, api, changelog, version: VERSION } = content as typeof content & {
  nav: { group: string; items: NavItem[] }[];
};
export const ISSUE_FORM = 'https://github.com/shipvoicekit/livekit-any-sfu/issues/new?template=add-build.yml';
export const EDIT = (file: string) => `https://github.com/shipvoicekit/livekit-any-sfu/blob/main/${file}`;

/** Every docs page in sidebar order, for previous / next links. */
export const docsOrder: NavItem[] = nav.flatMap((g) => g.items);
export const groupOf = (href: string) => nav.find((g) => g.items.some((i) => i.href === href))?.group ?? '';
