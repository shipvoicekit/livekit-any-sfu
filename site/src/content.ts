import content from './data/content.json';

export type Idea = (typeof content.ideas)[number];
export const { home, builds, ideasIndex, ideas, version: VERSION } = content;
export const ISSUE_FORM = 'https://github.com/shipvoicekit/livekit-any-sfu/issues/new?template=add-build.yml';
export const EDIT = (file: string) => `https://github.com/shipvoicekit/livekit-any-sfu/blob/main/${file}`;
