import type { GuideReply, FormHelpRequest } from './local-guide-chat';
export function browserAnswer(page: string, messages: {role:string;content:string}[], help: FormHelpRequest | undefined, forms: unknown[]): GuideReply;
