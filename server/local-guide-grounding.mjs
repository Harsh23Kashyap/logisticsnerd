import { clarification, workspaces } from './guide-common.mjs';
export { clarification, workspaces, formSnapshot, checkedMoneyEntry } from './guide-common.mjs';
import { lesson } from './logistics-library.mjs';
import actions from '../src/domain/local-guide-actions.json' with { type: 'json' };
import { recordRequirements } from './local-guide-records.mjs';

// A small, stable index fits in one prompt. Keep cross-workspace topics available
// even when a beginner uses different words from the form labels.
export function selectGuides(articles, scope) {
  return articles.filter(guide => guide.scope === scope || guide.scope === 'orientation');
}

export function guideFormat(guides, scope, forms) {
  return {
    type: 'object', required: ['mode', 'guideId', 'workspace', 'form'], additionalProperties: false,
    properties: {
      mode: { type: 'string', enum: ['guide', 'explain', 'clarify'] },
      guideId: { type: 'string', enum: ['', ...guides.map(guide => guide.id)] },
      workspace: { type: 'string', enum: ['', ...Object.keys(workspaces).filter(path => workspaces[path].scope === scope)] },
      form: { type: 'string', enum: ['', ...forms.map(form => form.id)] },
    },
  };
}

// Only reviewed, non-submitting procedures can expose their full article steps in chat.
const readOnlyGuides = new Set([
  'purchasing.read-demand', 'purchasing.verify-customer-line', 'purchasing.progress',
  'receiving.reservation-splits', 'stock.by-location', 'shipping.plan-quantity',
]);
const preparation = {
  'purchasing.allocate': 'In **Allocate to a customer**, choose the intended **Draft purchase line** and **Customer line**. Enter the quantity and any required cost share.',
  'purchasing.approve': 'This is a partial check. An authorized approver must verify the live quote terms and expiry, dates, remaining shortage, usable stock, full allocation and budget before approving.',
  'receiving.record-delivery': 'Verify the exact physical delivery reference and approved purchase line. Match each received portion to its item, stock location and quantity, and verify each reservation split against the outstanding allocation. A line balance does not identify a posted delivery.',
  'receiving.retry': 'Keep the original receipt reference and identical inputs. An acknowledged command with a failed refresh leaves a stale view. If the result is uncertain, have an authorized operator reconcile the exact receipt. A new request key does not guarantee replay.',
  'shipping.create-draft': 'In **Choose a customer order**, select the intended order. In **Prepare a shipment**, enter a unique shipment number.',
  'shipping.dispatch': 'Verify the intended draft and its saved lines. Enter the carrier, dispatch date and an existing tracking or label reference once the goods are ready.',
  'shipping.refresh-retry': 'Keep the exact inputs and original reference. Refresh Shipping and verify the existing order and shipment. If the result remains unclear, reconcile the record before any new command.',
};

function persistentReply(guide, mode, forms, page, records, base) {
  const action = actions[guide.id];
  const requiredForm = action?.form ?? (guide.id === 'purchasing.quote' ? 'quote' : null);
  const form = forms.find(candidate => candidate.id === requiredForm);
  const blocked = form?.fields.filter(field => field.unavailable).map(field => field.name) ?? [];
  if (blocked.length) return { ...base, checked: false,
    answer: `No options are available for ${blocked.join(' and ')}. Resolve this prerequisite before continuing.` };
  if (mode === 'guide' && readOnlyGuides.has(guide.id)) return { ...base, steps: guide.steps };
  if (mode === 'explain' && !['purchasing.approve', 'receiving.retry', 'shipping.refresh-retry'].includes(guide.id)) return base;
  const recordBlocker = records ? recordRequirements(guide.id, records) : undefined;
  const review = action && page === action.page
    ? 'For submission steps, use **Review a form action** to choose your intended action and confirm the exact records.'
    : '';
  const details = preparation[guide.id] ?? guide.prerequisites.join('\n');
  return { ...base, checked: !recordBlocker, answer: [base.answer, recordBlocker, details, review].filter(Boolean).join('\n\n') };
}

export function groundModelReply(result, guides, forms, page, scope, records) {
  if (!result || typeof result !== 'object' || Object.keys(result).length !== 4
    || !['mode', 'guideId', 'workspace', 'form'].every(key => typeof result[key] === 'string')) return clarification;
  const guide = guides.find(item => item.id === result.guideId);
  if (!guide) return clarification;
  if (guide.scope === 'education') {
    return ['explain', 'guide'].includes(result.mode) && !result.form && !result.workspace
      ? lesson([guide]) : clarification;
  }
  const sources = [{ id: guide.id, title: guide.title }];
  const summary = { answer: guide.summary, steps: [], sources, workspace: null, checked: true, checkedLabel: 'App guide' };
  if (result.mode === 'explain') {
    if (result.workspace || result.form) return clarification;
    return guide.scope === 'persistent-ui' ? persistentReply(guide, result.mode, forms, page, records, summary) : summary;
  }
  if (result.mode !== 'guide' || !guide.steps.length) return clarification;
  if (guide.scope === 'orientation') return { ...summary, steps: guide.steps };
  if (guide.scope !== scope) return clarification;
  const eligible = guide.routes.filter(path => workspaces[path]?.scope === scope);
  const path = result.workspace || (eligible.includes(page) ? page : eligible.length === 1 ? eligible[0] : '');
  if (!eligible.includes(path)) return clarification;
  return persistentReply(guide, result.mode, forms, page, records, {
    ...summary, workspace: path === page ? null : { href: path, label: workspaces[path].label },
  });
}
