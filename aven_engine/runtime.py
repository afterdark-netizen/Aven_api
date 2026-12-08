import os
from pathlib import Path

import torch

from .model import AvenTinyGPT


class AvenRuntime:
    def __init__(self, checkpoint_path: str | None = None):
        self.checkpoint_path = Path(
            checkpoint_path or os.getenv("AVEN_MODEL_PATH", "models/aven-tiny.pt")
        )
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.char_to_id = None
        self.id_to_char = None

    @property
    def ready(self) -> bool:
        return self.model is not None

    def load(self) -> bool:
        if not self.checkpoint_path.is_file():
            return False
        checkpoint = torch.load(
            self.checkpoint_path, map_location=self.device, weights_only=True
        )
        config = checkpoint["config"]
        vocabulary = checkpoint["vocabulary"]
        self.char_to_id = {char: index for index, char in enumerate(vocabulary)}
        self.id_to_char = {index: char for index, char in enumerate(vocabulary)}
        self.model = AvenTinyGPT(
            vocab_size=len(vocabulary),
            width=config["width"],
            heads=config["heads"],
            layers=config["layers"],
            context=config["context"],
        ).to(self.device)
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()
        return True

    @torch.inference_mode()
    def reply(self, prompt: str, max_new_tokens: int = 160) -> str:
        if not self.ready:
            raise RuntimeError("AVEN model has not been trained or loaded.")
        encoded = [self.char_to_id.get(char, 0) for char in prompt]
        if not encoded:
            encoded = [0]
        token_ids = torch.tensor([encoded], dtype=torch.long, device=self.device)
        generated = self.model.generate(token_ids, max_new_tokens=max_new_tokens)
        new_tokens = generated[0, len(encoded):].tolist()
        return "".join(self.id_to_char[token] for token in new_tokens).strip()
