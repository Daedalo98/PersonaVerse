# persona_manager.py
import os
import json

BASE_DIR = "personas"
CHAT_DIR = os.path.join(BASE_DIR, "chat")
IMAGE_DIR = os.path.join(BASE_DIR, "images")
PROMPTER_DIR = os.path.join(BASE_DIR, "prompters")
# --- NEW DIRS ---
LORE_DIR = os.path.join(BASE_DIR, "lorebooks")
SCENARIO_DIR = os.path.join(BASE_DIR, "scenarios")

def ensure_dirs():
    os.makedirs(CHAT_DIR, exist_ok=True)
    os.makedirs(PROMPTER_DIR, exist_ok=True)
    os.makedirs(IMAGE_DIR, exist_ok=True)
    os.makedirs(LORE_DIR, exist_ok=True)      # New
    os.makedirs(SCENARIO_DIR, exist_ok=True)  # New

def load_personas(persona_type="chat"):
    ensure_dirs()
    
    # Select Directory
    if persona_type == "chat": target_dir = CHAT_DIR
    elif persona_type == "prompter": target_dir = PROMPTER_DIR
    elif persona_type == "lorebook": target_dir = LORE_DIR
    elif persona_type == "scenario": target_dir = SCENARIO_DIR
    else: return {}

    personas = {}
    for filename in os.listdir(target_dir):
        if filename.endswith(".json"):
            try:
                with open(os.path.join(target_dir, filename), 'r') as f:
                    data = json.load(f)
                    # Use filename as fallback key if name is missing
                    key = data.get("name", filename.replace(".json", ""))
                    personas[key] = data
            except json.JSONDecodeError: continue
    return personas

def save_persona(name, data, persona_type="chat", reference_image_obj=None):
    ensure_dirs()
    
    if persona_type == "chat": target_dir = CHAT_DIR
    elif persona_type == "prompter": target_dir = PROMPTER_DIR
    elif persona_type == "lorebook": target_dir = LORE_DIR
    elif persona_type == "scenario": target_dir = SCENARIO_DIR
    else: return

    safe_name = name.replace(' ', '_').lower()
    filename = f"{safe_name}.json"
    path = os.path.join(target_dir, filename)
    
    # Handle Image Saving (Only strictly relevant for Chat chars, but good to keep generic)
    if reference_image_obj:
        image_filename = f"{safe_name}.png"
        image_path = os.path.join(IMAGE_DIR, image_filename)
        reference_image_obj.save(image_path, "PNG")
        data["image_path"] = image_path
    elif persona_type == "chat":
        # Preserve existing image path if just updating text
        image_filename = f"{safe_name}.png"
        image_path = os.path.join(IMAGE_DIR, image_filename)
        if os.path.exists(image_path) and "image_path" not in data:
            data["image_path"] = image_path

    with open(path, 'w') as f:
        json.dump(data, f, indent=4)

def get_reference_image_path(persona_data):
    path = persona_data.get("image_path")
    if path and os.path.exists(path):
        return path
    return None