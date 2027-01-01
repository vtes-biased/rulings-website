import contextlib
import importlib.metadata
import logging
import os
import secrets
import urllib.parse
from dataclasses import asdict

import aiofiles
import asgiref.sync
import click
import jinja2.exceptions
import krcg.loader
import markupsafe
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import api, archon, db, discord, proposal, repository, utils

logger = logging.getLogger()
version = importlib.metadata.version("vtes-rulings")
TESTING = bool(os.getenv("TESTING"))
#: Bound on the active-proposals alert — both the query and the rendered links are capped (#30).
ACTIVE_PROPOSALS_CAP = 15
PACKAGE_DIR = os.path.dirname(__file__)


# Single-worker in-memory index model: `app.state.rulings_index` is the live view of the
# rulings, mutated in place on approval (see api.approve_proposal). Running more than one worker
# would give each its own divergent index and racing repo checkouts, so the app MUST run with a
# single worker (enforced at the ASGI/systemd layer, see `mise run serve` and epic #2).
@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.cards_map = await asgiref.sync.SyncToAsync(krcg.loader.load_local)()
    async with aiofiles.tempfile.TemporaryDirectory() as repo_dir, db.POOL:
        logger.warning("Initializing database")
        await db.init()
        logger.warning("Using temporary repo: %s", repo_dir)
        app.state.rulings_repo = await repository.clone(repo_dir)
        app.state.rulings_index = await repository.load_base(
            app.state.rulings_repo, app.state.cards_map
        )
        yield


app = FastAPI(lifespan=lifespan, redirect_slashes=False)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", "FAKE_SECRET_DEBUG"),
    max_age=30 * 24 * 3600,
)
app.mount("/static", StaticFiles(directory=os.path.join(PACKAGE_DIR, "static")), name="static")
app.include_router(api.router, prefix="/api")

templates = Jinja2Templates(directory=os.path.join(PACKAGE_DIR, "templates"))


def external_link(name, url, anchor=None, class_=None, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    if anchor:
        url += "#" + anchor
    class_ = f"class={class_} " if class_ else ""
    return markupsafe.Markup(f'<a {class_}target="_blank" href="{url}">{name}</a>')


def symbol_replace(s: str, d: list):
    """Owns the escaping for the author-supplied chains it heads: `s` is author-supplied and what it
    returns is `| safe`. escape() is a no-op on Markup, so a caller that escaped already (ruling_body,
    card_text — which must inject its own markup first) hands one in rather than double-escaping."""
    esc = markupsafe.escape
    s = str(esc(s))
    # one entry per *occurrence* comes in, and replace() is global: a repeated symbol must be
    # deduped or the second pass rewrites the [pot] now sitting inside the injected data-marker
    for text, sub in {sub["text"]: sub for sub in d}.items():
        count = f'<span class="krcg-count">{esc(sub["count"])}</span>' if sub["count"] else ""
        s = s.replace(
            text,
            f'<span class="krcg-icon" contenteditable="false"'
            # three glyphs are markup themselves: "<" for mal, ">" for MAL, "&" for mar
            f' data-marker="{esc(text)}">{count}{esc(sub["symbol"])}</span>',
        )
    return s


def newlines(s: str):
    return s.replace("\n", "<br>")


def emphasis(s: str) -> markupsafe.Markup:
    """Markdown-like *italic*/**bold**. `s` is already escaped (as for card_span), no chip is
    injected yet — several ankha glyphs are punctuation ([red] is "*") and would pair up from
    inside a span — and references are already stripped, or `*text [LSJ 20040518]*` would
    emphasize here and not in the editor, which strips them first (tokenize, island/tokens.ts).
    Card markers do ride through, so the replace that follows still finds them."""

    def wrap(match):
        tag = "b" if len(match.group(1)) == 2 else "i"
        return f"<{tag}>{match.group(2)}</{tag}>"

    return markupsafe.Markup(utils.RE_EMPHASIS.sub(wrap, s))


def split_icon(s: str) -> tuple[str, str]:
    """Peel a leading [MERGED]-style icon off a line — it stays outside the bold, as on the card."""
    icon = utils.RE_ICON_LINE.match(s)
    return (icon.group(0), s[icon.end() :]) if icon else ("", s)


def bold_traits(s: str) -> markupsafe.Markup:
    """Traits usually tail the line, but not always (Pedro Cortez), so every sentence is tested."""
    esc = markupsafe.escape
    prefix, s = split_icon(s)
    return esc(prefix) + markupsafe.Markup(" ").join(
        markupsafe.Markup("<strong>%s</strong>") % p
        if utils.RE_CRYPT_TRAIT.fullmatch(p)
        else esc(p)
        for p in utils.RE_SENTENCES.split(s.strip())
    )


def card_span(card: dict, label: str, marker: str = "") -> str:
    """`label` is already escaped. See cardChip in island/tokens.ts for what the attributes are.
    `marker` is the ruling's `{Card}` token, which setupMarkerCopy puts back on the clipboard —
    card text has no such token (krcg writes `<Card>`), so its spans carry none and copy as text."""
    esc = markupsafe.escape
    attr = f' data-marker="{esc(marker)}"' if marker else ""
    return (
        f'<span class="krcg-card" data-name="{esc(card["name"])}"'
        f' data-uid="{esc(card["uid"])}"{attr}>{label}</span>'
    )


def card_replace(s: str, cards: list[dict]) -> str:
    """Swap each `<Card Name>` marker krcg leaves in card text for the span a ruling's {Card}
    token gets. Matched in escaped form, since the text is escaped before any markup goes in."""
    for card in cards:
        name = str(markupsafe.escape(card["printed_name"]))
        s = s.replace(f"&lt;{name}&gt;", card_span(card, name))
    return s


def card_text(
    s: str, types: list[str], symbols: list[dict], cards: list[dict]
) -> markupsafe.Markup:
    """The CSV carries no bold markup, but the printed card bolds by placement: on crypt cards the
    sect/title header and the trait sentences, on library cards the leading requirements paragraph.
    Inference runs on the raw text, so escaping is per-fragment here and symbol_replace — which owns
    it for the author-supplied chains — gets handed Markup and no-ops on it."""
    crypt = any(t.upper() in ("VAMPIRE", "IMBUED") for t in types)
    sections = s.split("\n")
    out = []
    for index, section in enumerate(sections):
        if crypt:
            head, sep, tail = section.partition(":")
            prefix, title = split_icon(head)
            # a header colon never sits inside a card marker: 132 names carry a colon, and
            # bolding up to it would cut the marker in half ("<Crusade: Chicago>")
            if sep and "<" not in head and utils.RE_CRYPT_HEADER.search(title):
                section = (
                    markupsafe.escape(prefix)
                    + markupsafe.Markup("<strong>%s:</strong> ") % title
                    + bold_traits(tail)
                )
            else:
                section = bold_traits(section)
        elif (
            section
            and index == 0
            and len(sections) > 1
            and not utils.RE_ICON_LINE.match(section)
            and not utils.RE_SHARED_SETUP.match(section)
        ):
            section = markupsafe.Markup("<strong>%s</strong>") % section
        else:
            section = markupsafe.escape(section)
        out.append(card_replace(symbol_replace(section, symbols), cards))
    return markupsafe.Markup("<br>".join(out))


def ruling_body(ruling: dict):
    """Resolve a ruling's text for read-mode SSR: glyphs, card spans, references stripped out.
    Text is proposal-authored, so escape it before injecting any markup — which means matching
    the markers in their escaped form too."""
    esc = markupsafe.escape
    s = esc(ruling["text"])
    for reference in ruling["references"]:  # before emphasis, see it for why
        s = s.replace(str(esc(reference["text"])), "")
    s = symbol_replace(emphasis(s), ruling["symbols"])
    for text, card in {c["text"]: c for c in ruling["cards"]}.items():  # dedupe, see symbol_replace
        s = s.replace(
            str(esc(text)),
            card_span(card, str(esc(card["printed_name"])), text),
        )
    return markupsafe.Markup(newlines(s.strip()))


templates.env.globals["version"] = version  # ty: ignore[invalid-assignment]  # jinja globals dict
templates.env.globals["external_link"] = external_link  # ty: ignore[invalid-assignment]
templates.env.globals["rulings_repo_url"] = repository.RULINGS_REPO_WEB  # ty: ignore[invalid-assignment]
templates.env.filters["symbolreplace"] = symbol_replace
templates.env.filters["cardtext"] = card_text
templates.env.filters["rulingbody"] = ruling_body


@app.exception_handler(404)
@app.exception_handler(jinja2.exceptions.TemplateNotFound)
async def page_not_found(request: Request, error):
    return templates.TemplateResponse(request, "404.html", status_code=404)


@app.exception_handler(ValueError)
@app.exception_handler(KeyError)
async def data_error(request: Request, error: Exception):
    logger.exception("%s: %s", error.__class__, error.args[:1], exc_info=error)
    return JSONResponse(error.args[:1], status_code=400)


def local_next(request: Request) -> str:
    """Site-local paths only — see auth.md. The sanitised value is what the callback reads back
    out of the session."""
    next = request.query_params.get("next", "/index.html")
    if not next.startswith("/") or next.startswith(("//", "/\\")):
        return "/index.html"
    return next


@app.get("/login")
async def login(request: Request):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    request.session["oauth"] = {"state": state, "verifier": verifier, "next": local_next(request)}
    return RedirectResponse(archon.authorization_url(state, verifier), status_code=302)


@app.get("/login/callback")
async def login_callback(request: Request):
    """Declared above the `/{page:path}` catch-all, which would otherwise swallow it."""
    pending = request.session.pop("oauth", None)
    code = request.query_params.get("code", "")
    if not pending or not code or request.query_params.get("state", "") != pending["state"]:
        # Also the path a denied consent takes: archon comes back with ?error=access_denied.
        return login_failed(request, "Login was cancelled or timed out, please try again.")
    try:
        tokens = await archon.exchange_code(code, pending["verifier"])
        info = await archon.userinfo(tokens["access_token"])
    except archon.Error:
        logger.exception("archon login failed")
        return login_failed(request, "Archon refused the login, please try again.")
    if not info.get("vekn_id"):
        return login_failed(
            request, "You need a VEKN ID to contribute — claim yours on archon, then log in again."
        )
    user = await db.login_user(
        info["sub"],
        info["vekn_id"],
        archon.is_approver(info.get("roles", [])),
        tokens["refresh_token"],
    )
    request.session["user_id"] = str(user.uid)
    return RedirectResponse(pending["next"], status_code=302)


def login_failed(request: Request, message: str) -> RedirectResponse:
    """Browser navigation, so the reason rides the session to the next page's alert."""
    request.session["alert"] = message
    return RedirectResponse("/index.html", status_code=302)


@app.post("/login")
async def login_testing(request: Request):
    """Session mint for the test suite — the real flow is GET /login through archon.

    No refresh token, so `get_current_user` never re-checks these rows against archon.
    """
    if not TESTING:
        raise HTTPException(404)
    params = await api.get_params(request)
    user = await db.login_user(
        params["username"], params["username"], bool(params.get("approver")), None
    )
    request.session["user_id"] = str(user.uid)
    return RedirectResponse(local_next(request), status_code=302)


@app.post("/logout")
async def logout(request: Request):
    request.session.pop("user_id", None)
    request.session.pop("proposal", None)
    return RedirectResponse(local_next(request), status_code=302)


@app.get("/")
async def root():
    return RedirectResponse("index.html", status_code=301)


@app.get("/{page:path}")
async def index(request: Request, page: str, user: db.User | None = Depends(api.get_current_user)):
    context = {}
    alert = request.session.pop("alert", None)
    if alert:
        context["alert"] = {"text": alert}
    prop_uid = request.query_params.get("prop", None)
    current_prop = None
    if prop_uid and user:
        prop = await db.get_proposal(prop_uid)
        if prop:
            current_prop = proposal.Proposal(**prop)
            request.session["proposal"] = prop_uid
        else:
            context["alert"] = {"text": "This proposal has been approved and merged"}
            request.session.pop("proposal", None)
    if user and page != "proposal.html":  # the proposal page lists them itself
        proposals = [
            proposal.Proposal(**p)
            for p in await db.get_user_proposals(user.uid, ACTIVE_PROPOSALS_CAP)
            if p["uid"] != prop_uid and not p.get("channel_id")
        ]
        if proposals and "alert" not in context:
            context["alert"] = {
                "text": "You have active proposals waiting for submission",
                "dismiss_key": "active-proposals",
                "links": [
                    {"url": proposal.get_proposal_url(p), "label": p.name or "Untitled proposal"}
                    for p in proposals
                ],
            }
    if user:
        # Not asdict(user): the row holds the archon refresh token, a credential with no business
        # one `{{ user }}` away from the HTML.
        context["user"] = {"vekn": user.vekn, "approver": user.approver}
    manager = api.build_manager(request, current_prop)
    if current_prop is not None:
        prop = current_prop
        proposal_dict = {
            "uid": prop.uid,
            "channel_id": prop.channel_id,
            "name": prop.name,
            "description": prop.description,
            "groups": [],
            "cards": [],
        }
        if user and (prop.usr == str(user.uid) or user.approver):
            proposal_dict["editable"] = True
        for target in prop.rulings:
            if target.startswith(("G", "P")):
                if target in prop.groups:
                    continue
                try:
                    group = manager.get_group(target)
                except KeyError:  # might happen on corrupted prop data
                    continue
                proposal_dict["groups"].append({"uid": target, "name": group.name})
            else:
                card = manager.get_card(int(target))
                proposal_dict["cards"].append({"uid": target, "name": card.name})
        for group_id, group in prop.groups.items():
            if not group:
                continue
            proposal_dict["groups"].append({"uid": group_id, "name": group.name})
        context["proposal"] = proposal_dict
        if prop.channel_id:
            context["proposal"]["url"] = discord.proposal_discussion_url(prop)
        context["rbk_references"] = [
            asdict(ref) for ref in manager.base.references.values() if ref.uid.startswith("RBK ")
        ]
        context["search_params"] = f"?prop={prop.uid}"
        context["search_params_2"] = f"&prop={prop.uid}"
    else:
        context["search_params"] = ""
        context["search_params_2"] = ""
    if page == "groups.html":
        context["groups"] = [asdict(g) for g in manager.all_groups(deleted=True)]
        uid = request.query_params.get("uid", None)
        if uid:
            try:
                current = asdict(manager.get_group(uid, deleted=True))
                current["rulings"] = [asdict(r) for r in manager.get_rulings(uid, deleted=True)]
                context["current"] = current
                name = current["name"] or "Unnamed group"
                context["page_title"] = f"{name} — V:TES Rulings"
                context["og"] = {
                    "title": name,
                    "description": f"Official V:TES rulings for {name} — {len(current['cards'])} cards.",
                    "url": f"{discord.SITE_URL_BASE}/groups.html?uid={uid}",
                }
            except KeyError:
                raise HTTPException(404)
    elif page == "index.html":
        uid = request.query_params.get("uid", None)
        if uid:
            try:
                current = asdict(manager.get_card(int(uid)))
                current["rulings"] = [asdict(r) for r in manager.get_rulings(uid, deleted=True)]
                current["backrefs"] = [asdict(b) for b in manager.get_backrefs(uid)]
                context["current"] = current
                name = current["printed_name"]
                context["page_title"] = f"{name} — V:TES Rulings"
                context["og"] = {
                    "title": name,
                    "description": f"Rulings and official clarifications for the V:TES card {name}.",
                    "image": current["img"],
                    "url": f"{discord.SITE_URL_BASE}/index.html?uid={uid}",
                }
            except KeyError:
                raise HTTPException(404)
        else:
            context["recent_changes"] = await repository.recent_changes(
                request.app.state.rulings_repo
            )
    elif page == "references.html":
        uid = request.query_params.get("uid", None)
        if uid:
            try:
                ref = asdict(manager.get_reference(uid, deleted=True))
                rulings = manager.get_reference_rulings(uid, deleted=True)
                by_target: dict[str, dict] = {}
                for ruling in rulings:
                    entry = by_target.setdefault(
                        ruling.target.uid,
                        {
                            "target": asdict(ruling.target),
                            "is_group": ruling.target.uid.startswith(("G", "P")),
                            "rulings": [],
                        },
                    )
                    entry["rulings"].append(asdict(ruling))
                ref["targets"] = list(by_target.values())
                ref["rulings_count"] = len(rulings)
                # Named `reference` (not `current`) so layout.html does not load the edit island.
                context["reference"] = ref
                context["page_title"] = f"{ref['uid']} — V:TES Rulings"
                context["og"] = {
                    "title": ref["uid"],
                    "description": (
                        f"Official V:TES rulings citing {ref['uid']} — "
                        f"{len(rulings)} ruling{'' if len(rulings) == 1 else 's'}."
                    ),
                    "url": (
                        f"{discord.SITE_URL_BASE}/references.html?uid={urllib.parse.quote(uid)}"
                    ),
                }
            except KeyError:
                raise HTTPException(404)
    elif page == "proposal.html":
        if user:
            mine = [
                proposal.Proposal(**p)
                for p in await db.get_user_proposals(user.uid, ACTIVE_PROPOSALS_CAP)
            ]
            context["my_proposals"] = [
                {
                    "uid": p.uid,
                    "name": p.name,
                    "submitted": bool(p.channel_id),
                    "current": p.uid == prop_uid,
                }
                for p in mine
            ]
            if user.approver:
                others = [
                    proposal.Proposal(**p)
                    for p in await db.get_submitted_proposals(ACTIVE_PROPOSALS_CAP)
                ]
                context["submitted_proposals"] = [
                    {"uid": p.uid, "name": p.name, "current": p.uid == prop_uid}
                    for p in others
                    if p.usr != str(user.uid)
                ]
        if current_prop is not None:
            context["diff"] = asdict(manager.diff())
    return templates.TemplateResponse(request, page, context)


@click.group()
def main():
    """vtes-rulings admin CLI."""


@main.command()
def resetdb():
    db.reset()
