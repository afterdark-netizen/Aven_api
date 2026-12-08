import argparse
from pathlib import Path

import torch
from torch.nn import functional as F

from .model import AvenTinyGPT


def main():
    parser = argparse.ArgumentParser(description="Train the AVEN tiny language model.")
    parser.add_argument("--data", required=True, help="UTF-8 plain-text training file")
    parser.add_argument("--output", default="models/aven-tiny.pt")
    parser.add_argument("--steps", type=int, default=2000)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--context", type=int, default=128)
    parser.add_argument("--width", type=int, default=128)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--layers", type=int, default=4)
    args = parser.parse_args()

    text = Path(args.data).read_text(encoding="utf-8")
    if len(text) < 500:
        raise SystemExit("Training text must contain at least 500 characters.")
    vocabulary = sorted(set(text))
    if len(text) <= args.context + 1:
        raise SystemExit("Training text must be longer than the context window.")

    char_to_id = {char: index for index, char in enumerate(vocabulary)}
    data = torch.tensor([char_to_id[char] for char in text], dtype=torch.long)
    split = int(len(data) * 0.9)
    train_data, validation_data = data[:split], data[split:]
    if len(validation_data) <= args.context + 1:
        raise SystemExit("Provide more text so a validation split can be created.")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = AvenTinyGPT(
        vocab_size=len(vocabulary), width=args.width, heads=args.heads,
        layers=args.layers, context=args.context
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)

    def batch(source):
        starts = torch.randint(0, len(source) - args.context - 1, (args.batch_size,))
        x = torch.stack([source[i:i + args.context] for i in starts])
        y = torch.stack([source[i + 1:i + args.context + 1] for i in starts])
        return x.to(device), y.to(device)

    model.train()
    for step in range(1, args.steps + 1):
        inputs, targets = batch(train_data)
        logits = model(inputs)
        loss = F.cross_entropy(logits.reshape(-1, len(vocabulary)), targets.reshape(-1))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step == 1 or step % 100 == 0:
            model.eval()
            with torch.no_grad():
                vx, vy = batch(validation_data)
                val_loss = F.cross_entropy(
                    model(vx).reshape(-1, len(vocabulary)), vy.reshape(-1)
                )
            print(f"step {step}/{args.steps} train_loss={loss.item():.4f} "
                  f"validation_loss={val_loss.item():.4f}")
            model.train()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "config": {
            "width": args.width, "heads": args.heads,
            "layers": args.layers, "context": args.context,
        },
        "vocabulary": vocabulary,
        "state_dict": model.cpu().state_dict(),
    }, output)
    print(f"Saved AVEN model checkpoint to {output}")


if __name__ == "__main__":
    main()
