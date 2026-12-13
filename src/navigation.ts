import './navigation.css';

export function navigation(active: 'purchasing' | 'business' | 'shipments'): string {
  const pages = [
    { id: 'business', href: '/business.html', label: 'Business setup & records' },
    { id: 'purchasing', href: '/purchasing.html', label: 'Purchasing' },
    { id: 'shipments', href: '/shipments.html', label: 'Shipping' },
  ];
  return `<nav class="workflow-nav" aria-label="Workspaces">${pages.map(page =>
    `<a href="${page.href}"${page.id === active ? ' aria-current="page"' : ''}>${page.label}</a>`,
  ).join('')}</nav>`;
}
