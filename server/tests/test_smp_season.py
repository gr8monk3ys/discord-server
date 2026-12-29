"""The Monkey SMP channels (layout.py) and how public_mode.py adds them: their own category after
the games, the channels themselves, the founding roster's slow mode and no-threads permissions, the
Minecraft answer in "What do you play?" that opens them, and the pinned roster, rules, FAQ and
commands posts. Fake guilds only, no Discord."""

import asyncio
import re
from pathlib import Path

import discord
import pytest

import focus_mode
import layout
import public_mode
import setup_server
from names import slug
from test_games import old_server
from test_server_scripts import NS, _wave9_guild, _wave9_steps

ROSTER, FORUM, RULES, FAQ = "📝・founding-roster", "🚩・smp-forum", "📜・smp-rules", "❔・smp-faq"
SMP, CMDS = "⛏️・monkey-smp", "⌨️・smp-commands"
SMP_CHANNELS = [RULES, FAQ, CMDS, SMP, ROSTER, FORUM]  # the public channels: read first, then talk
BETA = "🧪・smp-beta"  # Season 1's closed beta, last in the category and private to the testers
BETA_WHO = {"Beta Tester", "Keeper", "Moderator"}
OPENED_BY_MINECRAFT = [SMP, ROSTER, FORUM, RULES, CMDS, FAQ]
DISCORD_MAX_SLOWMODE = 21600
MAX_TAG_NAME = 20


def spec(name):
    return next(s for c in layout.CATEGORIES for s in c["channels"] if s["name"] == name)


def smp_category():
    return next(c for c in layout.CATEGORIES if any(s["name"] == SMP for s in c["channels"]))


def minecraft_option():
    prompt = next(p for p in layout.ONBOARDING_PROMPTS if p["title"] == public_mode.GAMES_PROMPT)
    return next(o for o in prompt["options"] if o.get("role") == "Minecraft")


# ---------------------------------------------------------------- the layout
def test_monkey_smp_has_its_own_public_category_right_after_the_games():
    cat = smp_category()
    assert cat["name"] == "04 · monkey smp"
    assert [s["name"] for s in cat["channels"]] == [*SMP_CHANNELS, BETA]
    names = [c["name"] for c in layout.CATEGORIES]
    games = next(c for c in layout.CATEGORIES if any(s["name"] == "⛏️・minecraft" for s in c["channels"]))
    assert names.index(cat["name"]) == names.index(games["name"]) + 1
    assert not cat.get("private_to")
    for name in SMP_CHANNELS:
        assert not spec(name).get("private_to"), name
    # Nothing else in the layout is about the SMP, so nobody has to look for it elsewhere.
    elsewhere = [s["name"] for c in layout.CATEGORIES if c is not cat for s in c["channels"]]
    assert not [n for n in elsewhere if "smp" in slug(n)]
    assert len({slug(n) for c in layout.CATEGORIES for n in (s["name"] for s in c["channels"])}) == \
        sum(len(c["channels"]) for c in layout.CATEGORIES)  # no slug is used twice


def test_founding_roster_everyone_posts_six_hour_slow_mode_no_threads():
    roster = spec(ROSTER)
    assert roster.get("type", "text") == "text"
    assert not roster.get("read_only")
    assert roster["slowmode"] == 6 * 3600 <= DISCORD_MAX_SLOWMODE
    assert roster["no_threads"] is True


def test_rules_faq_and_commands_are_read_only_and_the_forum_is_a_forum():
    assert spec(RULES)["read_only"] and spec(FAQ)["read_only"] and spec(CMDS)["read_only"]
    forum = spec(FORUM)
    assert forum["type"] == "forum" and not forum.get("read_only")
    tags = forum["tags"]
    assert "Faction" in {n for n, _ in tags} and "Looking for faction" in {n for n, _ in tags}
    assert all(0 < len(n) <= MAX_TAG_NAME for n, _ in tags)
    assert len(tags) <= public_mode.MAX_FORUM_TAGS
    for text in (spec(ROSTER)["topic"], spec(RULES)["topic"], spec(FAQ)["topic"], spec(CMDS)["topic"],
                 forum["topic"]):
        assert len(text) <= 1024  # Discord's limit for a channel topic


def test_minecraft_opens_the_smp_channels_and_hands_out_no_smp_ping():
    option = minecraft_option()
    assert option["channels"][0] == "⛏️・minecraft"
    assert option["channels"][1:] == OPENED_BY_MINECRAFT
    assert option["role"] == "Minecraft"
    for prompt in layout.ONBOARDING_PROMPTS:
        assert "SMP Ping" not in {o.get("role") for o in prompt["options"]}
    for row in public_mode.ONBOARDING_PROMPTS:
        assert "SMP Ping" not in {o.get("role") for o in row["options"]}
    # A newcomer starts with one Monkey SMP channel; this answer, or the Monkey SMP group, opens the rest.
    assert set(SMP_CHANNELS) & set(layout.ONBOARDING_DEFAULT_CHANNELS) == {"⛏️・monkey-smp"}
    (group,) = [g for g in layout.FOCUS_GROUPS if g["title"] == "Monkey SMP"]
    assert sorted(group["channels"]) == sorted(set(SMP_CHANNELS) - {"⛏️・monkey-smp"})


def test_extra_answer_channels_are_public_layout_channels():
    rows = {r["name"]: r for r in focus_mode.classify()}
    for game, names in layout.GAME_EXTRA_CHANNELS.items():
        assert game in {role for _, _, role in layout.GAMES}, game
        for name in names:
            assert rows[name]["status"] != focus_mode.PRIVATE, name
            assert rows[name]["type"] in ("text", "forum"), name


# ---------------------------------------------------------------- public_mode: new channels
def test_dry_run_lists_the_season_channels_and_changes_nothing(capsys):
    guild = _wave9_guild()
    asyncio.run(_wave9_steps(public_mode.PublicMode(guild, apply=False)))
    assert guild.calls == []
    out = capsys.readouterr().out
    cat = smp_category()["name"]
    assert f"create  #{ROSTER} in {cat} (no threads, slow mode 21600 s)" in out
    assert f"create  #{RULES} in {cat} (read-only)" in out
    assert f"create  #{FAQ} in {cat} (read-only)" in out
    assert f"create  #{FORUM} (forum) in {cat} with {len(spec(FORUM)['tags'])} tags" in out


def test_apply_creates_the_roster_with_slow_mode_and_no_threads_but_posting_on():
    guild = _wave9_guild()
    asyncio.run(_wave9_steps(public_mode.PublicMode(guild, apply=True)))
    made = {name: (kind, kw) for kind, name, kw in guild.calls if kind != "role"}
    kind, kw = made[ROSTER]
    assert kind == "text" and kw["slowmode_delay"] == 21600 and kw["topic"] == spec(ROSTER)["topic"]
    everyone = kw["overwrites"][guild.default_role]
    assert everyone.create_public_threads is False and everyone.create_private_threads is False
    assert everyone.send_messages is None and everyone.view_channel is None  # posting and reading stay on
    for name in (RULES, FAQ):
        kind, kw = made[name]
        assert kind == "text" and kw["overwrites"][guild.default_role].send_messages is False, name
    kind, kw = made[FORUM]
    assert kind == "forum" and [t.name for t in kw["available_tags"]] == [n for n, _ in spec(FORUM)["tags"]]


def test_no_threads_keeps_the_categorys_own_everyone_overwrite():
    guild = NS(default_role=object())
    keep = discord.PermissionOverwrite(attach_files=False)
    other = object()
    cat = NS(overwrites={guild.default_role: keep, other: discord.PermissionOverwrite(send_messages=True)})
    ow = setup_server.no_thread_overwrites(guild, cat)
    assert ow[guild.default_role].attach_files is False and ow[guild.default_role].create_public_threads is False
    assert ow[other].send_messages is True
    assert keep.create_public_threads is None  # the category's own overwrite is not changed


def test_a_hand_made_roster_is_never_edited_only_reported(capsys):
    guild = _wave9_guild()
    edits = []

    async def edit(**kw):
        edits.append(kw)
    cat = next(c for c in guild.categories if c.name == smp_category()["name"])
    guild.text_channels.append(NS(id=600, name="founding-roster", category_id=cat.id, slowmode_delay=0, edit=edit,
                                  overwrites_for=lambda target: discord.PermissionOverwrite()))
    asyncio.run(public_mode.PublicMode(guild, apply=True).new_channels())
    out = capsys.readouterr().out
    assert edits == [] and not [c for c in guild.calls if c[1] == ROSTER]
    assert "! note    #founding-roster exists but slow mode is 0 s, the layout says 21600 s; " \
           "@everyone may start threads" in out
    good = discord.PermissionOverwrite(create_public_threads=False, create_private_threads=False)
    guild.text_channels[-1].slowmode_delay = 21600
    guild.text_channels[-1].overwrites_for = lambda target: good
    asyncio.run(public_mode.PublicMode(guild, apply=True).new_channels())
    assert "ok      #founding-roster (slow mode, no threads)" in capsys.readouterr().out


def test_setup_server_first_build_makes_the_roster_without_threads():
    guild = _wave9_guild()
    m = setup_server.Makeover(guild, apply=True)
    m.roles = {}
    asyncio.run(m.make_channel(spec(ROSTER), None))
    ((kind, name, kw),) = guild.calls
    assert (kind, name, kw["slowmode_delay"]) == ("text", ROSTER, 21600)
    assert kw["overwrites"][guild.default_role].create_public_threads is False


# ---------------------------------------------------------------- public_mode: the Minecraft answer
def channel_ids(guild, names):
    by = {slug(c.name): c.id for c in guild.channels}
    return {by[slug(n)] for n in names}


def minecraft_answer(guild):
    prompt = next(p for p in guild.ob.prompts if p.title == public_mode.GAMES_PROMPT)
    return next(o for o in prompt.options if o.title == "Minecraft")


def test_the_minecraft_answer_gains_the_smp_channels_and_nothing_else_changes():
    guild = old_server()
    before = {o.title: (set(o.channel_ids), set(o.role_ids))
              for o in next(p for p in guild.ob.prompts if p.title == public_mode.GAMES_PROMPT).options}
    asyncio.run(public_mode.PublicMode(guild, apply=True).game_answer_channels())
    (edit,) = guild.onboarding_edits
    assert set(edit) == {"prompts"}  # default channels and the enabled flag are not sent
    answer = minecraft_answer(guild)
    want = before["Minecraft"][0] | channel_ids(guild, OPENED_BY_MINECRAFT)
    assert set(answer.channel_ids) == want and set(answer.role_ids) == before["Minecraft"][1]
    for o in next(p for p in guild.ob.prompts if p.title == public_mode.GAMES_PROMPT).options:
        if o.title != "Minecraft":
            assert (set(o.channel_ids), set(o.role_ids)) == before[o.title], o.title
    # Running it again changes nothing.
    asyncio.run(public_mode.PublicMode(guild, apply=True).game_answer_channels())
    assert len(guild.onboarding_edits) == 1


def test_the_answer_step_dry_run_lists_channels_made_later_in_the_same_run(capsys):
    guild = old_server()
    guild.text_channels = [c for c in guild.text_channels if slug(c.name) != slug(ROSTER)]
    asyncio.run(public_mode.PublicMode(guild, apply=False).game_answer_channels())
    assert guild.onboarding_edits == []
    out = capsys.readouterr().out
    assert f"Minecraft also opens {', '.join(OPENED_BY_MINECRAFT)} (roles unchanged)" in out
    # Applied while the roster doesn't exist: the others are added, the roster waits for a re-run.
    asyncio.run(public_mode.PublicMode(guild, apply=True).game_answer_channels())
    out = capsys.readouterr().out
    assert f"! skip    Minecraft -> {ROSTER}: no such channel yet" in out
    assert channel_ids(guild, [SMP, FORUM, RULES]) <= set(minecraft_answer(guild).channel_ids)


def test_a_full_run_makes_the_channels_and_opens_them_from_the_minecraft_answer():
    guild = old_server()
    smp = {slug(n) for n in (ROSTER, RULES, FAQ, FORUM)}
    guild.text_channels = [c for c in guild.text_channels if slug(c.name) not in smp]
    guild.forums = [f for f in guild.forums if slug(f.name) not in smp]

    async def steps(pm):
        await pm.roles()
        await pm.new_channels()
        await pm.game_options()
        await pm.game_answer_channels()
    asyncio.run(steps(public_mode.PublicMode(guild, apply=True)))
    made = {name for kind, name, _ in guild.calls if kind in ("text", "forum")}
    assert {ROSTER, RULES, FAQ, FORUM} <= made
    assert channel_ids(guild, OPENED_BY_MINECRAFT) <= set(minecraft_answer(guild).channel_ids)


def polish_ready_server(enabled, prompts):
    """old_server() with every game channel and answer role polish_server.py's first build needs,
    and Onboarding in the given state."""
    guild = old_server()  # every layout channel exists; the game channels are the old ones
    for emoji, channel, _ in layout.GAMES:
        if not any(slug(c.name) == slug(channel) for c in guild.text_channels):
            guild.add_text(f"{emoji}・{channel}", None)
    for role in {o["role"] for p in layout.ONBOARDING_PROMPTS for o in p["options"] if o.get("role")}:
        if not any(r.name == role for r in guild.roles):
            guild.add_role(role)
    guild.ob.enabled = enabled
    if not prompts:
        guild.ob.prompts = []
    return guild


def test_polish_server_first_build_gives_the_minecraft_answer_every_channel():
    import polish_server
    guild = polish_ready_server(enabled=False, prompts=False)
    asyncio.run(polish_server.Polish(guild, apply=True).onboarding())
    (edit,) = guild.onboarding_edits
    answer = minecraft_answer(guild)
    assert set(answer.channel_ids) == channel_ids(guild, minecraft_option()["channels"])
    assert edit["enabled"] is True


def test_polish_server_first_build_dry_run_prints_the_plan_and_edits_nothing(capsys):
    import polish_server
    guild = polish_ready_server(enabled=False, prompts=False)
    asyncio.run(polish_server.Polish(guild, apply=False).onboarding())
    assert guild.onboarding_edits == []
    assert f"enable  onboarding with {len(layout.ONBOARDING_EVERYTHING)} default channels" in capsys.readouterr().out


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize(("enabled", "said"), [(True, "already set up, left alone"),
                                               (False, "off but already has questions, left alone")])
def test_polish_server_leaves_onboarding_alone_once_it_has_questions(apply, enabled, said, capsys):
    # The live server's questions and default channels come from focus_mode.py and public_mode.py;
    # a re-run (for the media lock, say) must not swap them back to the first-build set, and
    # switching Onboarding off keeps its questions, so that is no first build either.
    import polish_server
    guild = polish_ready_server(enabled=enabled, prompts=True)
    asyncio.run(polish_server.Polish(guild, apply=apply).onboarding())
    assert guild.onboarding_edits == []
    out = capsys.readouterr().out
    assert said in out and "focus_mode.py" in out


@pytest.mark.parametrize("apply", [False, True])
def test_polish_server_onboarding_it_cannot_read(apply, capsys):
    # --apply turns Community on first, so a refused read there means skip; a dry run hasn't, so it
    # shows the first-build plan instead.
    import polish_server
    guild = polish_ready_server(enabled=False, prompts=False)

    async def onboarding():
        raise discord.HTTPException(NS(status=403, reason="Forbidden"), "Missing Access")
    guild.onboarding = onboarding
    asyncio.run(polish_server.Polish(guild, apply=apply).onboarding())
    assert guild.onboarding_edits == []
    out = capsys.readouterr().out
    if apply:
        assert "  skip    (Missing Access)" in out
    else:
        assert "can't read Onboarding yet (Missing Access)" in out
        assert f"onboarding with {len(layout.ONBOARDING_EVERYTHING)} default channels" in out


# ---------------------------------------------------------------- the pinned posts
SEASON_POSTS = {ROSTER: "founding-roster", RULES: "smp-rules", FAQ: "smp-faq", CMDS: "smp-commands"}
LONGEST_MENTION = len("<#12345678901234567890>")  # a channel or role mention once expand() fills it in
DATE_OR_TIME = re.compile(
    r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*day\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b"
    r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}(:\d{2})?\s?(AM|PM|am|pm)\b|\b(Pacific|Eastern|PT|ET|UTC)\b|<t:\d+",
)


def placeholders(text):
    return re.findall(r"\{#([^}]+)\}", text), re.findall(r"\{@([^}]+)\}", text)


def test_each_season_channel_carries_its_post():
    for name, key in SEASON_POSTS.items():
        assert spec(name).get("post") == key, name
    used = [s["post"] for c in layout.CATEGORIES for s in c["channels"] if s.get("post")]
    assert len(used) == len(set(used)) and set(used) <= set(layout.POSTS)


def test_season_posts_fit_discords_embed_limits_once_mentions_are_filled_in():
    for key in SEASON_POSTS.values():
        post = layout.POSTS[key]
        chans, roles = placeholders(post["description"])
        longest = len(re.sub(r"\{[#@][^}]+\}", "x" * LONGEST_MENTION, post["description"]))
        assert longest <= 4096, key  # an embed description
        assert len(post["title"]) <= 256 and len(post["footer"]) <= 2048, key
        assert len(post["title"]) + longest + len(post["footer"]) <= 6000, key  # one message's embeds


def test_season_posts_link_only_layout_channels_and_roles():
    channels = {slug(s["name"]) for c in layout.CATEGORIES for s in c["channels"]}
    roles = {r["name"] for r in layout.ROLES}
    for key in SEASON_POSTS.values():
        chans, used_roles = placeholders(layout.POSTS[key]["description"])
        assert chans, key
        for name in chans:
            assert slug(name) in channels, f"{key}: {{#{name}}}"
        assert set(used_roles) <= roles, key


def test_season_posts_carry_no_dates_or_times():
    # The season date is announced elsewhere; a date in a pinned post goes stale.
    for key in SEASON_POSTS.values():
        post = layout.POSTS[key]
        for part in (post["title"], post["description"], post["footer"]):
            found = DATE_OR_TIME.search(part)
            assert not found, f"{key}: {found.group(0)!r}"


def test_season_posts_send_questions_to_the_forum_or_a_ticket():
    for key in SEASON_POSTS.values():
        text = layout.POSTS[key]["description"]
        assert "{#smp-forum}" in text and "{#help}" in text, key
    rules = layout.POSTS["smp-rules"]["description"]
    assert "https://playmonkeysmp.com/guide/rules" in rules
    cited = re.findall(r"\(([^()]*\d[^()]*)\)$", rules, re.M)
    numbers = [int(n) for c in cited for n in re.findall(r"\d+", c)]
    assert numbers and max(numbers) == 28  # Season 1's rulebook has 28 rules and no B list
    roster = layout.POSTS["founding-roster"]["description"]
    for want in ("closed", "no sign-up", "https://playmonkeysmp.com"):
        assert want in roster, want


def test_smp_texts_describe_season_1_not_the_paid_modded_season():
    # Season 1 (docs/relaunch in the SMP repo) is free, Java and Bedrock, no mods; Season I took a pass and a
    # modpack, and its website is gone. Free is tied to Season 1, since Season I still runs until it ends.
    texts = [layout.POSTS[k]["description"] for k in SEASON_POSTS.values()]
    texts += [s.get("topic", "") for c in layout.CATEGORIES for s in c["channels"]
              if s["name"] in (*SEASON_POSTS, "⛏️・monkey-smp", FORUM)]
    texts.append(layout.POSTS["welcome"]["description"])
    joined = "\n".join(texts)
    for gone in ("monkeysmp.lscaturchio.xyz", "modpack", "Modrinth", "Register a faction", "/trigger",
                 "/oparties", "Java name"):
        assert gone not in joined, gone
    assert "PvP is on everywhere except spawn and the market" in layout.POSTS["smp-rules"]["description"]
    faq = layout.POSTS["smp-faq"]["description"]
    assert "Not for Season 1: there's no pass and no whitelist" in faq and "From Season 1, a free" in faq
    assert "playmonkeysmp.com/guide/commands" in layout.POSTS["smp-commands"]["description"]


def _post_guild():
    """Every layout channel, the ones that carry a post empty; send() records the embed and returns a message."""
    from test_server_scripts import FakeGuild, aiter_of
    guild = FakeGuild()
    sent = {}
    for s in setup_server.layout_channels():
        ch = guild._make("text", s["name"])
        ch.mention = f"<#{ch.id}>"
        guild.text_channels.append(ch)
        if not s.get("post"):
            continue

        async def send(embed, ch=ch):
            async def pin(msg=None):
                msg_ref.pinned = True
            msg_ref = NS(author=guild.me, embeds=[embed], pinned=False, pin=pin)
            msg_ref.edit = _no_edit
            sent.setdefault(ch.name, []).append(msg_ref)
            return msg_ref
        ch.send = send
        ch.pins = lambda limit=None, ch=ch: aiter_of([m for m in sent.get(ch.name, []) if m.pinned])
        ch.history = lambda limit=50, ch=ch: aiter_of(sent.get(ch.name, []))
    guild.calls.clear()
    return guild, sent


async def _no_edit(**_):
    raise AssertionError("edited a post that had not changed")


def test_public_mode_posts_and_pins_each_season_post_once(capsys):
    guild, sent = _post_guild()
    asyncio.run(public_mode.PublicMode(guild, apply=True).posts())
    out = capsys.readouterr().out
    for name, key in SEASON_POSTS.items():
        (msg,) = sent[name]
        assert msg.pinned and msg.embeds[0].title == layout.POSTS[key]["title"], name
        assert "{#" not in msg.embeds[0].description and "<#" in msg.embeds[0].description, name
        assert f"post    {key} -> #{name} (pinned)" in out
    # A second run finds the pinned posts and leaves them alone.
    asyncio.run(public_mode.PublicMode(guild, apply=True).posts())
    out = capsys.readouterr().out
    for name, key in SEASON_POSTS.items():
        assert len(sent[name]) == 1, name
        assert f"ok      {key} (posted and pinned)" in out


# ---------------------------------------------------------------- public_mode: the Monkey SMP category
OLD_CATEGORIES = ["01 · front desk", "02 · the lobby", "03 · games", "04 · off topic", "05 · voice", "00 · staff",
                  "06 · squad"]


def _before_the_category():
    """The server before 04 · monkey smp: the old category names, the SMP channels at the end of 03 · games
    and no #smp-commands. Categories and channels record their edits and moves, as Discord would apply them."""
    from test_server_scripts import FakeGuild
    guild = FakeGuild()
    guild.name = "test"
    guild.me.guild_permissions = discord.Permissions.all()
    guild.moves = []
    everyone = discord.PermissionOverwrite(attach_files=False)

    def place(obj):
        async def edit(**kw):
            guild.moves.append(("edit", obj.name, kw))
            obj.name = kw.get("name", obj.name)

        async def move(**kw):
            guild.moves.append(("move", obj.name, kw))
            if "category" in kw:
                obj.category_id = kw["category"].id
        obj.edit, obj.move, obj._sorting_bucket = edit, move, 0
        obj.permissions_for = lambda me: discord.Permissions.all()
        obj.overwrites_for = lambda target: discord.PermissionOverwrite(create_public_threads=False,
                                                                       create_private_threads=False)
        return obj

    make = guild._make

    def made(kind, name, **kw):
        obj = place(make(kind, name, **kw))
        lists = {"category": guild.categories, "forum": guild.forums, "voice": guild.voice_channels,
                 "stage": guild.stage_channels}
        lists.get(kind, guild.text_channels).append(obj)
        return obj
    guild._make = made
    for i, name in enumerate(OLD_CATEGORIES):
        overwrites = {guild.default_role: everyone} if name == "03 · games" else {}
        guild.categories.append(place(NS(id=10 + i, name=name, overwrites=overwrites, category_id=None)))
    games = guild.categories[2]
    for name in (SMP, ROSTER, RULES, FAQ):
        guild.text_channels.append(place(NS(id=len(guild.channels) + 50, name=name, category_id=games.id,
                                            slowmode_delay=spec(name).get("slowmode", 0))))
    guild.forums.append(place(NS(id=90, name=FORUM, category_id=games.id)))
    guild.calls.clear()
    return guild, games


async def _category_steps(pm):
    await pm.categories()
    await pm.new_channels()
    await pm.moved_channels()


def test_dry_run_plans_the_category_and_the_moves_and_changes_nothing(capsys):
    guild, _ = _before_the_category()
    asyncio.run(_category_steps(public_mode.PublicMode(guild, apply=False)))
    assert guild.calls == [] and guild.moves == []
    out = capsys.readouterr().out
    for old, new in [("04 · off topic", "05 · off topic"), ("05 · voice", "06 · voice"), ("06 · squad", "07 · squad")]:
        assert f"rename  category {old} -> {new}\n" in out
    assert "create  category 04 · monkey smp after 03 · games, with its permissions" in out
    assert f"create  #{CMDS} in 04 · monkey smp (read-only)" in out
    strays = ", ".join(f"#{n}" for n in SMP_CHANNELS if n != CMDS)
    assert f"move    {strays} into 04 · monkey smp (permissions kept), each after the layout channel before it" in out


def test_apply_makes_the_category_after_games_and_moves_the_channels_in_layout_order(capsys):
    guild, games = _before_the_category()
    pm = public_mode.PublicMode(guild, apply=True)
    pm.SETTLE = 0
    asyncio.run(_category_steps(pm))
    [(name, kw)] = [(n, kw) for kind, n, kw in guild.calls if kind == "category"]
    assert name == "04 · monkey smp" and kw["overwrites"] == games.overwrites  # the games category's permissions
    cat = next(c for c in guild.categories if c.name == name)
    assert ("move", name, {"after": games}) in guild.moves
    assert [c.name for c in guild.categories if c is not cat] == [
        "01 · front desk", "02 · the lobby", "03 · games", "05 · off topic", "06 · voice", "00 · staff", "07 · squad"]
    [(_, cmd_kw)] = [(n, kw) for kind, n, kw in guild.calls if n == CMDS]
    assert cmd_kw["category"] is cat
    # Only the channels from 03 · games move (#smp-commands was made in place), each after the one before it.
    moves = [(n, kw) for what, n, kw in guild.moves if what == "move" and "category" in kw]
    moved = [n for n in SMP_CHANNELS if n != CMDS]
    assert [n for n, _ in moves] == moved
    assert all(kw["category"] is cat and kw["sync_permissions"] is False for _, kw in moves)
    assert moves[0][1]["beginning"] is True
    assert [kw["after"].name for _, kw in moves[1:]] == [SMP_CHANNELS[SMP_CHANNELS.index(n) - 1] for n in moved[1:]]
    # A second run finds everything in place.
    guild.calls.clear(), guild.moves.clear()
    capsys.readouterr()
    asyncio.run(_category_steps(public_mode.PublicMode(guild, apply=True)))
    assert not [c for c in guild.calls if c[0] == "category" or c[1] in SMP_CHANNELS] and guild.moves == []
    assert "ok      every layout channel is in its layout category" in capsys.readouterr().out


def test_a_channel_in_a_category_the_layout_does_not_list_stays_put(capsys):
    guild, games = _before_the_category()
    hand_made = NS(id=99, name="old stuff", overwrites={}, category_id=None)
    guild.categories.append(hand_made)
    next(c for c in guild.text_channels if c.name == FAQ).category_id = hand_made.id
    asyncio.run(_category_steps(public_mode.PublicMode(guild, apply=False)))
    out = capsys.readouterr().out
    strays = ", ".join(f"#{n}" for n in SMP_CHANNELS if n not in (CMDS, FAQ))
    assert f"move    {strays} into 04 · monkey smp" in out


def test_a_missing_category_not_marked_for_public_mode_is_skipped(capsys):
    guild, _ = _before_the_category()
    guild.categories.remove(next(c for c in guild.categories if c.name == "00 · staff"))
    asyncio.run(_category_steps(public_mode.PublicMode(guild, apply=True)))
    made = [n for kind, n, _ in guild.calls if kind == "category"]
    assert made == ["04 · monkey smp"]  # never a public copy of 00 · staff
    out = capsys.readouterr().out
    assert "! skip    category 00 · staff: doesn't exist" in out
    assert not [n for kind, n, _ in guild.calls if n in ("🛡️・mod", "🔒・admin")]


def test_a_refused_category_is_reported_and_its_channels_skipped(capsys):
    guild, games = _before_the_category()

    async def refused(name, **kw):
        raise discord.Forbidden(NS(status=403, reason="Forbidden"), "Missing Permissions")
    guild.create_category = refused
    pm = public_mode.PublicMode(guild, apply=True)
    pm.SETTLE = 0
    asyncio.run(_category_steps(pm))
    out = capsys.readouterr().out
    assert "! failed  category 04 · monkey smp: Missing Permissions" in out
    assert f"! skip    #{CMDS}: category 04 · monkey smp doesn't exist" in out
    assert not [m for m in guild.moves if m[0] == "move" and "category" in m[2]]


def test_each_move_waits_until_the_cache_has_the_channel_in_its_new_category():
    from setup_server import landed
    seen = []
    cat = NS(id=1, name="04 · monkey smp")
    stale, moved = NS(id=5, name="smp-rules", category_id=2), NS(id=5, name="smp-rules", category_id=1)

    def get_channel(cid):
        seen.append(cid)
        return stale if len(seen) < 3 else moved
    cat.guild = NS(get_channel=get_channel)
    assert asyncio.run(landed(stale, cat)) is moved and len(seen) == 3


# ---------------------------------------------------------------- Season 1's closed beta
def test_the_beta_channel_is_private_to_testers_and_staff_and_carries_its_post():
    beta = spec(BETA)
    assert set(beta["private_to"]) == BETA_WHO
    assert beta.get("type", "text") == "text" and beta["post"] == "smp-beta"
    assert len(beta["topic"]) <= 1024
    # Private channels never go in Onboarding or the Monkey SMP group, so nobody else is offered it.
    lists = [*layout.ONBOARDING_DEFAULT_CHANNELS, *layout.ONBOARDING_EVERYTHING,
             *(n for g in layout.FOCUS_GROUPS for n in g["channels"]),
             *(n for p in layout.ONBOARDING_PROMPTS for o in p["options"] for n in o.get("channels", ()))]
    assert slug(BETA) not in {slug(n) for n in lists}


def test_the_beta_tester_role_is_plain_and_public_mode_makes_it():
    role = next(r for r in layout.ROLES if r["name"] == "Beta Tester")
    assert not role.get("color") and not role.get("hoist") and not role.get("admin")  # can't pass for staff
    assert "Beta Tester" in public_mode.BOT_ROLES


def test_public_mode_makes_the_beta_role_and_a_hidden_beta_channel_in_one_run():
    from test_server_scripts import _hidden
    guild = _wave9_guild()
    asyncio.run(_wave9_steps(public_mode.PublicMode(guild, apply=True)))
    assert ("role", "Beta Tester") in {(kind, name) for kind, name, _ in guild.calls}
    kind, kw = {name: (k, w) for k, name, w in guild.calls if k != "role"}[BETA]
    ow = kw["overwrites"]
    assert kind == "text" and _hidden(ow, guild) and ow[guild.me].view_channel is True
    seen = {target.name for target, o in ow.items() if o.view_channel and target is not guild.me}
    assert seen == BETA_WHO  # the role made a moment ago in the same run already gets in


def test_the_beta_post_fits_and_sends_bugs_and_dupes_to_the_right_place():
    post = layout.POSTS["smp-beta"]
    longest = len(re.sub(r"\{[#@][^}]+\}", "x" * LONGEST_MENTION, post["description"]))
    assert longest <= 4096 and len(post["title"]) <= 256 and len(post["footer"]) <= 2048
    channels = {slug(s["name"]) for c in layout.CATEGORIES for s in c["channels"]}
    chans, roles = placeholders(post["description"])
    assert all(slug(n) in channels for n in chans) and set(roles) <= {r["name"] for r in layout.ROLES}
    text = post["description"]
    assert "{#smp-forum}" in text and "Bug" in text  # bugs: the forum's Bug tag
    assert "{#help}" in text and "dupe" in text.lower()  # dupes: a private ticket, never in public
    assert "wiped" in text  # nothing carries into Season 1
    announcement = (Path(__file__).parents[2] / "docs" / "MONKEY_SMP_BETA.md").read_text(encoding="utf-8")
    copy = [*text.splitlines(), *announcement.split("```")[1].splitlines()]
    labelled = [line for line in copy if re.match(r"(?:(?!\*\*)\S+ +)?(?:\*\*[^*]+:\*\*|[A-Z][\w ]{0,30}: )", line)]
    assert not labelled, f"write these as plain sentences, without a 'Label:' lead-in: {labelled}"
    bolded = [line for line in copy if "**" in line and not re.fullmatch(r"\*\*[^*]+\*\*", line)]
    assert not bolded, f"bold only a whole heading line; drop the ** inside these sentences: {bolded}"
    # The address and port are to be confirmed after the host move: staff post them by hand, so none go stale.
    assert "lscaturchio" not in text and "19132" not in text
