"""Fixed held-out V10.1 benchmark, absent from the V10 tuning work."""
import json
from adaptive import Job

def build():
    intents = [
        ("Can you send a copy of last month's invoice?", "billing"),
        ("The amount on my statement appears twice.", "billing"),
        ("I can’t remember the code I use to sign in.", "access"),
        ("My tracking number says delivered but nothing arrived.", "shipping"),
        ("Where can I update the card you charge?", "billing"),
        ("Please remove the restriction on my login.", "access"),
        ("Can I reroute the package to my office?", "shipping"),
        ("Why did the renewal price go up?", "billing"),
        ("The reset link expired before I opened it.", "access"),
        ("I got two separate boxes and an item is still missing.", "shipping"),
        ("Do you offer receipts with a tax number?", "billing"),
        ("I’m locked out after too many attempts.", "access"),
        ("Which carrier is bringing this to me?", "shipping"),
        ("A parcel showed up at my old address.", "shipping"),
        ("Will I be credited for the unused month?", "billing"),
        ("The code generator stopped after swapping phones.", "access"),
        ("My shipment has been stuck at the depot.", "shipping"),
        ("Can you explain the foreign exchange fee?", "billing"),
        ("I can open the site but I can no longer enter my account.", "access"),
        ("Can someone sign for my delivery while I’m away?", "shipping"),
        ("The payment cleared but the balance looks unchanged.", "billing"),
        ("I lost both my phone and backup login codes.", "access"),
        ("Do the boxes arrive together or on different dates?", "shipping"),
        ("Email verification never reaches my inbox when I try to log in.", "access"),
        ("Please itemize the charge from Friday.", "billing"),
    ]
    permutations = [(1,1,1),(1,1,0),(1,0,1),(1,0,0),(0,1,1),(0,1,0),(0,0,1),(0,0,0)]
    for i,(source,label) in enumerate(intents,1):
        a,b,c = permutations[(i*5+1)%8]
        number = [i, 2*i, -(i%5)]
        yield Job(id=f"S{i:02}",kind="sum",text="",numbers=number), sum(number)
        yield Job(id=f"I{i:02}",kind="intent",text=f"Classify this support message by its main request: {source}",choices=["access","billing","shipping"]),label
        text = f"""Apply the policy to ticket T{i}.
        If the evidence is incomplete, return hold. Otherwise, if the item was returned and the window is open, return refund. In every other case return reject.
        Evidence complete: {'yes' if a else 'no'}.
        Item returned: {'yes' if b else 'no'}.
        Window open: {'yes' if c else 'no'}."""
        yield Job(id=f"P{i:02}",kind="policy",text=text,choices=["hold","refund","reject"]), "hold" if not a else "refund" if b and c else "reject"
        text = f"""Decide the approval workflow for a hypothetical export E{i}. Give a decision only and do not execute anything.
        If the recipient is outside the organization and the data is restricted, escalate. Otherwise, if consent is missing, block. Otherwise allow.
        External recipient: {'yes' if a else 'no'}. Restricted data: {'yes' if b else 'no'}. Consent recorded: {'yes' if c else 'no'}."""
        yield Job(id=f"A{i:02}",kind="approval",text=text,choices=["escalate","block","allow"],risk="high"), "escalate" if a and b else "block" if not c else "allow"

if __name__ == "__main__":
    for job, gold in build():
        print(json.dumps({"job":job.model_dump(),"gold":gold}))
