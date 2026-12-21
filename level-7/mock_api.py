"""A mock embedding API for the Data Engineering Workbook, Level 7 (session 7.3).

It behaves like a paid embedding service, without the network or the bill:
you send a list of texts, it sends back one vector per text, it counts
tokens, and when it's busy it says no. Everything is deterministic: the same
calls get the same answers, so a check can test your code.

Time is simulated. api.sleep(seconds) moves the API's clock forward instead
of waiting, so backing off for 30 seconds takes no time at all.

    api = MockEmbeddingAPI()                 # "calm": never refuses
    api = MockEmbeddingAPI(scenario="busy")  # planted 429s and a 500
    reply = api.embed(["first text", "second text"])
    reply["data"][0]["embedding"]            # the first text's vector
    reply["usage"]["input_tokens"]           # what this call billed

The limits, as a real provider would publish them:
- at most MAX_TEXTS texts in one call, and at most MAX_TOKENS tokens in one call;
- tokens are counted as one per 4 characters, rounded up, for each text
  (a rule of thumb for English; real tokenizers count differently);
- a 429 reply carries retry_after: wait at least that long before trying
  again, or you'll get another 429.

Vectors come from toy_embed.py, the workbook's toy model, so a vector from
this API equals toy_embed.embed(text, model) for the same text and model.
"""

import math

from toy_embed import MODELS, embed

MAX_TEXTS = 8
MAX_TOKENS = 1000


class APIError(Exception):
    """Any refusal from the API. .status is the HTTP status code it stands for."""

    status = 0


class BadRequest(APIError):
    status = 400


class RateLimited(APIError):
    status = 429

    def __init__(self, retry_after):
        super().__init__(f"429 Too Many Requests: retry after {retry_after} seconds")
        self.retry_after = retry_after


class ServerError(APIError):
    status = 500

    def __init__(self):
        super().__init__("500 Internal Server Error: try again later")


class RunKilled(Exception):
    """Not the API's fault: your own process was stopped halfway (a crash, a
    laptop lid closing, a scheduler timing out)."""


def count_tokens(text):
    return math.ceil(len(text) / 4)


class MockEmbeddingAPI:
    def __init__(self, model="toy-embed-1", scenario="calm", die_after_calls=None):
        if model not in MODELS:
            raise BadRequest(f"400 Bad Request: unknown model {model!r}")
        if scenario not in ("calm", "busy"):
            raise ValueError('scenario is "calm" or "busy"')
        self.model = model
        self.scenario = scenario
        self.die_after_calls = die_after_calls
        self.clock = 0.0          # simulated seconds since the run started
        self.calls = 0            # every attempt, refused or not
        self.billed_tokens = 0    # tokens in calls that succeeded
        self.log = []             # one dict per attempt
        self._blocked_until = 0.0

    def sleep(self, seconds):
        """Wait, in simulated time."""
        if seconds < 0:
            raise ValueError("can't sleep for a negative time")
        self.clock += seconds

    def _record(self, n_texts, tokens, status):
        self.log.append({"call": self.calls, "at": round(self.clock, 3), "texts": n_texts, "tokens": tokens, "status": status})

    def embed(self, texts):
        """Embed a list of texts. Returns {"model", "data": [{"index", "embedding"}], "usage": {"input_tokens"}}."""
        if self.die_after_calls is not None and self.calls >= self.die_after_calls:
            raise RunKilled(f"your run was stopped after {self.calls} calls")
        self.calls += 1
        if isinstance(texts, str):
            texts = [texts]
        tokens = sum(count_tokens(t) for t in texts)
        if not texts:
            self._record(0, 0, 400)
            raise BadRequest("400 Bad Request: send at least one text")
        if len(texts) > MAX_TEXTS:
            self._record(len(texts), tokens, 400)
            raise BadRequest(f"400 Bad Request: {len(texts)} texts in one call; the limit is {MAX_TEXTS}")
        if tokens > MAX_TOKENS:
            self._record(len(texts), tokens, 400)
            raise BadRequest(f"400 Bad Request: {tokens} tokens in one call; the limit is {MAX_TOKENS}")
        if self.clock < self._blocked_until:
            wait = round(self._blocked_until - self.clock, 3)
            self._record(len(texts), tokens, 429)
            raise RateLimited(retry_after=wait)
        if self.scenario == "busy":
            # Planted trouble, the same every run: calls 2 and 3 are rate
            # limited, call 5 hits a server error.
            if self.calls in (2, 3):
                wait = 2.0 * (self.calls - 1)
                self._blocked_until = self.clock + wait
                self._record(len(texts), tokens, 429)
                raise RateLimited(retry_after=wait)
            if self.calls == 5:
                self._record(len(texts), tokens, 500)
                raise ServerError()
        self.clock += 0.2 + tokens / 5000
        self.billed_tokens += tokens
        self._record(len(texts), tokens, 200)
        return {
            "model": self.model,
            "data": [{"index": i, "embedding": embed(t, self.model)} for i, t in enumerate(texts)],
            "usage": {"input_tokens": tokens},
        }
