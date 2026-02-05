# card_importer.py
import json
import base64
from PIL import Image
import io

def extract_character_data(image_file):
    """
    Reads a PNG file object and extracts metadata.
    Returns: (metadata_dict, pil_image_object, error_string)
    """
    try:
        # Load the image into PIL so we can save it later
        img = Image.open(image_file)
        img.load() 
        
        metadata = img.info
        raw_data = None
        
        # Try V2 Spec (CCV3) base64 first
        if 'chara' in metadata:
            decoded = base64.b64decode(metadata['chara']).decode('utf-8')
            raw_data = json.loads(decoded)
        # Try V1 Spec raw JSON second
        elif 'character' in metadata:
            raw_data = json.loads(metadata['character'])
            
        if not raw_data:
            # Return the image anyway, maybe they just want the visual reference
            return None, img, "No text metadata found, but image loaded."

        # Normalize Data
        card = raw_data.get('data', raw_data)

        system_prompt_parts = []
        if card.get('description'): system_prompt_parts.append(f"## DESCRIPTION\n{card['description']}")
        if card.get('personality'): system_prompt_parts.append(f"## PERSONALITY\n{card['personality']}")
        if card.get('scenario'): system_prompt_parts.append(f"## SCENARIO\n{card['scenario']}")
        if card.get('mes_example'): system_prompt_parts.append(f"## EXAMPLE DIALOGUE\n{card['mes_example']}")

        mapped_data = {
            "name": card.get("name", "Unknown Character"),
            "greeting": card.get("first_mes", "Hello."),
            # IMPORTANT: The user must still fill this in for the Prompter to know what's going on.
            "visual_description": "CHANGE ME: Simple tags describing the character (e.g., 1girl, blonde hair, blue eyes, hoodie)", 
            "system_prompt": "\n\n".join(system_prompt_parts)
        }
        
        # Return data AND image object
        return mapped_data, img, None

    except Exception as e:
        return None, None, f"Error parsing card: {str(e)}"