import brain
import memory
import feed
import files
from profiles import PROFILES, ROUTER_SYSTEM
from web_search import search

SEARCH_PROFILES = {"research", "marketing", "outreach"}
SEARCH_WORDS = ["search", "find", "latest", "news", "competitor", "trend",
                "tender", "this week", "this month", "today"]


async def route(text):
    _, pick = await brain.complete([{"role": "user", "content": text}], ROUTER_SYSTEM, "groq")
    word = pick.strip().lower().split()[0] if pick.strip() else ""
    return word if word in ("marketing", "research", "outreach", "study") else "study"


def _system(profile):
    parts = [PROFILES[profile]["system"]]
    notes = memory.facts(profile)
    if notes:
        parts.append("Things to remember:\n" + "\n".join(f"- {n}" for n in notes))
    tasks = memory.open_tasks(profile)
    if tasks:
        parts.append("Open tasks:\n" + "\n".join(f"- {t['title']} ({t['status']})" for t in tasks))
    return "\n\n".join(parts)


async def run(agent, text):
    profile = agent
    if agent == "prime":
        profile = await route(text)
        feed.log("prime", f"Routed to {profile}")
    if profile not in PROFILES or profile == "prime":
        raise ValueError(f"Unknown agent: {agent}")

    memory.save_message(profile, "user", text)
    lower = text.lower()

    if lower.startswith("remember "):
        memory.save_fact(profile, text[9:].strip())
        reply = "Noted."
        feed.log(profile, "Saved a fact")
    elif lower.startswith("task:"):
        tid = memory.create_task(profile, text[5:].strip())
        reply = f"Task {tid} is open. Tell me when to approve it."
        feed.log(profile, f"Task {tid} opened")
    else:
        needs_search = profile in SEARCH_PROFILES and (
            profile == "research" or any(w in lower for w in SEARCH_WORDS))
        system = _system(profile)

        if profile == "study":
            found = files.find_notes("study", text)
            if found:
                feed.log("study", f"Used {len(found)} note sections")
                system += ("\n\nFrom Petrus's uploaded notes (cite the file name and section):\n"
                           + "\n".join(f"- [{n['source']} #{n['section']}] {n['content'][:800]}"
                                       for n in found))

        if needs_search:
            results, err = search(text)
            if err:
                feed.log(profile, f"Search failed: {err}")
            else:
                memory.save_search_results(profile, text, results)
                feed.log(profile, f"Searched the web, {len(results)} results")
            saved = memory.recent_searches(profile)
            if saved:
                lines = [f"- {r['created_at'][:10]} {r['title']} | {r['link']} | {r['snippet']}"
                         for r in saved]
                system += ("\n\nRecent web results (cite the links, never invent sources):\n"
                           + "\n".join(lines))

        provider, reply = await brain.complete(
            memory.recent_messages(profile), system, PROFILES[profile]["provider"])
        feed.log(profile, f"Answered via {provider}")

    memory.save_message(profile, "assistant", reply)
    return profile, reply
