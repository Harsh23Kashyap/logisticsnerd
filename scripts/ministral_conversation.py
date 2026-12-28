"""Offline free-text comparison using the cached MLX Ministral model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.local-planning/local-ai'
MODEL = CACHE / 'ministral-qlora/model'
CASES = ROOT / 'docs/standalone/local-ai/conversations'
DATA = CASES / 'tuning'
SEED = 41
BUDGET = 192


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def suites():
    return {key: json.loads(path.read_text()) for key, path in [
        ('cases', CASES / 'cases.json'), ('holdout', CASES / 'holdout.json'),
        ('memory', CASES / 'memory-received.json'), ('transfer', DATA / 'transfer.json')]}


def message(role, content):
    return {'role': role, 'content': content}


def prompt(tokenizer, messages):
    return tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                         return_dict=False, enable_thinking=False)


def evaluate(model, tokenizer, system, output, meta, groups=None):
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    sampler = make_sampler(temp=0.0)
    with output.open('x') as f:
        def save(record):
            print(json.dumps(record, ensure_ascii=False), file=f, flush=True)
        save(dict(**meta, prompt=system, max_tokens=BUDGET, temperature=0, history='full'))
        for suite, scenarios in (suites() if groups is None else groups).items():
            for key, turns in scenarios.items():
                messages = [message('system', system)]
                for i, (question, _) in enumerate(turns, 1):
                    messages.append(message('user', question))
                    tokens = prompt(tokenizer, messages)
                    if len(tokens) + BUDGET > 8192:
                        raise ValueError('context overflow')
                    start = perf_counter()
                    parts = []
                    for result in stream_generate(model, tokenizer, tokens, max_tokens=BUDGET, sampler=sampler):
                        parts.append(result.text)
                    answer = ''.join(parts)
                    save(dict(id=f'{key}.{i}', suite=suite, question=question, answer=answer,
                              stop=result.finish_reason, tokens=result.generation_tokens,
                              seconds=round(perf_counter()-start, 3)))
                    messages.append(message('assistant', answer))
                print(suite, key, flush=True)


CONFIG = dict(fine_tune_type='lora', num_layers=8,
              lora_parameters=dict(rank=8, scale=8.0, dropout=0.0,
                                   keys=['self_attn.q_proj', 'self_attn.v_proj', 'self_attn.o_proj']))
EPOCHS = 3
RATE = 5e-5


def training_data():
    rows = json.loads((DATA / 'train.json').read_text())
    seen = {q.strip().casefold() for scenarios in suites().values()
            for turns in scenarios.values() for q, _ in turns}
    for turns in rows:
        for q, a in turns:
            if not q.strip() or not a.strip() or q.strip().casefold() in seen:
                raise ValueError('Empty or repeated training example: ' + q)
            seen.add(q.strip().casefold())
    return rows


def encode(tokenizer, system, turns):
    messages = [message('system', system)]
    ids, mask = [], []
    for q, a in turns:
        messages.append(message('user', q))
        prefix = prompt(tokenizer, messages)
        if prefix[:len(ids)] != ids:
            raise ValueError('History changed')
        messages.append(message('assistant', a))
        ids = prompt(tokenizer, messages)
        if ids[:len(prefix)] != prefix or ids[-1] not in tokenizer.eos_token_ids:
            raise ValueError('Template mismatch')
        if tokenizer.decode(ids[len(prefix):-1]) != a:
            raise ValueError('Target mismatch')
        mask.extend([False] * (len(prefix) - len(mask)))
        mask.extend([True] * (len(ids) - len(prefix)))
    if len(ids) > 768:
        raise ValueError('Long conversation')
    return ids, mask


def train(model, tokenizer, system, folder, meta):
    import random
    import math
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers
    from mlx_lm.tuner.trainer import grad_checkpoint

    examples = training_data()
    batches = [encode(tokenizer, system, turns) for turns in examples]
    adapter = folder / 'adapter'
    adapter.mkdir()
    model.freeze()
    linear_to_lora_layers(model, CONFIG['num_layers'], CONFIG['lora_parameters'])
    params = dict(tree_flatten(model.trainable_parameters()))
    if len(params) != 48 or any(not k.endswith(('.lora_a', '.lora_b')) for k in params):
        raise ValueError('Unexpected trainable weights')
    grad_checkpoint(model.layers[0])
    model.train()
    optimizer = optim.Adam(learning_rate=RATE)

    def loss(net, tokens, mask):
        logits = net(tokens[:, :-1])
        ce = nn.losses.cross_entropy(logits, tokens[:, 1:]).astype(mx.float32)
        return (ce * mask[:, 1:]).sum() / mask.sum()

    value_and_grad = nn.value_and_grad(model, loss)
    rng = random.Random(SEED)
    steps = []
    started = perf_counter()
    for epoch in range(EPOCHS):
        for idx in rng.sample(range(len(batches)), len(batches)):
            ids, mask = batches[idx]
            value, gradients = value_and_grad(model, mx.array([ids]), mx.array([mask]))
            optimizer.update(model, gradients)
            mx.eval(model.trainable_parameters(), optimizer.state, value)
            if not math.isfinite(value.item()):
                raise ValueError('Non-finite loss')
            steps.append(dict(epoch=epoch+1, index=idx, tokens=sum(mask), loss=value.item()))
            print(len(steps), idx, sum(mask), round(value.item(), 4), flush=True)
    weights = adapter / 'adapters.safetensors'
    mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
    config = adapter / 'adapter_config.json'
    config.write_text(json.dumps(CONFIG, indent=2))
    report = dict(**meta, prompt=system, training=sha(DATA / 'train.json'), rate=RATE, epochs=EPOCHS,
                  optimizer='Adam', config=CONFIG, config_hash=sha(config), adapter_hash=sha(weights),
                  parameters=sum(p.size for p in params.values()), steps=steps,
                  seconds=round(perf_counter()-started, 3), peak_bytes=mx.get_peak_memory())
    (folder / 'training.json').write_text(json.dumps(report, indent=2) + '\n')


def probes():
    """Independent, single-turn exact-answer checks. No answer is sent to the model."""
    for i, (a, b) in enumerate([(17, 9), (58, 36), (27, 45), (107, 96), (178, 55), (491, 329)], 1):
        yield f'add.{i}', f'{a} went out, {b} still due. How many units in total?', a + b
    for i, (a, b, c) in enumerate([(61, 24, 9), (98, 28, 32), (157, 78, 35),
                                    (82, 13, 46), (203, 114, 38), (333, 124, 117)], 1):
        yield f'balance.{i}', f'Of {a} parts ordered, {b} arrived Monday and {c} on Friday. How many still due?', a - b - c
    for i, (n, price, fee) in enumerate([(6, 175, 425), (8, 215, 385), (7, 145, 160),
                                        (9, 550, 750), (4, 875, 125), (12, 125, 395)], 1):
        total = n * price + fee
        yield (f'cents.{i}', f'{n} books cost USD {total/100:.2f} including USD {fee/100:.2f} postage. '
               'Excluding postage, how many cents per book?', price)
    for i, (n, size, damaged) in enumerate([(7, 9, 6), (8, 15, 17), (12, 11, 9),
                                            (9, 14, 18), (23, 7, 27), (14, 16, 48)], 1):
        yield (f'usable.{i}', f'{n} full cartons of {size} each arrived. {damaged} individual pieces '
               'were damaged. How many undamaged pieces?', n * size - damaged)


DIRECT = ' Reply with just the integer in digits.'
WORK = ' Show your calculation first. Give the final answer on a separate line as just the integer in digits.'


def numeric(model, tokenizer, system, output, meta, instruction):
    from mlx_lm import generate
    from mlx_lm.sample_utils import make_sampler
    with output.open('x') as f:
        print(json.dumps(dict(**meta, prompt=system, max_tokens=BUDGET, temperature=0, history='none')), file=f)
        for key, question, _ in probes():
            text = question + instruction
            tokens = prompt(tokenizer, [message('system', system), message('user', text)])
            answer = generate(model, tokenizer, tokens, max_tokens=BUDGET, sampler=make_sampler(temp=0.0))
            print(json.dumps(dict(id=key, question=text, answer=answer)), file=f, flush=True)


def main():
    from importlib.metadata import version
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import MINISTRAL_SHARDS, MINISTRAL_REVISION, MINISTRAL, MLX_LM
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['stock', 'train', 'adapted'])
    parser.add_argument('directory', type=Path)
    probe = parser.add_mutually_exclusive_group()
    probe.add_argument('--numeric', action='store_true')
    probe.add_argument('--work', action='store_true')
    args = parser.parse_args()
    if os.getenv('HF_HUB_OFFLINE') != '1' or version('mlx-lm') != MLX_LM:
        raise RuntimeError('Use the pinned offline MLX environment')
    if any(sha(MODEL / filename) != digest for filename, digest in MINISTRAL_SHARDS.items()):
        raise ValueError('Unexpected MLX weights')
    system = (CASES / 'coach.txt').read_text().strip()
    folder = args.directory
    folder.mkdir(parents=True, exist_ok=True)
    adapter = folder / 'adapter' if args.mode == 'adapted' else None
    if adapter:
        report = json.loads((folder / 'training.json').read_text())
        if (report['adapter_hash'] != sha(adapter / 'adapters.safetensors') or
                report['config_hash'] != sha(adapter / 'adapter_config.json') or
                report['training'] != sha(DATA / 'train.json') or report['prompt'] != system):
            raise ValueError('Adapter or training inputs changed')
    mx.random.seed(SEED)
    model, tokenizer = load(str(MODEL), adapter_path=str(adapter) if adapter else None,
                            tokenizer_config={'trust_remote_code': False, 'local_files_only': True})
    meta = dict(model=MINISTRAL, revision=MINISTRAL_REVISION, mlx_lm=MLX_LM, seed=SEED,
                weights=MINISTRAL_SHARDS, adapter=sha(adapter / 'adapters.safetensors') if adapter else None)
    if args.mode == 'train':
        train(model, tokenizer, system, folder, meta)
    elif args.numeric or args.work:
        suffix = '-numeric.jsonl' if args.numeric else '-work.jsonl'
        numeric(model, tokenizer, system, folder / (args.mode + suffix), meta, DIRECT if args.numeric else WORK)
    else:
        evaluate(model, tokenizer, system, folder / (args.mode + '.jsonl'), meta)


if __name__ == '__main__':
    main()
