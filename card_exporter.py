# card_exporter.py
import json
import base64
from PIL import Image, PngImagePlugin
import io

def create_v2_card(image_path, card_data):
    """
    Embeds character data into a PNG file (V2 Spec).
    Returns a BytesIO object ready for download.
    """
    try:
        # 1. Open Source Image
        img = Image.open(image_path)
        
        # 2. Construct V2 Data Structure
        # The V2 spec expects a specific JSON structure
        v2_payload = {
            "spec": "chara_card_v2",
            "spec_version": "2.0",
            "data": {
                "name": card_data.get("name", ""),
                "description": card_data.get("description", ""),
                "personality": card_data.get("personality", ""),
                "scenario": card_data.get("scenario", ""),
                "first_mes": card_data.get("first_mes", ""),
                "mes_example": card_data.get("mes_example", ""),
                
                # Creator Metadata (Optional)
                "creator_notes": "Created with PersonaVerse Studio",
                "system_prompt": card_data.get("system_prompt", ""),
                "post_history_instructions": "",
                "tags": card_data.get("tags", []),
                "creator": "User",
                "character_version": "1.0",
                "alternate_greetings": [],
                "extensions": {}
            }
        }
        
        # 3. Encode to Base64
        json_str = json.dumps(v2_payload)
        base64_str = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
        
        # 4. Embed in PNG Metadata ('chara' chunk)
        meta = PngImagePlugin.PngInfo()
        meta.add_text("chara", base64_str)
        
        # 5. Save to BytesIO
        output = io.BytesIO()
        img.save(output, format="PNG", pnginfo=meta)
        output.seek(0)
        
        return output

    except Exception as e:
        print(f"Export Error: {e}")
        return None