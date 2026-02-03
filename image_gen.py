# image_gen.py
import ollama
import requests
import base64
import os
from datetime import datetime

GALLERY_DIR = "generated_gallery"
os.makedirs(GALLERY_DIR, exist_ok=True)

def generate_component(context_text, system_instruction, model_name, temperature, max_retries=3):
    """Generates a single prompt component (positive or negative)."""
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
            if not content or "i cannot" in content.lower():
                raise ValueError("Invalid model response")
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
    """
    
    conversation_text = "\n".join([f"{msg['role']}: {msg['content']}" for msg in chat_history])
    
    # 1. Positive Pass
    llm_pos = generate_component(
        context_text=f"Analyze conversation and describe scene:\n{conversation_text}",
        system_instruction=(
            f"{prompter_persona_data.get('system_prompt_positive', '')}\n"
            f"BASE VISUALS: {visual_desc_base}\n"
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
    
    # 3. Combine with Fixed Tags
    fixed_pos = prompter_persona_data.get("fixed_positive", "")
    fixed_neg = prompter_persona_data.get("fixed_negative", "")
    
    # Logic: "Fixed, LLM_Output"
    final_pos = f"{fixed_pos}, {llm_pos}".strip(", ")
    final_neg = f"{fixed_neg}, {llm_neg}".strip(", ")
    
    return {"positive": final_pos, "negative": final_neg}

def generate_image_blocking(api_url, payload):
    """
    Foreground generation. Blocks until image is ready.
    Returns: (success_bool, result_data)
             result_data is filepath if success, else error message.
    """
    try:
        if not api_url.endswith("/sdapi/v1/txt2img"):
            api_url = api_url.rstrip("/") + "/sdapi/v1/txt2img"

        print(f"Sending request to {api_url}...")
        response = requests.post(api_url, json=payload, timeout=120)
        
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
            return False, f"API Error: {response.status_code}"
            
    except Exception as e:
        return False, str(e)