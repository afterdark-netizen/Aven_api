import torch
from torch import nn


class CausalSelfAttention(nn.Module):
    def __init__(self, width: int, heads: int, context: int):
        super().__init__()
        if width % heads:
            raise ValueError("width must be divisible by heads")
        self.heads = heads
        self.head_width = width // heads
        self.qkv = nn.Linear(width, width * 3)
        self.output = nn.Linear(width, width)
        self.register_buffer("mask", torch.tril(torch.ones(context, context)))

    def forward(self, x):
        batch, length, width = x.shape
        q, k, v = self.qkv(x).chunk(3, dim=-1)
        def split(t):
            return t.view(batch, length, self.heads, self.head_width).transpose(1, 2)
        q, k, v = split(q), split(k), split(v)
        scores = (q @ k.transpose(-2, -1)) / (self.head_width ** 0.5)
        scores = scores.masked_fill(self.mask[:length, :length] == 0, float("-inf"))
        weights = torch.softmax(scores, dim=-1)
        attended = weights @ v
        attended = attended.transpose(1, 2).contiguous().view(batch, length, width)
        return self.output(attended)


class TransformerBlock(nn.Module):
    def __init__(self, width: int, heads: int, context: int):
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attention = CausalSelfAttention(width, heads, context)
        self.norm2 = nn.LayerNorm(width)
        self.feed_forward = nn.Sequential(
            nn.Linear(width, width * 4),
            nn.GELU(),
            nn.Linear(width * 4, width),
        )

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        return x + self.feed_forward(self.norm2(x))


class AvenTinyGPT(nn.Module):
    """A small character-level GPT-style model created for AVEN research."""

    def __init__(self, vocab_size: int, width: int = 128, heads: int = 4,
                 layers: int = 4, context: int = 128):
        super().__init__()
        self.context = context
        self.token_embedding = nn.Embedding(vocab_size, width)
        self.position_embedding = nn.Embedding(context, width)
        self.blocks = nn.Sequential(
            *[TransformerBlock(width, heads, context) for _ in range(layers)]
        )
        self.final_norm = nn.LayerNorm(width)
        self.language_head = nn.Linear(width, vocab_size, bias=False)
        self.language_head.weight = self.token_embedding.weight

    def forward(self, token_ids):
        _, length = token_ids.shape
        positions = torch.arange(length, device=token_ids.device)
        x = self.token_embedding(token_ids) + self.position_embedding(positions)
        x = self.blocks(x)
        return self.language_head(self.final_norm(x))

    @torch.no_grad()
    def generate(self, token_ids, max_new_tokens: int = 160,
                 temperature: float = 0.8):
        self.eval()
        for _ in range(max_new_tokens):
            context_ids = token_ids[:, -self.context:]
            logits = self(context_ids)[:, -1, :] / max(temperature, 0.05)
            probabilities = torch.softmax(logits, dim=-1)
            next_id = torch.multinomial(probabilities, num_samples=1)
            token_ids = torch.cat((token_ids, next_id), dim=1)
        return token_ids
