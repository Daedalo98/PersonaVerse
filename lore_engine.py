# lore_engine.py
import re

def scan_for_triggers(text_history, lorebook_data, scan_depth=3):
    """
    Scans the last 'scan_depth' messages for keywords defined in the lorebook.
    Returns: A string of context information to inject into the System Prompt.
    """
    if not lorebook_data or "entries" not in lorebook_data:
        return ""

    # 1. Prepare Text to Scan (User + Assistant history)
    # We combine the last N messages into one searchable string
    recent_msgs = text_history[-scan_depth:]
    search_text = " ".join([m['content'] for m in recent_msgs]).lower()

    triggered_content = []

    # 2. Iterate Entries
    for entry in lorebook_data["entries"]:
        if not entry.get("enabled", True):
            continue
            
        # Get keys (handle string or list format)
        keys = entry.get("keys", [])
        if isinstance(keys, str):
            keys = [k.strip() for k in keys.split(",")]
            
        # Check for matches
        for key in keys:
            # Simple substring match (efficient)
            if key.lower() in search_text:
                triggered_content.append(entry["content"])
                break # Found a trigger for this entry, stop checking other keys for same entry

    # 3. Format Output
    if not triggered_content:
        return ""
    
    header = "\n[Current World Context / Lore Entry]:\n"
    return header + "\n".join(triggered_content)