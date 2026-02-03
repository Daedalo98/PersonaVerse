# persona_manager.py
"""
PERSONA MANAGER MODULE (Auto-Repair V4)
---------------------------------------
Includes logic to migrate old persona files to the new Pony V6 schema
automatically.
"""

import os
import json

BASE_DIR = "personas"
CHAT_DIR = os.path.join(BASE_DIR, "chat")
PROMPTER_DIR = os.path.join(BASE_DIR, "prompters")

# --- GLOBAL DEFAULTS (Moved here for access during repair) ---

CHAT_DEFAULTS = {
    "Assistant": {
        "name": "Assistant",
        "system_prompt": "You are a helpful AI assistant.",
        "visual_description": "A futuristic holographic interface, blue neon lines",
        "greeting": "Hello! How can I help you today?"
    },
    "Cyber Ninja": {
        "name": "Cyber Ninja",
        "system_prompt": "You are a stealthy ninja. Speak concisely.",
        "visual_description": "Cyberpunk ninja, masked face, glowing katana, neon rain",
        "greeting": "The shadows conceal me..."
    }
}

PROMPTER_DEFAULTS = {
    "Pony Anime (V6)": {
        "name": "Pony Anime (V6)",
        "description": "Standard high-quality 2D Anime style.",
        "fixed_positive": "score_9, score_8_up, score_7_up, score_6_up, source_anime, anime style",
        "fixed_negative": "score_1, score_2, score_3, source_pony, source_furry, 3d, realistic, photo, lip, text, watermark",
        "system_prompt_positive": "You are an Anime Visual Director. Describe the character, their clothes, pose, and background using booru-style tags.",
        "system_prompt_negative": "You are a Quality Control AI. List specific visual artifacts to avoid for this specific scene."
    },
    "Pony Semi-Realism (V6)": {
        "name": "Pony Semi-Realism (V6)",
        "description": "2.5D / Semi-realistic style.",
        "fixed_positive": "score_9, score_8_up, score_7_up, source_anime, volumetric lighting, realistic texture, 8k",
        "fixed_negative": "score_1, score_2, score_3, source_pony, source_furry, simple background, flat color, grayscale, sketch",
        "system_prompt_positive": "You are a 3D Artist. Describe the scene with a focus on lighting, texture, and depth.",
        "system_prompt_negative": "You are a Quality Control AI. List artifacts to avoid: 'anime, cartoon, cel shaded, lowres'."
    }
}

def ensure_dirs():
    os.makedirs(CHAT_DIR, exist_ok=True)
    os.makedirs(PROMPTER_DIR, exist_ok=True)

def create_defaults():
    ensure_dirs()
    
    # Helper to write files
    def write_defaults(defaults, directory):
        if not os.listdir(directory):
            for name, data in defaults.items():
                filename = f"{name.replace(' ', '_').lower()}.json"
                path = os.path.join(directory, filename)
                with open(path, 'w') as f:
                    json.dump(data, f, indent=4)

    write_defaults(CHAT_DEFAULTS, CHAT_DIR)
    write_defaults(PROMPTER_DEFAULTS, PROMPTER_DIR)

def load_personas(persona_type="chat"):
    ensure_dirs()
    target_dir = CHAT_DIR if persona_type == "chat" else PROMPTER_DIR
    
    # Create defaults if directory is empty
    if not os.listdir(target_dir):
        create_defaults()

    personas = {}
    for filename in os.listdir(target_dir):
        if filename.endswith(".json"):
            try:
                filepath = os.path.join(target_dir, filename)
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    
                    # --- AUTO-REPAIR LOGIC ---
                    # If loading a Prompter and it's missing the new keys, inject them.
                    if persona_type == "prompter":
                        changed = False
                        
                        # Check against the Global Default with the same name
                        default_ref = PROMPTER_DEFAULTS.get(data.get("name"))
                        
                        if default_ref:
                            if "fixed_positive" not in data:
                                data["fixed_positive"] = default_ref["fixed_positive"]
                                changed = True
                            if "fixed_negative" not in data:
                                data["fixed_negative"] = default_ref["fixed_negative"]
                                changed = True
                        
                        # Fallback for custom files: Ensure keys exist even if empty
                        if "fixed_positive" not in data:
                            data["fixed_positive"] = ""
                            changed = True
                        if "fixed_negative" not in data:
                            data["fixed_negative"] = ""
                            changed = True
                            
                        # If we repaired the file, save it back to disk immediately
                        if changed:
                            print(f"Repairing outdated persona file: {filename}")
                            with open(filepath, 'w') as fw:
                                json.dump(data, fw, indent=4)
                    
                    # Use the name inside the JSON as the key, fallback to filename
                    key = data.get("name", filename.replace(".json", ""))
                    personas[key] = data
            except json.JSONDecodeError:
                continue
    return personas

def save_persona(name, data, persona_type="chat"):
    ensure_dirs()
    target_dir = CHAT_DIR if persona_type == "chat" else PROMPTER_DIR
    filename = f"{name.replace(' ', '_').lower()}.json"
    path = os.path.join(target_dir, filename)
    with open(path, 'w') as f:
        json.dump(data, f, indent=4)