from ddgs import DDGS


def search(query, max_results=5):
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=max_results))
    except Exception as e:
        return [], type(e).__name__
    results = [{"title": h.get("title", "")[:200], "link": h.get("href", ""),
                "snippet": h.get("body", "")[:400]} for h in hits]
    return results, ""
