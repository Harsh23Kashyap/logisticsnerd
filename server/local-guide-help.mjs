import { clarification, workspaces } from './guide-common.mjs';

const normalize = value => ` ${value.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()} `;
export const guideText = normalize;
export const mentions = (text, phrases) => phrases.some(phrase => text.includes(normalize(phrase)));
export const asksNext = text => /^(hi|hey|hello|help|next|done|start|i m lost|i m stuck|what now|what do i do|where to start|and then)$/.test(text.trim()) || mentions(text, [
  'what next', 'what s next', 'what should i do next', 'what do i do now', 'what do i do next',
  'now what', 'next step', 'what should i do first', 'where do i start', 'how do i start',
  'where should i start', 'walk me through my first order', 'i m new', 'first time here',
  'what do i click', 'what do i do here', 'what do i do first', 'i just signed up',
]);
export const helpForm = (help, workflow) => Array.isArray(help?.forms)
  ? help.forms.slice(0, 4).find(form => form?.workflow === workflow)
  : undefined;

export function checkedHelp(articles, source, options) {
  const article = articles.find(guide => guide.id === source);
  if (!article) return null;
  const { href, ...content } = options;
  return { ...clarification, ...content, checked: true, generationMs: null,
    workspace: href ? { href, label: workspaces[href].label } : null,
    sources: [{ id: article.id, title: article.title }] };
}
