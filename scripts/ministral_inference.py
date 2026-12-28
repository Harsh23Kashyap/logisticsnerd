"""Phase 1 stock inference experiments. No retrieval, answer keys or tools in prompts."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import ministral_eval as ev
from ministral_conversation import CASES, message, prompt, sha

ROOT = CASES / 'inference'
STOCK = ev.lines(ev.STOCK)[0]
WORK = 'First write one short calculation with the relevant quantities. Then follow the final line format.'
DIRECT = 'Give only the final line.'
CHECK = 'Check the draft against the original facts, units and arithmetic. Correct any mistake. ' + WORK
AUDIT = 'Independently check the draft against the facts. Give a short equation and identify any error.'
STRUCTURE = 'Draft a compact JSON object with fields facts, equation and result.'
RECONCILE = (
    'For an order check, write these two equations first. Remaining = ordered minus delivered. '
    'Difference = claimed due minus remaining. Positive means OVER, negative UNDER, zero OK. '
    'End with just the label, absolute difference and remaining on one line. '
    'Otherwise use the following rule. ' + WORK
)
EXAMPLES = """
For a balance check, solve the remaining quantity first, then subtract it from the claim.
Examples (ordered, delivered, claimed):
50, 19, 34 -> 50 - 19 = 31 remaining. 34 - 31 = +3. Claim is 3 too high. Check delivery count.
80, 29, 47 -> 80 - 29 = 51 remaining. 47 - 51 = -4. Claim is 4 too low. Check delivery count.
40, 15, 25 -> 40 - 15 = 25 remaining. 25 - 25 = 0. Claim matches.
When a coded line is requested these examples end in OVER 3 31, UNDER 4 51 and OK 0 25 respectively.
Use only the actual question's numbers. For other tasks just calculate directly."""
ARMS = {
    'direct': dict(instruction=DIRECT),
    'work': {},
    'twice': dict(passes=2),
    'thrice': dict(passes=3),
    'structured': dict(passes=2, instruction=STRUCTURE),
    'short': dict(budget=48),
    'warm': dict(temp=.3),
    'nucleus': dict(temp=.3, top_p=.9),
    'window': dict(context=512),
    'inline': dict(inline=True),
    'kv8': dict(kv_bits=8),
    'ollama': dict(runtime='ollama'),
    'reconcile': dict(instruction=RECONCILE),
    'examples': dict(examples=True),
    'pairs': dict(pairs=True),
}
DEFAULT = dict(instruction=WORK, passes=1, budget=192, temp=0, top_p=1, context=8192,
               inline=False, kv_bits=None, runtime='mlx')


def probes():
    # All reference values are computed outside generation.
    for key, question, result in [
        ('sum', 'Combine 286 loose pins with 397 more. Total pins?', 286+397),
        ('subtract', 'A spool started at 904 metres. Cut off 367 metres. Metres left?', 904-367),
        ('order', 'A theatre booked 153 costumes. We handed over 89. How many do we owe?', 153-89),
        ('partial', 'Of 214 ordered lenses, 67 came by air and 58 by road. How many still missing?', 214-67-58),
        ('damage', 'Of 176 mirrors unloaded, 23 chipped and another 14 shattered. Intact mirrors?', 176-23-14),
        ('units', 'We decant 7.25 litres into 250 ml bottles. How many full bottles?', 7250//250),
        ('freight', 'A haul costs 875 cents plus 36 cents per km for 27 km. Total cents?', 875+36*27),
        ('price', 'A 24-piece tray costs 3192 cents. Price per piece in cents?', 3192//24),
        ('tax', 'Add 8 percent tax to 3750 cents. Total cents?', 3750*108//100),
        ('discount', 'Apply 35 percent off 8600 cents. Payable cents?', 8600*65//100),
        ('packs', 'Each crate has 18 bundles of 6 cords. How many cords in 7 crates?', 18*6*7),
        ('combined', 'Take 20 percent off 4500 cents then apply 5 percent tax. Total cents?', 4500*80*105//10000),
    ]:
        yield key, question + ' Final line must be just the integer.', str(result)
    for key, name, total, sent, due in [
        ('lee', 'Lee', 24, 17, 9), ('low', 'Dana', 85, 32, 48),
        ('high', 'Ravi', 126, 63, 73), ('equal', 'Noor', 91, 38, 53),
        ('zero', 'Max', 47, 47, 0), ('short', 'Bea', 112, 76, 35),
    ]:
        delta = sent + due - total
        label = 'OVER' if delta > 0 else 'UNDER' if delta < 0 else 'OK'
        q = (f'{name} ordered {total}. We delivered {sent} and still owe {due}. Looks fine, right? '
             'Compare delivered plus claimed due with ordered. Final line must contain OVER, UNDER or OK, '
             'then absolute discrepancy, then correct remaining quantity, separated by spaces.')
        yield key, q, f'{label} {abs(delta)} {total-sent}'


def mlx_engine():
    import mlx.core as mx
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = ev.load_stock(STOCK)

    def generate(messages, cfg):
        tokens = prompt(tokenizer, messages)
        if len(tokens) + cfg['budget'] > 8192:
            raise ValueError('Context overflow')
        sampler = make_sampler(temp=cfg['temp'], top_p=cfg['top_p'])
        mx.reset_peak_memory()
        parts = []
        for r in stream_generate(model, tokenizer, tokens, sampler=sampler, max_tokens=cfg['budget'],
                                 max_kv_size=None if cfg['context'] == 8192 else cfg['context'],
                                 kv_bits=cfg['kv_bits'], quantized_kv_start=0):
            parts.append(r.text)
        return dict(answer=''.join(parts), stop=r.finish_reason, tokens=r.generation_tokens,
                    input=len(tokens), bytes=mx.get_peak_memory())
    mx.random.seed(STOCK['seed'])
    return generate


def ollama_engine():
    from runpy import run_path

    chat = run_path(str(Path(__file__).with_name('benchmark-ministral-chat.py')))
    request, model = chat['request'], chat['MODEL']
    digest = next(m['digest'] for m in request('tags')['models'] if m['name'] == model)
    if (digest != '1922accd5827ebe6829e536369195db25eaf664528dc66206d646ea3bb386b71'
            or request('version')['version'] != '0.40.21'):
        raise ValueError('Unexpected Ollama model or runtime')

    def generate(messages, cfg):
        options = dict(seed=STOCK['seed'], num_ctx=cfg['context'], num_predict=cfg['budget'],
                       temperature=cfg['temp'], top_p=cfg['top_p'])
        r = request('chat', dict(model=model, options=options, messages=messages, stream=False, think=False))
        if r['model'] != model or not r['done']:
            raise RuntimeError('Unexpected Ollama response')
        size = next(m['size_vram'] for m in request('ps')['models'] if m['digest'] == digest)
        return dict(answer=r['message']['content'], stop=r['done_reason'], tokens=r['eval_count'],
                    input=r['prompt_eval_count'], bytes=size)
    return generate


DEMOS = [
    ('I ordered 50. Delivered 19. Claimed due 34. Check and end with direction, gap, remaining.',
     '50 - 19 = 31 remaining. 34 - 31 = 3 too high.\nOVER 3 31'),
    ('I ordered 80. Delivered 29. Claimed due 47. Check and end with direction, gap, remaining.',
     '80 - 29 = 51 remaining. 51 - 47 = 4 too low.\nUNDER 4 51'),
    ('I ordered 40. Delivered 15. Claimed due 25. Check and end with direction, gap, remaining.',
     '40 - 15 = 25 remaining. 25 - 25 = 0 difference.\nOK 0 25'),
    ('6 bags of 12 apples. How many apples? Final line must be just the integer.', '6 × 12 = 72\n72'),
]


def trial(generate, cfg, question):
    system = STOCK['prompt'] + (EXAMPLES if cfg.get('examples') else '')
    messages = [message('system', system)]
    if cfg.get('pairs'):
        for example, reply in DEMOS:
            messages.extend([message('user', example + '\n' + WORK), message('assistant', reply)])
    if cfg['inline']:
        messages = [message('system', '')]
        question = system + '\n\n' + question
    stages = {1: [], 2: [CHECK], 3: [AUDIT, CHECK]}[cfg['passes']]
    trace = []
    for instruction in [question + '\n' + cfg['instruction'], *stages]:
        messages.append(message('user', instruction))
        start = perf_counter()
        row = generate(messages, cfg)
        row['seconds'] = round(perf_counter()-start, 4)
        trace.append(row)
        messages.append(message('assistant', row['answer']))
    return trace


# Unformatted follow-up on the same development orders, with no output schema.
GUIDANCE = (
    'For a disputed balance, calculate remaining = ordered minus delivered, then compare the claimed '
    'balance to that result. State whether it matches, the size and direction of any discrepancy, '
    'and the correct remaining amount. Show the calculation briefly. Ask for verification if inconsistent.'
)


def conversation_checks(folder, name):
    generate = mlx_engine()
    modes = [('coach', ''), ('guided', '\n' + GUIDANCE)] if name == 'dialogue' else [('examples', EXAMPLES)]
    with (folder / f'{name}.jsonl').open('x') as out:
        for key, question, expected in probes():
            if expected.isdigit():
                continue
            question = question.split(' Compare')[0]
            for mode, suffix in modes:
                messages = [message('system', STOCK['prompt'] + suffix), message('user', question)]
                result = generate(messages, DEFAULT)
                print(json.dumps(dict(id=key, mode=mode, question=question, **result),
                                 ensure_ascii=False), file=out, flush=True)


def context_checks(folder):
    generate = mlx_engine()
    manifest = '\n'.join(f'Crate {i}: route west, grey fabric, hold for inspection.' for i in range(50))
    with (folder / 'context.jsonl').open('x') as out:
        for total, sent in [(82, 39), (157, 46)]:
            question = (f'Pink fabric order: {total} rolls. Unrelated manifest follows.\n{manifest}\n'
                        f'For pink fabric only, {sent} rolls shipped. How many remain? '
                        'Final line must be just the integer. ' + WORK)
            for context in (8192, 512):
                messages = [message('system', STOCK['prompt']), message('user', question)]
                result = generate(messages, DEFAULT | dict(context=context))
                print(json.dumps(dict(total=total, sent=sent, context=context, **result)), file=out)


def run(folder, arms):
    ev.verify()
    folder.mkdir(exist_ok=True, parents=True)
    for arm in arms:
        if arm in ('dialogue', 'demonstrated'):
            conversation_checks(folder, arm)
            continue
        if arm == 'context':
            context_checks(folder)
            continue
        cfg = DEFAULT | ARMS[arm]
        generate = mlx_engine() if cfg['runtime'] == 'mlx' else ollama_engine()
        generate([message('user', 'Say hi.')], cfg)
        with (folder / f'{arm}.jsonl').open('x') as out:
            def save(row):
                print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
            save(dict(arm=arm, config=cfg, stock=sha(ev.STOCK)))
            for key, question, _ in probes():
                save(dict(id=key, question=question, trace=trial(generate, cfg, question)))
        print(arm, flush=True)
        del generate


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('arms', nargs='+', choices=[*ARMS, 'dialogue', 'demonstrated', 'context'])
    args = parser.parse_args()
    run(args.folder, args.arms)
