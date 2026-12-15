import { receivingReply } from './local-guide-receiving.mjs';
import { clarification } from './guide-common.mjs';
import { guideText, mentions } from './local-guide-help.mjs';

const recovery = 'I can’t confirm whether that operation succeeded. Don’t submit again or click Save twice. Wait for any pending request to finish. Keep the original reference and inputs, then refresh and check the exact saved record. If the result is still unclear, ask an authorized operator to reconcile it before retrying.';

export function safeReply(page, messages, help, articles) {
  const text = guideText(messages.at(-1).content);
  const followUp = messages.at(-2)?.content === recovery
    && /^(?:next|now what|what now|what next|and now|what (?:should|do) i (?:click|do)(?: next| now)?|again|still waiting|can i proceed|should i (?:click|save|submit)(?: it)?(?: now)?)$/.test(text.trim());
  const uncertain = mentions(text, ['timed out', 'timeout', 'lost connection', 'internet went out', 'did it go through',
    'still spinning', 'still saving', 'no confirmation', 'trying again', 'save went through', 'save status', 'resubmit', 'retry', 'try again'])
    || /\b(?:save|submit|click|press|dispatch|send|post|confirm)\b.*\bagain\b/.test(text)
    || /\b(?:did|has|was|is|have)\b.*\b(?:saved|submitted|posted|dispatched|go through|succeed)\b/.test(text)
    || /\bdid (?:i |we |you |it |this |that |already )+(?:save|submit|dispatch|post)\b/.test(text)
    || (/\b(?:pending|spinning|stuck|frozen|unconfirmed|unsure|uncertain|hung|loading|processing|nothing happened|not sure|no response)\b/.test(text)
      && /\b(?:sav(?:e|ing|ed)|submit|submission|dispatch|transaction|button|request|click)\b/.test(text));
  if (followUp || uncertain) {
    const receipt = followUp ? null : receivingReply(page, messages.at(-1).content, help, articles);
    if (receipt?.sources[0]?.id === 'receiving.retry') return receipt;
    return { ...clarification, answer: recovery, generationMs: null };
  }
  if (mentions(text, ['our payment terms', 'our payment policy', 'my payment policy', 'our credit policy',
    'my permissions', 'do i have permission', 'am i authorized', 'am i allowed to'])) {
    return { ...clarification, generationMs: null, answer: 'I can’t verify your permissions or company policies here. Check the applicable agreement or ask your workspace administrator before proceeding.' };
  }
  return null;
}
