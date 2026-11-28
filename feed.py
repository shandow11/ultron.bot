import memory


def log(agent, text):
    try:
        memory.log_event(agent, text[:500])
    except Exception as e:
        print(f"feed write failed: {type(e).__name__}")
    print(f"{agent}: {text}")
