# persona_manager.py
import os
import json

BASE_DIR = "personas"
CHAT_DIR = os.path.join(BASE_DIR, "chat")
# NEW DIRECTORY FOR REFERENCE IMAGES
IMAGE_DIR = os.path.join(BASE_DIR, "images")
PROMPTER_DIR = os.path.join(BASE_DIR, "prompters")

def ensure_dirs():
    os.makedirs(CHAT_DIR, exist_ok=True)
    os.makedirs(PROMPTER_DIR, exist_ok=True)
    os.makedirs(IMAGE_DIR, exist_ok=True) # Ensure image dir exists

def create_defaults():
    # ... (Keep existing create_defaults logic if you have it) ...
    pass

def load_personas(persona_type="chat"):
    # ... (Keep existing load_personas logic) ...
    # For brevity, I am omitting the full function body, assume it's the auto-repair version you have.
    ensure_dirs()
    target_dir = CHAT_DIR if persona_type == "chat" else PROMPTER_DIR
    personas = {}
    for filename in os.listdir(target_dir):
        if filename.endswith(".json"):
            try:
                with open(os.path.join(target_dir, filename), 'r') as f:
                    data = json.load(f)
                    # Auto-repair logic here if you have it...
                    key = data.get("name", filename.replace(".json", ""))
                    personas[key] = data
            except json.JSONDecodeError: continue
    return personas

# MODIFIED SAVE FUNCTION
def save_persona(name, data, persona_type="chat", reference_image_obj=None):
    """
    Saves persona data. Optionally saves a reference image if provided.
    """
    ensure_dirs()
    target_dir = CHAT_DIR if persona_type == "chat" else PROMPTER_DIR
    
    # 1. Save JSON Data
    safe_name = name.replace(' ', '_').lower()
    filename = f"{safe_name}.json"
    path = os.path.join(target_dir, filename)
    
    # Add reference image path to JSON if it exists
    image_filename = f"{safe_name}.png"
    image_path = os.path.join(IMAGE_DIR, image_filename)
    
    if reference_image_obj:
        # Save the image file
        reference_image_obj.save(image_path, "PNG")
        data["image_path"] = image_path # Link it in the JSON
    elif os.path.exists(image_path) and "image_path" not in data:
        # If image exists on disk but not in data, link it
        data["image_path"] = image_path

    with open(path, 'w') as f:
        json.dump(data, f, indent=4)

def get_reference_image_path(persona_data):
    """Helper to get the full path if it exists."""
    path = persona_data.get("image_path")
    if path and os.path.exists(path):
        return path
    return None