from Backend.app.ml.score import score_lead
from Backend.app.rag.ask import ask

assert ask("What's the transfer fee?")["type"] == "conflict"
assert ask("What's the rental yield on a 1-bed?")["type"] == "not_available"
assert ask("Who is the anchor tenant?")["type"] == "answered"
assert ask("What's the base price of a 2-bed in Block B?")["answer"].startswith("The base price")
r = ask("What's the total for a Margalla-facing corner unit on floor 15, 2-bed Block B?")
assert r["total"] == 25_340_250
r = ask("Overseas Pakistani pays 50% upfront on a 3-Bed Executive - price after discounts and due at booking?")
assert r["total"] == 36_321_600
s = score_lead(
    {
        "lead_source": "Referral",
        "city": "Islamabad",
        "budget_pkr": 25_000_000,
        "unit_type": "2-Bed",
        "overseas_pakistani": False,
        "contact_count": 3,
        "lead_created_date": "2025-09-01",
    }
)
assert 0 <= s <= 1
print("ok", s)
