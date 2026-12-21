"""A toy embedding model for the Data Engineering Workbook, Level 7.

Not a real model. It turns text into a short list of numbers with a few lines
of plain Python, so the workbook can show embeddings in the browser without
downloading a model. Same text in, same numbers out, every time.

How it works:
1. Lower-case the text and split it into words.
2. Drop very common words ("the", "a", "is"...).
3. Map each word to a concept through a hand-written list of words that mean
   the same thing here ("refund", "reversal" and "money back" all become
   "refund"). A real embedding model learns this kind of closeness from
   billions of sentences; this list is our small stand-in for that.
4. Give each concept in that list its own position in a list of DIM numbers,
   and send any other word to one of the last SPARE positions by hashing it
   (so unrelated words sometimes share a position, as in feature hashing).
   Add 1 at each word's position, then scale the list to length 1 and round
   to 4 decimals.

Two "models" exist: toy-embed-1 and toy-embed-2. They put the concepts in a
different order and hash with a different salt, so their vectors live in
different spaces. Comparing a toy-embed-1
vector with a toy-embed-2 vector gives a number, but the number means nothing:
the same is true of real models.
"""

import hashlib
import math
import re

DIM = 48
SPARE = 18
MODELS = {"toy-embed-1": "salt-one", "toy-embed-2": "salt-two"}

STOP = set(
    """a an the and or but if of to in on at by for from with as is are was were be been
    being it its this that these those i you your we our us my me he she they them their
    do does did can could will would should may might must shall not no nor so than then
    there here what which who whom when where why how all any each some such only own same
    too very just also into out up down over under again once about after before between
    during until while am has have had having get gets got let lets per via""".split()
)

# Words that mean the same thing in these documents. Each line: concept, then
# the words that map to it. Multi-word phrases are joined with "_" first.
SYNONYMS = """
refund: refund refunds refunded reversal reversed reverse money_back returned return returns repaid
fail: fail fails failed failure failing stuck unsuccessful declined
transfer: transfer transfers payment payments pay paid send sent upi
card: card cards debit_card debit atm
lost: lost stolen missing theft misplaced
block: block blocked blocking freeze frozen stop
fee: fee fees charge charges charged cost costs price rent markup penalty
replace: replace replacement new_card reissue
abroad: abroad international foreign overseas travel travelling
deposit: deposit deposits fd fixed_deposit fixed_deposits
early: early before premature break breaking close closing withdraw withdrawal
interest: interest rate rates
tax: tax taxes tds
renew: renew renews renewal mature matures maturity
kyc: kyc know_your_customer identity verify verification details
document: document documents proof passport licence license voter pan aadhaar
update: update updated updating refresh confirm
risk: risk low_risk high_risk medium_risk
locker: locker lockers safe_deposit vault
nominee: nominee nominees nomination family heir
complaint: complaint complaints grievance grievances problem issue unhappy dissatisfied satisfied
escalate: escalate ombudsman nodal_officer principal_nodal_officer appeal
time: day days working_day working_days hours hour week weeks month months year years time long
limit: limit limits maximum cap daily_limit
compensation: compensation compensate extra penalty_interest
app: app online mobile settings help helpline phone call
account: account accounts balance savings
branch: branch branches visit
payee: payee payees beneficiary shop merchant person
often: often every frequency regularly
""".strip()

PHRASES = [
    ("money back", "money_back"),
    ("debit card", "debit_card"),
    ("new card", "new_card"),
    ("fixed deposits", "fixed_deposits"),
    ("fixed deposit", "fixed_deposit"),
    ("know your customer", "know_your_customer"),
    ("low risk", "low_risk"),
    ("high risk", "high_risk"),
    ("medium risk", "medium_risk"),
    ("safe deposit", "safe_deposit"),
    ("principal nodal officer", "principal_nodal_officer"),
    ("nodal officer", "nodal_officer"),
    ("working days", "working_days"),
    ("working day", "working_day"),
    ("daily limit", "daily_limit"),
]

CONCEPT = {}
for _line in SYNONYMS.splitlines():
    _concept, _words = _line.split(":")
    for _w in _words.split():
        CONCEPT[_w] = _concept.strip()


def words(text):
    """The words the model reads, after phrases are joined and stop words dropped."""
    t = text.lower().replace("-", " ")
    for phrase, joined in PHRASES:
        t = t.replace(phrase, joined)
    return [w for w in re.findall(r"[a-z0-9_]+", t) if w not in STOP]


def concepts(text):
    """Each word's concept: its synonym group, or the word itself."""
    return [CONCEPT.get(w, w) for w in words(text)]


def _positions(model):
    """Where each known concept sits in this model's vectors."""
    salt = MODELS[model]
    known = sorted(set(CONCEPT.values()), key=lambda c: hashlib.sha256(f"{salt}:{c}".encode()).hexdigest())
    return {c: i for i, c in enumerate(known)}


def embed(text, model="toy-embed-1"):
    """Return the vector for one text: a list of DIM floats with length 1."""
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}; known: {sorted(MODELS)}")
    salt = MODELS[model]
    pos = _positions(model)
    v = [0.0] * DIM
    for c in concepts(text):
        if c in pos:
            v[pos[c]] += 1.0
        else:
            h = hashlib.sha256(f"{salt}:{c}".encode()).digest()
            v[DIM - SPARE + int.from_bytes(h[:4], "big") % SPARE] += 1.0
    norm = math.sqrt(sum(x * x for x in v))
    if norm == 0:
        return v
    return [round(x / norm, 4) for x in v]


def cosine(a, b):
    """Cosine similarity of two vectors of the same length."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
