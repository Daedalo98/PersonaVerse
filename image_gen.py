"""
IMAGE GENERATION MODULE (FINAL)
-------------------------------
Handles:
1. Dual-Pass Prompt Extraction (Positive + Negative) with Token Control.
2. SD WebUI Interaction (Txt2Img, Img2Img, LoRA Fetching).
3. Image Encoding/Decoding.
"""

import ollama
import requests
import base64
import os
from datetime import datetime
from PIL import Image
import io

GALLERY_DIR = "generated_gallery"
os.makedirs(GALLERY_DIR, exist_ok=True)

# --- 1. LLM INTERACTION ---

def generate_component(context_text, system_instruction, model_name, temperature, max_retries=3):
    """
    Generates a single prompt component (positive or negative) using Ollama.
    """
    for attempt in range(max_retries):
        try:
            response = ollama.chat(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": context_text}
                ],
                options={"temperature": temperature}
            )
            
            content = response['message']['content'].strip()
            
            # Basic Validation
            if not content:
                raise ValueError("Model returned empty string")
            if content.lower().startswith("i cannot") or "as an ai" in content.lower():
                raise ValueError("Model refused to generate prompt")
                
            return content
            
        except Exception as e:
            print(f"Gen Component Attempt {attempt+1} failed: {e}")
            continue
            
    return ""

def extract_visual_prompts_dual_pass(
    chat_history, 
    visual_desc_base, 
    prompter_persona_data, 
    model_name="llama3", 
    temperature=0.4
):
    """
    Combines FIXED tags + LLM GENERATED tags.
    Respects 'max_words' constraint.
    """
    
    conversation_text = "\n".join([f"{msg['role']}: {msg['content']}" for msg in chat_history])
    max_words = prompter_persona_data.get("max_words", 50)
    
    # 1. Positive Pass (With Length Constraint)
    print(f"DEBUG: Requesting max {max_words} words from LLM...")
    
    llm_pos = generate_component(
        context_text=f"Analyze conversation and describe scene:\n{conversation_text}",
        system_instruction=(
            f"{prompter_persona_data.get('system_prompt_positive', '')}\n"
            f"BASE VISUALS: {visual_desc_base}\n"
            "CRITICAL CONSTRAINT: \n"
            f"- You have a budget of {max_words} words MAX.\n"
            "- Prioritize the most important visual elements.\n"
            "- Discard minor details to fit the limit.\n"
            "OUTPUT: Comma-separated visual tags only."
        ),
        model_name=model_name,
        temperature=temperature
    )
    
    # 2. Negative Pass
    llm_neg = generate_component(
        context_text=f"List visual flaws to avoid:\n{conversation_text}",
        system_instruction=(
            f"{prompter_persona_data.get('system_prompt_negative', '')}\n"
            "OUTPUT: Comma-separated negative tags only."
        ),
        model_name=model_name,
        temperature=0.2
    )
    
    # 3. Combine & Safety Truncate
    fixed_pos = prompter_persona_data.get("fixed_positive", "")
    fixed_neg = prompter_persona_data.get("fixed_negative", "")
    
    # Merge
    final_pos = f"{fixed_pos}, {llm_pos}".strip(", ")
    final_neg = f"{fixed_neg}, {llm_neg}".strip(", ")
    
    # Safety Scissors (Prevent CLIP errors)
    # If user selected strict token limit, hard truncate characters
    if max_words <= 50:
        if len(final_pos) > 450:
            final_pos = final_pos[:450]
            # Try to cut cleanly at last comma
            if "," in final_pos:
                final_pos = final_pos.rsplit(",", 1)[0]
    
    return {"positive": final_pos, "negative": final_neg}

# --- 2. UTILITIES ---

def fetch_available_loras(api_url):
    """
    Queries SD WebUI for installed LoRAs.
    """
    if not api_url: return []

    try:
        # Clean URL
        base_url = api_url.split("/sdapi/")[0]
        target_url = f"{base_url}/sdapi/v1/loras"
        
        response = requests.get(target_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            names = [item.get("name", "Unknown") for item in data]
            return sorted(names)
        else:
            print(f"LoRA Fetch Failed: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"Connection Error: {e}")
        return []

def encode_file_to_base64(file_path):
    """Reads a local file and converts to base64 string."""
    with open(file_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

# --- 3. GENERATION ---

def generate_image_blocking(api_url, payload, reference_image_path=None, denoising_strength=0.75):
    """
    Foreground generation. Automatically switches between txt2img and img2img.
    Returns: (success_bool, result_string)
    """
    try:
        base_url = api_url.split("/sdapi/")[0]
        
        # DECISION LOGIC: Img2Img vs Txt2Img
        if reference_image_path and os.path.exists(reference_image_path):
            print(f"--- Mode: Img2Img (Strength: {denoising_strength}) ---")
            endpoint = "/sdapi/v1/img2img"
            
            # Inject Img2Img specific parameters
            payload["init_images"] = [encode_file_to_base64(reference_image_path)]
            payload["denoising_strength"] = denoising_strength 
            
            # Clean up Txt2Img specific keys that might conflict
            payload.pop("width", None)
            payload.pop("height", None)
            
        else:
            print("--- Mode: Txt2Img (Creative) ---")
            endpoint = "/sdapi/v1/txt2img"

        target_url = base_url + endpoint
        print(f"Sending request to {target_url}...")
        
        # Send Request
        response = requests.post(target_url, json=payload, timeout=180)
        
        if response.status_code == 200:
            r_json = response.json()
            if 'images' in r_json:
                img_data = r_json['images'][0]
                image = base64.b64decode(img_data)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{GALLERY_DIR}/img_{timestamp}.png"
                
                with open(filename, "wb") as f:
                    f.write(image)
                return True, filename
            else:
                return False, "No image data received from SD"
        else:
            return False, f"API Error: {response.status_code} - {response.text}"
            
    except Exception as e:
        return False, str(e)