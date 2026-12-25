"""Pinned, hand-audited evidence selection for the Northwind ablation."""

from .index import snapshot

OPENING = "qst_0346"
OPENING_QUESTION = "After the Northwind latency spike, what metric wording ended up approved for the public case study and what exactly can Sales share privately without triggering new legal approval?"
CONTROLLED_IDS = [
    "dsid_0c504258cd0c432d898e6711fb90eaf6.2.580318e15f98",
    "dsid_5cd60d30f77441c082187f1a47547637.2.e9b035690c1d",
    "dsid_6a29c54058c041cf8db781f195e6b1cc.5.acb752306508",
    "dsid_6a29c54058c041cf8db781f195e6b1cc.4.014624585393",
]
PRIVATE_APPROVAL = CONTROLLED_IDS[-1]


def controlled_evidence():
    by_id = {r["id"]: r for r in snapshot()}
    full = [by_id[i] for i in CONTROLLED_IDS]
    reduced = [r for r in full if r["id"] != PRIVATE_APPROVAL]
    assert "1:1 sales enablement sharing of the PDF/URL" in full[-1]["text"]
    assert all("1:1" not in r["text"] for r in reduced)
    return full, reduced
