"""Fit a linear-chain CRF with PyTorch, then export only plain integer weights."""

import argparse
import gzip
import json
import random
from collections import Counter
from pathlib import Path

import torch
from torch import nn

from address_parser.model import MODEL_PATH, TAGS, features
from address_parser.regions import matches

from .samples import training_samples


def encode(examples, device):
    # id 0 is padding. Rare character features back off to shape and gazetteer features.
    ids, counts = {}, Counter()
    dataset = []
    width = 0
    for text, tags in examples:
        rows = []
        for row in features(text, matches(text)):
            encoded = [ids.setdefault(f, len(ids) + 1) for f in row]
            counts.update(encoded)
            rows.append(encoded)
            width = max(width, len(row))
        dataset.append((rows, [TAGS.index(t) for t in tags]))
    vocab = [f for f, i in ids.items() if counts[i] >= 10]
    remap = torch.zeros(len(ids) + 1, dtype=torch.long, device=device)
    remap[[ids[f] for f in vocab]] = torch.arange(1, len(vocab) + 1, device=device)
    dataset.sort(key=lambda pair: len(pair[0]))
    print(f"{len(dataset)} sequences, {len(vocab)} features", flush=True)
    return dataset, width, remap, vocab


def pack(data, width, remap, batch_size):
    batches = []
    empty = [0] * width
    for i in range(0, len(data), batch_size):
        batch = data[i : i + batch_size]
        length = len(batch[-1][0])
        x, y = [], []
        for rows, tags in batch:
            pad = length - len(rows)
            x.append([r + [0] * (width - len(r)) for r in rows] + [empty] * pad)
            y.append(tags + [-1] * pad)
        inputs = remap[torch.tensor(x, dtype=torch.int32, device=remap.device)]
        labels = torch.tensor(y, dtype=torch.long, device=remap.device)
        batches.append((inputs, labels))
    return batches


class CRF(nn.Module):
    def __init__(self, size):
        super().__init__()
        self.weights = nn.Embedding(size + 1, len(TAGS), padding_idx=0)
        nn.init.zeros_(self.weights.weight)
        self.transitions = nn.Parameter(torch.zeros(len(TAGS), len(TAGS)))

    def forward(self, x, y):
        # Random feature dropout makes unseen names and roads less surprising.
        x = x.masked_fill(torch.rand(x.shape, device=x.device) < 0.08, 0)
        scores = self.weights(x).sum(dim=2)
        valid = y >= 0
        labels = y.clamp_min(0)
        unary = scores.gather(2, labels.unsqueeze(2)).squeeze(2)
        pairs = self.transitions[labels[:, :-1], labels[:, 1:]]
        gold = (unary * valid).sum(1) + (pairs * valid[:, 1:]).sum(1)
        # Forward algorithm for log Z. The padded suffix does not advance the chain.
        alpha = scores[:, 0]
        for i in range(1, y.shape[1]):
            step = torch.logsumexp(alpha.unsqueeze(2) + self.transitions, dim=1)
            alpha = torch.where(valid[:, i : i + 1], scores[:, i] + step, alpha)
        return (torch.logsumexp(alpha, dim=1) - gold).mean()

    def export(self, path, vocab):
        def quantize(tensor):
            return (tensor.detach() * 100).round().int().cpu().tolist()

        emissions = dict(zip(vocab, quantize(self.weights.weight[1:])))
        transitions = quantize(self.transitions)
        # Penalize incomplete BI*E spans in the exported integer model. This
        # keeps the same Viterbi implementation and tie handling on every CPU.
        penalty = -4000
        for i, tag in enumerate(TAGS):
            for j, following in enumerate(TAGS):
                if (tag in "BI") != (following in "IE"):
                    transitions[i][j] = penalty
            if tag in "BI" and ">$" in emissions:
                emissions[">$"][i] = penalty
            if tag in "IE" and "<^" in emissions:
                emissions["<^"][i] = penalty
        weights = {"tags": TAGS, "emissions": emissions, "transitions": transitions}
        data = json.dumps(weights, ensure_ascii=False, separators=(",", ":")).encode()
        path.write_bytes(gzip.compress(data, mtime=0))
        print(f"Saved {path} ({path.stat().st_size} bytes)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--samples", type=int, default=100000)
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261229)
    ap.add_argument("--batch-size", type=int, default=512)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--synthetic-only", action="store_true", help="Do not use Hugging Face data")
    ap.add_argument("--output", type=Path, default=MODEL_PATH)
    args = ap.parse_args()
    if min(args.epochs, args.samples, args.batch_size) < 1:
        ap.error("samples, epochs and batch-size must be positive")
    torch.manual_seed(args.seed)
    torch.set_num_threads(4)
    rng = random.Random(args.seed)
    print("Training device:", args.device, flush=True)
    examples = training_samples(args.samples, args.seed, not args.synthetic_only)
    data, width, remap, vocab = encode(examples, args.device)
    batches = pack(data, width, remap, args.batch_size)
    del data
    model = CRF(len(vocab)).to(args.device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.08, weight_decay=0.012)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, args.epochs, eta_min=0.005)
    for epoch in range(args.epochs):
        rng.shuffle(batches)
        total = torch.zeros((), device=args.device)
        for x, y in batches:
            optimizer.zero_grad(set_to_none=True)
            loss = model(x, y)
            loss.backward()
            optimizer.step()
            total += loss.detach() * len(x)
        schedule.step()
        print(f"epoch {epoch + 1:2}: mean NLL {total.item() / args.samples:.4f}", flush=True)
    model.export(args.output, vocab)


if __name__ == "__main__":
    main()
