"""Run fictional multi-turn conversations directly against the local Ollama model."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1] / 'docs/standalone/local-ai/conversations'
MODEL = 'ministral-3:8b-instruct-2512-q4_K_M'
OPTIONS = dict(temperature=0, seed=41, num_ctx=8192, num_predict=192)
BASE = 'You are a chat assistant for LogisticsNerd. You cannot see the screen, read records or perform actions.'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


client = build_opener(ProxyHandler({}), NoRedirect())


def request(path, body=None):
    req = Request('http://127.0.0.1:11439/api/' + path,
                  data=json.dumps(body).encode() if body else None,
                  headers={'Content-Type': 'application/json'})
    with client.open(req, timeout=120) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=['baseline', 'brief', 'coach', 'advisor'])
    parser.add_argument('output', type=Path)
    parser.add_argument('--suite', choices=['cases', 'holdout', 'memory', 'memory-received'], default='cases')
    parser.add_argument('--case', action='append', help='Run only the named conversation (repeatable)')
    parser.add_argument('--limit', type=int, choices=[192, 512], default=192)
    parser.add_argument('--last-pair', action='store_true', help='Supply only the previous exchange')
    args = parser.parse_args()
    options = {**OPTIONS, 'num_predict': args.limit}
    model = next(m for m in request('tags')['models'] if m['name'] == MODEL)
    coach = (ROOT / 'coach.txt').read_text().strip()
    prompt = {'baseline': BASE, 'brief': '\n'.join(coach.splitlines()[:2]), 'coach': coach,
              'advisor': (ROOT / 'advisor.txt').read_text().strip()}[args.variant]
    cases = json.loads((ROOT / (args.suite + '.json')).read_text())
    if args.case:
        unknown = set(args.case) - cases.keys()
        if unknown:
            parser.error(f'Unknown conversations: {sorted(unknown)}')
        cases = {key: cases[key] for key in args.case}
    with args.output.open('x', encoding='utf-8') as out:
        def log(row):
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
        log(dict(model=MODEL, digest=model['digest'], runtime=request('version')['version'],
                 prompt=prompt, options=options, suite=args.suite, variant=args.variant,
                 history='last-pair' if args.last_pair else 'full'))
        for case, turns in cases.items():
            messages = [dict(role='system', content=prompt)]
            for number, (question, rubric) in enumerate(turns, 1):
                messages.append(dict(role='user', content=question))
                context = messages[:1] + messages[1:][-3:] if args.last_pair else messages
                start = perf_counter()
                result = request('chat', dict(model=MODEL, options=options, messages=context,
                                              stream=False, think=False, keep_alive='5m'))
                if result['model'] != MODEL or not result['done']:
                    raise RuntimeError('Unexpected model or incomplete response')
                answer = result['message']['content']
                log(dict(id=f'{case}.{number}', question=question, rubric=rubric, answer=answer,
                         seconds=round(perf_counter()-start, 3), tokens=result['eval_count'],
                         stop=result['done_reason']))
                messages.append(dict(role='assistant', content=answer))
                print(case, number, result['done_reason'], flush=True)


if __name__ == '__main__':
    main()
