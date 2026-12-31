#!/usr/bin/env python3
"""Build the day board with a fictional person's data, for looking at and testing.

  python3 tests/board/preview.py                 -> .dev/board/demo.html
  python3 tests/board/preview.py --empty         -> a brand-new workspace
  python3 tests/board/preview.py --out FILE [--test]

The data goes through the real helper in a throwaway workspace, so the page is
always tested against what TARS writes. ``claude.use("db")`` is replaced by a
small in-memory copy. Every name, company and message is invented.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "mcp" / "tars-vault" / "src"))
TODAY = date.today()


def on(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


def ago(hours: float) -> str:
    return (datetime.now().astimezone() - timedelta(hours=hours)).isoformat()


def note(vault: Path, rel: str, fm: dict, body: str = "") -> None:
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + "\n".join(f"{k}: {json.dumps(v)}" for k, v in fm.items()) + "\n---\n" + body, encoding="utf-8")


def build(empty: bool = False) -> dict:
    """The page's documents for Mara Lindqvist, who runs a fictional bicycle maker's product team."""
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["TARS_INSTALL_POINTER"] = str(Path(tmp) / "pointer.json")
        os.environ["TARS_DISABLE_TELEMETRY"] = "1"
        from tars_vault.tools.board import DOCS, OUT_REL, board
        from tars_vault.tools.proposals import proposals
        from tars_vault.tools.scaffold_workspace import scaffold_workspace

        vault = Path(tmp) / "ws"
        scaffold_workspace(vault=str(vault), user_name="Mara Lindqvist", obsidian=False)

        def call(tool, **args) -> dict:
            r = tool(vault=str(vault), **args)
            assert r["status"] == "ok", r
            return r

        if not empty:
            fill(vault, lambda **a: call(board, **a), lambda **a: call(proposals, **a))
        call(board, action="build")
        docs = {f"board/{n}": json.loads((vault / OUT_REL / f"{n}.json").read_text()) for n in DOCS}
    if not empty:
        docs["board/meta"]["stage"] = {"calendar": True, "mail": True, "schedule": True, "areas": True}
        docs["board/meta"]["setup"] = {"next": None, "tools": [{"label": "Notes", "status": "missing", "evidence": "", "say": ""}]}
        docs["prefs/tour"] = {"seen": True}
        docs["prefs/seen"] = {"from": ago(30), "at": ago(26), "items": {}}
    return docs


def fill(vault: Path, board, proposals) -> None:
    for name, summary, owned in (("Autumn catalogue", "Every model page live before the trade fair.", "owned"),
                                 ("Dealer portal", "Dealers order without calling us.", "owned"),
                                 ("Battery supplier change", "A second supplier signed and tested.", "delegated")):
        note(vault, f"memory/focus-areas/{name}.md", {
            "tags": ["tars/focus-area"], "tars-summary": summary, "tars-ownership": owned, "tars-status": "active",
            "tars-owner": "Mara Lindqvist" if owned == "owned" else "Tomas Reyes", "tars-due": on(38),
            "tars-created": on(-40), "tars-modified": on(-2)})

    def task(title, person, due, link, area="", **extra):
        return {"kind": "task", "title": title, "person": person, "due": due, "source": "email", "source_link": link,
                "evidence": f"Could you {title[0].lower() + title[1:]}?", "yours": True, "involves": [], "area": area, **extra}

    ids = proposals(action="stage", items=[
        task("Send Ines the dealer price list", "Ines Duarte", on(-2), "https://mail.example.com/1", "Dealer portal"),
        task("Review the brake recall note", "Oskar Blom", on(0), "https://mail.example.com/2"),
        task("Write the opening page of the catalogue", "Priya Raman", on(9), "https://mail.example.com/3", "Autumn catalogue"),
        task("Share the portal test results", "Ines Duarte", on(4), "https://mail.example.com/4", "Dealer portal"),
        task("Look into a cargo-bike trailer", "", "", "https://mail.example.com/5"),
        task("Send the battery test report", "Tomas Reyes", on(3), "https://mail.example.com/6", "Battery supplier change",
             yours=False, owed_by="them"),
        task("Confirm the photographer", "Priya Raman", on(-1), "https://mail.example.com/7", "Autumn catalogue",
             yours=False, owed_by="them"),
        task("Approve the fair booth deposit", "Oskar Blom", on(5), "https://mail.example.com/8", involves=["money"]),
        {"kind": "discussion", "title": "Whether the dealer portal needs its own support line", "person": "Ines Duarte"},
        {"kind": "discussion", "title": "Who covers the workshop in January", "person": "Tomas Reyes"},
        {"kind": "question", "title": "Is Tomas now the owner of supplier contracts?", "context": "Two mails this week copy Tomas in your place.",
         "source": "email", "on_answer": "Update Tomas's note", "options": ["Yes", "Only batteries", "No"], "recommended": "Only batteries"},
        {"kind": "question", "title": "Is the trade fair still in March?", "context": "The booth form says **April**. Possible asks: (1) Ines to confirm the date with the organiser, (2) Tomas to move the `booth_plan` file, and (3) Mara to tell the dealers about the change.",
         "source": "email", "on_answer": "Fix the date in the catalogue plan", "options": ["March", "April"]},
    ])["staged"]
    board(action="prepare", day={
        "date": on(0), "title": "One clash, then a clear afternoon.", "sub": "Five meetings. Ines has waited since Monday.",
        "sources": [{"name": "Calendar", "state": "ok", "note": "all of today"}, {"name": "Mail", "state": "ok", "note": "to 7:10 am"},
                    {"name": "Chat", "state": "partial", "note": "one channel could not be read"}],
        "events": [{"start": "9:00", "end": "9:30", "title": "Stand-up"},
                   {"start": "11:00", "end": "12:00", "title": "Portal demo", "item": "clash", "clash": True},
                   {"start": "11:00", "end": "11:45", "title": "Supplier call", "item": "clash", "clash": True},
                   {"start": "14:00", "end": "14:30", "title": "1:1 Ines", "item": "one-ines"},
                   {"start": "23:15", "end": "23:55", "title": "Night ride", "item": "ride"}],
        "moved": [{"title": "The portal passed its first test", "line": "Eleven dealers ordered without help.", "item": ids[3]},
                  {"title": "The recall is smaller than feared", "line": "Oskar counts 140 brakes, not 900.", "item": ids[1]},
                  {"title": "Tomas found a second supplier", "line": "Samples arrive next week."}],
        "ahead": [{"date": on(9), "title": "Catalogue to the printer", "line": "The opening page is still yours.", "item": ids[2]},
                  {"date": on(21), "title": "Trade fair booth due", "line": "Oskar holds the form."}]},
        items=[
            {"key": "clash", "kind": "clash", "title": "Portal demo and the supplier call are both at 11", "section": "first",
             "sub": "Tomas can take the supplier call", "why": "Today at 11", "body": ["You are the only one who can approve the portal. The supplier call is a follow-up that Tomas leads."],
             "options": [{"label": "Go to the demo, ask Tomas to lead the call", "note": "TARS drafts the note to Tomas", "suggested": True},
                         {"label": "Go to the supplier call", "note": "The demo moves to tomorrow"}], "people": ["Tomas Reyes"]},
            {"ref": ids[0], "kind": "reply", "title": "Ines needs the dealer price list", "section": "first", "sub": "Asked twice, the draft is ready",
             "body": ["Dealers start ordering on Monday. Two things are missing:\n- **Prices**: the final list, see [the sheet](https://example.com/sheet)\n- **Dates**: when the old list ends"],
             "draft": "Hi Ines,\n\nHere is the dealer price list. The two changes since spring are marked.\n\nMara", "draft_kind": "email"},
            {"ref": ids[2], "kind": "document", "title": "Opening page of the catalogue", "draft": "A bicycle is the shortest way to a longer day.", "draft_kind": "document"},
            {"key": "one-ines", "kind": "meeting", "title": "1:1 with Ines", "time": "14:00", "sub": "Two things to raise", "who": "Ines Duarte",
             "body": ["Ines runs the dealer portal."], "facts": [["Last time", "You agreed to decide on support by the end of the month."]]},
            {"key": "ride", "kind": "personal", "title": "Night ride with the club", "time": "23:15", "section": "later", "sub": "Lights are charged"}],
        people=[{"name": "Ines Duarte", "line": "1:1 today"}, {"name": "Tomas Reyes", "line": "1:1 Thursday"}, {"name": "Priya Raman", "line": "1:1 next week"},
                {"name": "Oskar Blom", "line": ""}],
        work={"suggested": [{"key": "recall", "name": "Brake recall", "line": "Nine days, four open items", "why": "Three people wait on you for it and it has its own deadline.",
                             "items": ["Review the recall note", "Count affected brakes"]}],
              "left_out": [{"title": "Cargo-bike trailer", "why": "One message, no date, nobody waiting."}],
              "sees": {"memory/focus-areas/Dealer portal.md": ["Eleven dealers have ordered in the test."]}},
        log=[{"source": "Mail", "line": "Read 31 messages, up to 7:10 am."}, {"source": "Chat", "line": "One channel could not be read."}])
    later(vault, board, proposals, ids)


def later(vault: Path, board, proposals, ids: list[str]) -> None:
    """The second day: what moved since, what TARS could not see, and what it learned."""
    from tars_vault.tools.board import STORE_REL

    note(vault, "memory/people/ines-duarte.md", {
        "title": "Ines Duarte", "tags": ["tars/person"], "tars-summary": "Runs the dealer portal; wants the short version first.",
        "tars-created": on(-90), "tars-modified": on(-12)})
    note(vault, "_system/working-agreement.md", {"title": "Working agreement", "tars-last-confirmed": on(-20)},
         "\n## Drafts\n\n- Keep replies to dealers under five sentences.\n- No meetings before nine.\n")
    board(action="build")
    store = vault / STORE_REL
    data = json.loads(store.read_text())
    for row in data["shown"].values():  # as if the owner saw all this two days ago
        row["new_at"] = ago(50)
    store.write_text(json.dumps(data))
    proposals(action="stage", items=[
        {"kind": "question", "gap": "meeting_no_notes", "subject": "stand-up", "title": "Did the Tuesday stand-up change anything?",
         "context": "It was on your calendar and left no notes.", "assume": "nothing came of it", "source": "calendar", "on_answer": "Save it to the journal"},
        {"kind": "confirm", "title": "When does Priya deliver the photos?", "source": "email", "on_answer": "Update the plan",
         "old": "The photos arrive on the 4th", "new": "The photos arrive on the 11th", "old_source": "Your notes", "new_source": "Priya's mail",
         "old_at": on(-9), "new_at": on(-1)}])
    proposals(action="insights", items=[
        {"title": "Two dealers ask for the same thing", "next": "Raise trailer hitches with Ines today", "subject": "hitches",
         "evidence": [{"text": "North Wheel asked for hitches", "source": "Mail", "at": on(-3), "link": "https://mail.example.com/20"},
                      {"text": "Harbour Bikes asked too", "source": "Chat", "at": on(-1)}]}])
    board(action="prepare", items=[
        {"key": "one-ines", "kind": "meeting", "title": "1:1 with Ines", "time": "14:00", "sub": "Two things to raise", "who": "Ines Duarte",
         "purpose": "Settle who answers dealers after launch", "last_agreed": "You decide on support by the end of the month.",
         "talk": ["Trailer hitches", "Who writes the dealer letter"], "moved_from": "15:30", "body": ["Ines runs the dealer portal."]},
        {"ref": ids[3], "title": "Share the portal test results", "due": on(2), "change": "Ines needs them for the dealer call", "evidence": ["m40"]},
        {"ref": ids[5], "title": "Send the battery test report", "blocks": "the supplier contract", "next_check": on(2)},
        {"key": "samples", "kind": "reply", "title": "Tell Oskar when the samples arrive", "who": "Oskar Blom", "due": on(3), "section": "first",
         "why": "Oskar asked an hour ago", "body": ["Oskar plans the test bench around them."]}],
        people=[{"name": "Ines Duarte", "line": "1:1 today", "next": on(7)}, {"name": "Tomas Reyes", "line": "1:1 Thursday"},
                {"name": "Priya Raman", "line": "1:1 next week"}, {"name": "Oskar Blom", "line": ""}],
        work={"plan": {"memory/focus-areas/Dealer portal.md": {
            "next": [{"text": "Open to all dealers", "date": on(12), "from": "you"}],
            "blockers": [{"text": "No owner for support calls", "from": "tars"}],
            "decisions": [{"text": "Launch without phone orders", "date": on(-15), "from": "tasks"}]}}})
    board(action="result", kind="meeting", title="Supplier call, first round", line="Two suppliers left. Samples arrive next week.", person="Tomas Reyes")
    board(action="result", kind="answer", title="What did we promise dealers about returns?", line="Thirty days, in the spring letter.", person="Ines Duarte")
    for name, state in (("Calendar", "ok"), ("Mail", "ok"), ("Chat", "partial")):
        data = json.loads(store.read_text())
        data["sources"][name] = {"state": state, "tried_at": ago(1), "ok_at": ago(1 if state == "ok" else 27),
                                 "note": "" if state == "ok" else "one channel could not be read"}
        store.write_text(json.dumps(data))


FAKE = r"""<script>
window.claude = (() => {
  const store = new Map(Object.entries(__DOCS__)), subs = [], calls = [];
  const snap = p => ({ id: p.split('/')[1], exists: store.has(p), data: () => store.get(p), metadata: { fromCache: false, hasPendingWrites: false } });
  const many = c => { const docs = [...store.keys()].filter(k => k.startsWith(c + '/')).map(snap); return { docs, size: docs.length, metadata: { fromCache: false } }; };
  const fire = p => subs.forEach(s => (s.p === p ? s.f(snap(p)) : s.p === p.split('/')[0] && s.f(many(s.p))));
  const put = (p, d) => { if (window.boardOffline) throw Error('offline'); d ? store.set(p, structuredClone(d)) : store.delete(p); fire(p); };
  const db = { doc: p => ({ get: async () => snap(p), set: async d => put(p, d), delete: async () => put(p), onSnapshot: f => { subs.push({ p, f }); setTimeout(() => f(snap(p))); } }),
    collection: c => ({ onSnapshot: f => { subs.push({ p: c, f }); setTimeout(() => f(many(c))); } }) };
  const mcp = { callTool: async (server, tool, input) => { calls.push({ server, tool, input }); if (window.boardNoTrigger) throw Error('refused'); return {}; } };
  return { use: async n => n === 'db' ? (window.boardNoDb ? null : db) : n === 'mcp' ? mcp : null, test: { store, put, calls } };
})();
</script>"""


def render(docs: dict, test: bool = False, extra: str = "") -> str:
    page = (REPO / "templates" / "board" / "index.html").read_text(encoding="utf-8")
    data = json.dumps(docs).replace("</", "<\\/")
    page = page.replace("</head>", extra + FAKE.replace("__DOCS__", data) + "</head>")
    if test:
        js = (REPO / "tests" / "board" / "interactions.js").read_text(encoding="utf-8")
        page = page.replace("</body>", f"<script>{js}</script></body>")
    return page


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--empty", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out", default=str(REPO / ".dev" / "board" / "demo.html"))
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(build(a.empty), a.test), encoding="utf-8")
    print(out)
