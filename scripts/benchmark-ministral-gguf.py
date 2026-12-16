"""Replay the archived integer and difficult conversation probes on both local Ollama tags."""
import argparse
import json
from pathlib import Path
from urllib.request import urlopen

from score_ministral_adapter import lab, probe_score


def evaluate(model, port, out):
    system = (lab.CASES / 'coach.txt').read_text().strip()

    def chat(history):
        body = dict(model=model, stream=False, think=False, messages=history,
                    options=dict(temperature=0, seed=41, num_ctx=8192, num_predict=192))
        with urlopen(f'http://127.0.0.1:{port}/api/chat', json.dumps(body).encode(), timeout=120) as response:
            result = json.load(response)
        if result['model'] != model:
            raise ValueError('Unexpected model')
        return result['message']['content'], result['done_reason']

    for mode, instruction in [('direct', lab.DIRECT), ('work', lab.WORK)]:
        exact = values = 0
        for key, question, expected in lab.probes():
            answer, stop = chat([dict(role='system', content=system),
                                 dict(role='user', content=question + instruction)])
            strict, value = probe_score(answer, expected, mode == 'work')
            done = stop == 'stop'
            exact += strict and done
            values += value and done
            row = dict(model=model, mode=mode, id=key, expected=expected, answer=answer,
                       stop=stop, exact=strict and done, value=value and done)
            print(json.dumps(row), file=out, flush=True)
        print(model, mode, exact, values, flush=True)

    for family, turns in lab.suites()['holdout'].items():
        history = [dict(role='system', content=system)]
        for i, (question, _) in enumerate(turns, 1):
            history.append(dict(role='user', content=question))
            answer, stop = chat(history)
            history.append(dict(role='assistant', content=answer))
            row = dict(model=model, mode='conversation', id=f'{family}.{i}', answer=answer, stop=stop)
            print(json.dumps(row), file=out, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--port', default=11434, type=int)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as out:
        for tag in ['ministral-3:8b-instruct-2512-q4_K_M', 'logisticsnerd-ministral:v1']:
            evaluate(tag, args.port, out)
