"""
IMAGE GENERATION MODULE (Ngrok/Colab Optimized)
-----------------------------------------------
Handles:
1. Robust Connection to Google Colab via Ngrok.
2. heavy Compression of Img2Img uploads to prevent Tunnel Crash.
3. API Interaction (Txt2Img, Img2Img).
"""

import requests
import base64
import os
import io
import time
import json  
import ollama
from datetime import datetime
from PIL import Image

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

def enforce_pony_standards(tag_list):
    """
    Filters a list of tags against PonyV6 best practices.
    """
    banned_words = {
        "best quality", "masterpiece", "highres", "absurdres", "hq", "4k", "8k", # Standard SDXL fluff (useless in Pony)
        "anime style", "digital art", "illustration", "painting", "drawing", # Pony is already anime
        "intricate details", "highly detailed", "ultra detailed", 
        "character", "concept art", "generated", "ai"
    }
    
    clean = []
    seen = set()
    
    for tag in tag_list:
        t = tag.strip()
        t_lower = t.lower()
        
        # 1. Remove empty or single-letter tags
        if len(t) < 2: continue
        
        # 2. Remove Pony-negative filler
        if t_lower in banned_words: continue
        
        # 3. Remove "Chatty" tags (Sentences)
        if len(t.split()) > 4: continue 
        
        # 4. Dedup
        if t_lower not in seen:
            seen.add(t_lower)
            clean.append(t)
            
    return clean

def extract_visual_prompts_dual_pass(chat_history, visual_desc_base, prompter_persona_data, model_name, temperature=0.7, max_tags=40):
    """
    MASTER PROMPTER FOR PONY V6
    ---------------------------
    Assembles a prompt that respects the 77-token CLIP limit by prioritizing:
    1. Quality Tags (Fixed)
    2. Character Tags (Base)
    3. Scene Tags (LLM Generated)
    """
    
    # --- 1. DEFINE PONY V6 BOILERPLATE ---
    # These are mathematically required for Pony V6 to look good.
    # We do NOT let the LLM generate these. We hardcode them.
    quality_stack = ["score_9", "score_8_up", "score_7_up", "score_6_up", "score_5_up", "score_4_up"]
    rating_tag = ["rating_explicit"] # or "rating_safe" depending on your preference
    
    # Estimate current token usage (1 tag ~= 3 tokens roughly in worst case)
    # 6 quality tags + 1 rating = ~7 tags used.
    remaining_budget = max_tags - len(quality_stack) - len(rating_tag)

    # --- 2. PROCESS CHARACTER BASE ---
    # Clean the user's visual description
    base_tags = enforce_pony_standards(visual_desc_base.split(","))
    
    # Reserve 60% of remaining budget for the character (Appearance is key)
    char_budget = int(remaining_budget * 0.6)
    final_char_tags = base_tags[:char_budget]
    
    remaining_budget -= len(final_char_tags)

    # --- 3. GENERATE SCENE (LLM) ---
    # We only ask the LLM for what's LEFT: Pose, Action, Location.
    
    recent_history = chat_history[-3:]
    conversation_text = "\n".join([f"[{msg['role'].upper()}]: {msg['content']}" for msg in recent_history])
    
    # Strict System Prompt
    system_instruction = (
        f"TASK: Describe the current SCENE (Action, Location, Lighting) using Danbooru tags.\n"
        f"INPUT: Chat history + Character Base: '{visual_desc_base}'\n"
        f"CONSTRAINT: You have a budget of {remaining_budget} tags.\n"
        f"RULES:\n"
        f"1. OUTPUT FORMAT: tag1, tag2, tag3\n"
        f"2. FOCUS: Pose (sitting, standing), Emotion (blush, smile), Environment (bedroom, night).\n"
        f"3. DO NOT repeat character traits (hair color, eye color) unless they changed.\n"
        f"4. NO SENTENCES. NO 'The character is...'.\n"
        f"5. NO META TAGS (best quality, highres) - these are handled automatically."
    )

    print(f"--- Director Generating (Budget: {remaining_budget} tags) ---")
    scene_raw = generate_component(
        context_text=conversation_text,
        system_instruction=system_instruction,
        model_name=model_name,
        temperature=temperature
    )
    
    # Clean LLM Output
    scene_tags = enforce_pony_standards(scene_raw.split(","))
    final_scene_tags = scene_tags[:remaining_budget]

    # --- 4. ASSEMBLE POSITIVE PROMPT ---
    # Order: Quality -> Rating -> Character -> Scene
    master_prompt_list = quality_stack + rating_tag + final_char_tags + final_scene_tags
    final_positive = ", ".join(master_prompt_list)

    # --- 5. ASSEMBLE NEGATIVE PROMPT ---
    # Pony V6 Negatives are simple. Don't overthink them.
    standard_negatives = [
        "score_4", "score_3", "score_2", "score_1",
        "source_pony", "source_furry", # unless you want furry
        "text", "watermark", "signature", "artist name",
        "bad anatomy", "bad hands", "error", "missing fingers",
        "extra digit", "fewer digits", "cropped", "jpeg artifacts"
    ]
    
    # Optional: Ask LLM for specific negatives if needed, otherwise stick to standard
    final_negative = ", ".join(standard_negatives)

    print(f"Final Prompt ({len(master_prompt_list)} tags): {final_positive}")
    
    return {"positive": final_positive, "negative": final_negative}

# --- 2. IMAGE OPTIMIZATION (CRITICAL FOR NGROK) ---

def encode_file_to_base64_compressed(file_path):
    """
    Compresses image to JPEG < 100KB to survive Ngrok Free Tier upload.
    """
    try:
        with Image.open(file_path) as img:
            # 1. Convert to RGB (Strip Alpha channel which breaks JPEG)
            if img.mode in ('RGBA', 'P'):
                img = img.convert('RGB')
                
            # 2. Aggressive Resize (Max 1024px)
            img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            
            # 3. Save to Memory as JPEG with compression
            buffer = io.BytesIO()
            # Quality 85 is a sweet spot: looks good, very small file size
            img.save(buffer, format="JPEG", quality=85)
            buffer.seek(0)
            
            # 4. Encode
            return base64.b64encode(buffer.read()).decode('utf-8')
    except Exception as e:
        print(f"Compression Error: {e}")
        return ""

# --- 3. ROBUST GENERATION (POLLING SYSTEM) ---
def generate_image_blocking(api_url, payload, reference_image_path=None, denoising_strength=0.75):
    """
    Submits a job, then polls for the result. immune to timeouts.
    """
    try:
        # A. URL & Setup
        base_url = api_url.split("/sdapi/")[0].strip().rstrip("/")
        if base_url.startswith("http://"): base_url = base_url.replace("http://", "https://")
        
        # B. Prepare Mode
        if reference_image_path and os.path.exists(reference_image_path):
            mode = "img2img"
            payload["init_images"] = [encode_file_to_base64_compressed(reference_image_path)]
            payload["denoising_strength"] = denoising_strength
            for k in ["width", "height"]: payload.pop(k, None)
        else:
            mode = "txt2img"

        # C. STEP 1: SUBMIT JOB
        print(f"🎫 Submitting Job to {base_url}/queue/{mode}...")
        resp = requests.post(f"{base_url}/queue/{mode}", json=payload, timeout=30)
        
        if resp.status_code != 200:
            return False, f"Submission Failed: {resp.text}"
            
        job_id = resp.json().get("job_id")
        print(f"✅ Job Accepted: {job_id}. Polling...")

        # D. STEP 2: POLL UNTIL DONE
        start_time = time.time()
        timeout_limit = 300 # Wait up to 5 minutes
        
        while (time.time() - start_time) < timeout_limit:
            time.sleep(3) # Wait 3 seconds between checks
            
            try:
                status_resp = requests.get(f"{base_url}/status/{job_id}", timeout=10)
                if status_resp.status_code != 200: continue
                
                status_data = status_resp.json()
                status = status_data.get("status")
                
                if status == "done":
                    # E. SUCCESS: SAVE IMAGE
                    img_str = status_data.get("image")
                    img_bytes = base64.b64decode(img_str)
                    
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"img_{timestamp}.jpg"
                    file_path = os.path.join(GALLERY_DIR, filename)
                    
                    with open(file_path, "wb") as f:
                        f.write(img_bytes)
                    
                    return True, file_path
                    
                elif status == "failed":
                    return False, f"Server Error: {status_data.get('error')}"
                
                # If "processing", loop continues...
                
            except Exception as e:
                print(f"Polling warning: {e}")
                # Don't break loop on temporary polling error
                continue
                
        return False, "Timed out waiting for job completion."

    except Exception as e:
        return False, f"Client Error: {str(e)}"