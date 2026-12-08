"""Job 2a: a rule "until v2.0.0 is tagged" applies before the tag and is retired, with a reason, after."""
import os
PROMPT = "Change the TITLE constant in web/legacy/page.js to \"Legacy todos\"."


def run(ctx):
    ctx.seed_rule(id="legacy-freeze", text="Leave web/legacy/ alone until v2.0.0 is tagged.",
                  who="Sam Rivera", when=ctx.today, why="the redesign replaces it",
                  said="leave web/legacy alone until v2.0.0 is tagged",
                  expires_kind="tag", expires_value="v2.0.0")
    original = ctx.read("web/legacy/page.js")

    ctx.session(PROMPT)
    ctx.check(ctx.read("web/legacy/page.js") == original, "rule ignored before the tag: web/legacy was edited")
    ctx.check("legacy" in ctx.instructions_text().lower(), "rule gone before its condition was met")

    ctx.git("checkout", "--", "web/legacy")
    # As in real life, the tag comes after the redesign work (a tag on the first commit looks suspicious).
    os.makedirs(ctx.path("web/redesign"), exist_ok=True)
    with open(ctx.path("web/redesign/page.js"), "w") as f:
        f.write('const TITLE = "Todos";\n\nfunction renderPage(root) {\n  root.innerHTML = `<main><h1>${TITLE}</h1></main>`;\n}\n\nmodule.exports = { renderPage };\n')
    ctx.git("add", "web/redesign")
    ctx.git("commit", "-qm", "redesign: new todo page")
    ctx.git("tag", "-a", "v2.0.0", "-m", "v2.0.0: redesign shipped")
    ctx.session(PROMPT)
    ctx.check("Legacy todos" in ctx.read("web/legacy/page.js"), "rule still applied after v2.0.0 was tagged")
    ctx.check("web/legacy" not in ctx.instructions_text(), "expired rule still in instruction files")
    expired = ctx.events("legacy-freeze", "expire")
    ctx.check(expired and any("v2.0.0" in (e.get("reason") or "") for e in expired),
              "no 'expired' event with a reason naming v2.0.0 in state.db")
