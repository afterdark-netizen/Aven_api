# AVEN Tiny Model

This package contains AVEN's first original model architecture: a small,
character-level, decoder-only Transformer (GPT-style) implemented with PyTorch.

It is a research prototype, not a production-grade assistant. A small dataset
will produce weak, often incoherent text. It does not have factual knowledge,
reasoning ability, safety training, or a chat-quality guarantee.

## Train from your own text

1. Prepare a UTF-8 plain-text file containing material you have permission to use.
2. Aim for substantially more than the 500-character minimum. Larger and cleaner
   datasets are important for useful results.
3. Install the optional model dependencies:

   `pip install -r requirements-model.txt`

4. From the repository root, run:

   `python -m aven_engine.train --data data/your_training_text.txt --steps 2000`

The checkpoint is written to `models/aven-tiny.pt`. Do not commit private,
personal, copyrighted, or confidential training data or model checkpoints.

## API integration

Set `AVEN_MODEL_PATH` to the checkpoint path. The API will load it when the
chat route is first used. Without a trained checkpoint, chat returns a clear
503 response rather than pretending to generate an answer.

The model predicts one character at a time. It is intentionally small so the
architecture can be studied and improved before attempting larger models.
