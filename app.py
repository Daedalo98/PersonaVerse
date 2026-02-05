# app.py
import streamlit as st
import ollama
import os
import time
from PIL import Image

import persona_manager
import image_gen

import card_importer
import card_exporter

# --- Configuration ---
st.set_page_config(layout="wide", page_title="PersonaVerse Studio")

# ... existing state ...
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_persona_name" not in st.session_state:
    st.session_state.current_persona_name = None
if "gen_prompts" not in st.session_state:
    st.session_state.gen_prompts = {"positive": "", "negative": ""}
if "available_loras" not in st.session_state:
    st.session_state.available_loras = []

# --- Helpers ---
def get_ollama_models():
    try:
        models_info = ollama.list()
        names = []
        if hasattr(models_info, 'models'): 
            for m in models_info.models:
                names.append(m.model)
        else: 
            for m in models_info:
                names.append(m.get('model', 'unknown'))
        return names
    except Exception:
        return []

def load_gallery_images():
    if not os.path.exists(image_gen.GALLERY_DIR):
        return []
    files = sorted(
        [os.path.join(image_gen.GALLERY_DIR, f) for f in os.listdir(image_gen.GALLERY_DIR) if f.endswith(".png")],
        key=os.path.getmtime,
        reverse=True
    )
    return files

# --- UI Layout ---
col_sidebar = st.sidebar
col_chat, col_image = st.columns([0.55, 0.45])

# --- SIDEBAR ---
with col_sidebar:
    st.title("⚙️ System Core")
    ngrok_url = st.text_input("SD WebUI URL", placeholder="http://xxxx.ngrok.io")
    
    st.caption("LLM Engine")
    available_models = get_ollama_models()
    selected_model = st.selectbox("Ollama Model", available_models, index=0 if available_models else None)
    
    st.markdown("---")
    st.header("🗣️ Chat Persona")
    
    chat_personas = persona_manager.load_personas(persona_type="chat")
    chat_names = list(chat_personas.keys())
    
    selected_persona_name = st.selectbox(
        "Select Character", 
        chat_names, 
        index=chat_names.index(st.session_state.current_persona_name) if st.session_state.current_persona_name in chat_names else 0
    )
    
    if selected_persona_name != st.session_state.current_persona_name:
        st.session_state.current_persona_name = selected_persona_name
        st.session_state.messages = [] 
        greeting = chat_personas[selected_persona_name].get("greeting", "Hello.")
        st.session_state.messages.append({"role": "assistant", "content": greeting})
        st.rerun()

    current_chat_data = chat_personas[selected_persona_name]

    st.subheader("🧠 Cognitive Settings")
    # Higher temp = more unpredictable/human-like
    temperature = st.slider("Creativity (Temp)", 0.0, 1.5, 0.8) 
    # Lower Top_P = more focused, Higher = more random words
    top_p = st.slider("Vocabulary (Top P)", 0.0, 1.0, 0.8)
    # Frequency Penalty prevents "I want you I want you" loops
    repeat_penalty = st.slider("Anti-Repetition", 1.0, 1.5, 1.2)

    with st.expander(f"Edit {selected_persona_name}"):
        c_edit_sys = st.text_area("System Prompt", value=current_chat_data.get("system_prompt", ""))
        c_edit_vis = st.text_area("Visual Description", value=current_chat_data.get("visual_description", ""))
        
        if st.button("Save Character"):
            new_data = current_chat_data.copy()
            new_data["system_prompt"] = c_edit_sys
            new_data["visual_description"] = c_edit_vis
            persona_manager.save_persona(selected_persona_name, new_data, persona_type="chat")
            st.toast("Character Saved!")
            time.sleep(1)
            st.rerun()

    if st.button("🔄 Reset Chat"):
        st.session_state.messages = []
        st.session_state.messages.append({"role": "assistant", "content": current_chat_data.get("greeting", "")})
        st.rerun()

    # ... Inside 'with col_sidebar:' ...

    st.header("🎭 Persona Manager")
    
    # --- NEW: Character Card Importer ---
    with st.expander("📥 Import Character Card (.png)"):
        uploaded_card = st.file_uploader("Upload PNG Card", type=["png"])
        
        if uploaded_card is not None:
            if st.button("Process & Save Card"):
                with st.spinner("Extracting data and image..."):
                    # 1. Extract Data AND Image Object
                    new_data, img_obj, error = card_importer.extract_character_data(uploaded_card)
                    
                    if new_data and img_obj:
                        name = new_data['name']
                        # 2. Save both to disk
                        persona_manager.save_persona(
                            name, 
                            new_data, 
                            persona_type="chat", 
                            reference_image_obj=img_obj # Pass image here
                        )
                        st.success(f"Imported '{name}' + Reference Image!")
                        time.sleep(1)
                        st.rerun()
                    elif img_obj and not new_data:
                         st.warning("Found image but no metadata. Cannot save as persona.")
                    else:
                        st.error(f"Failed: {error}")

    # ... Existing Persona Selector Code ...
    chat_personas = persona_manager.load_personas(persona_type="chat")

# --- CHAT COLUMN ---
with col_chat:
    st.subheader(f"Chat: {selected_persona_name}")
    chat_box = st.container(height=600)
    
    for msg in st.session_state.messages:
        with chat_box.chat_message(msg["role"]):
            st.write(msg["content"])
            
    if prompt := st.chat_input("Type your message..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with chat_box.chat_message("user"):
            st.write(prompt)
            
        with chat_box.chat_message("assistant"):
            msg_placeholder = st.empty()
            full_resp = ""
            ollama_msgs = [{"role": "system", "content": current_chat_data["system_prompt"]}]
            ollama_msgs.extend(st.session_state.messages)
            
            stream = ollama.chat(
                model=selected_model,
                messages=ollama_msgs,
                stream=True,
                options={
                    "temperature": temperature,
                    "top_p": top_p,
                    "repeat_penalty": repeat_penalty, 
                    "num_ctx": 4096 # Essential for long chats
                }
            )
            
            for chunk in stream:
                if chunk['message']['content']:
                    full_resp += chunk['message']['content']
                    msg_placeholder.markdown(full_resp + "▌")
            msg_placeholder.markdown(full_resp)
        st.session_state.messages.append({"role": "assistant", "content": full_resp})


# ... Image Studio Column ...
with col_image:
    st.subheader("🎨 Image Studio")
    
    # Get reference image path if it exists for the current character
    ref_img_path = persona_manager.get_reference_image_path(current_chat_data)
    use_ref_image = False
    denoise = 0.75 # Default creative

    # --- NEW: Consistency Controls ---
    if ref_img_path:
        st.info("Reference Image Available")
        col_ref_img, col_ref_ctrl = st.columns([0.3, 0.7])
        with col_ref_img:
            st.image(ref_img_path, width='stretch')
        with col_ref_ctrl:
            use_ref_image = st.checkbox("🔒 Lock Likeness (Img2Img)", value=True)
            if use_ref_image:
                denoise = st.slider(
                    "Consistency vs Creativity", 
                    min_value=0.3, max_value=0.9, value=0.65, step=0.05,
                    help="Lower (0.3) = keeping exact pose/face. Higher (0.8) = changing pose but keeping colors."
                )
                st.caption(f"Denoising Strength: {denoise}")

    # 1. Prompter Selection & Configuration
    with st.expander("🧠 Director Persona (Style & Logic)", expanded=True):
        
        # --- A. Load Data ---
        prompter_personas = persona_manager.load_personas(persona_type="prompter")
        prompter_names = list(prompter_personas.keys())
        sel_prompter = st.selectbox("Select Director", prompter_names)
        curr_prompter_data = prompter_personas[sel_prompter]
        
        st.caption(curr_prompter_data.get("description", ""))
        
        # --- B. Define Inputs (Creates the variables) ---
        st.caption("Pony V6 Fixed Tags (Prepended automatically)")
        fixed_pos_val = st.text_input("Fixed Pos", value=curr_prompter_data.get("fixed_positive", ""))
        fixed_neg_val = st.text_input("Fixed Neg", value=curr_prompter_data.get("fixed_negative", ""))

        st.caption("Creative Logic (The AI's Task)")
        p_sys_pos = st.text_area("Pos Logic", value=curr_prompter_data.get("system_prompt_positive", ""), height=70)
        p_sys_neg = st.text_area("Neg Logic", value=curr_prompter_data.get("system_prompt_negative", ""), height=70)
        
        p_temp = st.slider("Director Creativity", 0.0, 1.0, 0.4)
        p_ctx_len = st.number_input("Context Depth", min_value=1, max_value=50, value=10)

        # --- C. Token Control (The new part) ---
        st.markdown("---")
        st.caption("📉 Prompt Length Control")
        token_limit = st.select_slider(
            "Max Prompt Complexity",
            options=["Short (Speed)", "Standard (77 Tokens)", "Extended (150 Tokens)", "Unlimited"],
            value="Standard (77 Tokens)",
            help="Limits how many tags the AI creates. 'Standard' prevents truncation errors."
        )
        
        # Calculate max_words based on selection
        if "Short" in token_limit:
            max_words = 20
        elif "Standard" in token_limit:
            max_words = 40  # Safe for 77 tokens
        elif "Extended" in token_limit:
            max_words = 100
        else:
            max_words = 300

        # --- D. Create Dictionary (NOW valid because variables exist) ---
        active_prompter = {
            "fixed_positive": fixed_pos_val,
            "fixed_negative": fixed_neg_val,
            "system_prompt_positive": p_sys_pos,
            "system_prompt_negative": p_sys_neg,
            "max_words": max_words  # Passing the calculated limit
        }

    # 2. Snap Action
    if st.button("📸 SNAP SCENE (Extract Prompts)", type="primary", width='stretch'):
        with st.spinner("Director is generating prompts..."):
            history_slice = st.session_state.messages[-p_ctx_len:]
            extracted = image_gen.extract_visual_prompts_dual_pass(
                chat_history=history_slice,
                visual_desc_base=current_chat_data.get("visual_description", ""),
                prompter_persona_data=active_prompter,
                model_name=selected_model,
                temperature=p_temp
            )
            st.session_state.gen_prompts = extracted
            st.rerun()

    # 3. Final Edit
    final_pos = st.text_area("Final Positive", value=st.session_state.gen_prompts["positive"], height=80)
    final_neg = st.text_area("Final Negative", value=st.session_state.gen_prompts["negative"], height=80)


    # --- UPDATED RENDER SECTION ---
    st.caption("Generation Parameters")
    c1, c2 = st.columns(2)
    with c1: steps = st.slider("Steps", 15, 60, 30, 1)
    with c2: cfg = st.slider("CFG Scale", 4.0, 12.0, 7.5, 0.5)

    # Hide dimensions slider if using Img2Img (it uses the source image size by default)
    if not use_ref_image:
        c3, c4 = st.columns(2)
        with c3: w = st.slider("Width", 256, 1024, 832, 64)
        with c4: h = st.slider("Height", 256, 1024, 1216, 64)
    else:
        w, h = 0, 0 # Won't be used

    btn_label = f"✨ Render (Consistency: {denoise})" if use_ref_image else f"✨ Render ({w}x{h})"

    if st.button(btn_label, width='stretch'):
        if not ngrok_url:
            st.error("⚠️ Connect URL first!")
        else:
            with st.spinner("Generating..."):
                # Base Payload
                payload = {
                    "prompt": final_pos[:1500], 
                    "negative_prompt": final_neg[:1500],
                    "steps": steps, 
                    "cfg_scale": cfg
                }
                
                # Pass dimensions only if NOT using ref image
                if not use_ref_image:
                    payload["width"] = w
                    payload["height"] = h
                
                # Pass reference image path and strength to generator
                ref_path_to_use = ref_img_path if use_ref_image else None
                
                success, result = image_gen.generate_image_blocking(
                    ngrok_url, 
                    payload, 
                    reference_image_path=ref_path_to_use,
                    denoising_strength=denoise
                )
                
                if success:
                    st.toast("Complete!", icon="🖼️")
                    st.rerun()
                else:
                    st.error(f"Failed: {result}")

    # --- GALLERY & EXPORT SECTION ---
    st.divider()
    st.subheader("🖼️ Gallery & Export")
    
    gallery_imgs = load_gallery_images()
    
    # State to track which image is selected for the card cover
    if "selected_export_img" not in st.session_state:
        st.session_state.selected_export_img = None

    if gallery_imgs:
        # Display Latest Image Large
        st.image(gallery_imgs[0], caption="Latest Result", width='stretch')
        
        # Export Latest Button
        if st.button("✨ Create Card from Latest", key="btn_latest"):
            st.session_state.selected_export_img = gallery_imgs[0]

        # Grid for History
        st.caption("History (Click 'Select' to export)")
        if len(gallery_imgs) > 1:
            g_cols = st.columns(3)
            for idx, img_path in enumerate(gallery_imgs[1:10]): # Show 9 max
                with g_cols[idx % 3]:
                    st.image(img_path, width='stretch')
                    if st.button("Select", key=f"sel_{idx}"):
                        st.session_state.selected_export_img = img_path
    
    # --- CARD CREATOR FORM ---
    if st.session_state.selected_export_img:
        st.markdown("---")
        st.subheader("🃏 Card Creator")
        
        col_preview, col_form = st.columns([0.3, 0.7])
        
        with col_preview:
            st.image(st.session_state.selected_export_img, caption="Card Cover", width='stretch')
            st.caption(os.path.basename(st.session_state.selected_export_img))
        
        with col_form:
            # Pre-fill data from the CURRENT active persona
            # Note: Since our internal format merges 'personality' and 'description' into 'system_prompt',
            # we simply pre-fill the 'Personality' field with the full system prompt for editing.
            
            base_name = current_chat_data.get("name", "New Character")
            base_sys = current_chat_data.get("system_prompt", "")
            base_greet = current_chat_data.get("greeting", "")
            
            new_name = st.text_input("Name", value=base_name)
            new_desc = st.text_area("Description (Physical/World)", height=100, placeholder="Visuals, age, height...")
            new_pers = st.text_area("Personality / System Prompt", value=base_sys, height=150)
            new_greet = st.text_area("First Message", value=base_greet, height=100)
            new_scen = st.text_area("Scenario", placeholder="Current situation...")
            new_ex = st.text_area("Example Dialogue", placeholder="<START>\nUser: Hi\nChar: Hello!")

            # Prepare Data Payload
            export_data = {
                "name": new_name,
                "description": new_desc,
                "personality": new_pers,
                "first_mes": new_greet,
                "scenario": new_scen,
                "mes_example": new_ex,
                "system_prompt": new_pers # Duplicate to be safe
            }
            
            # Generate Button
            if st.button("📦 Compile V2 Card"):
                png_bytes = card_exporter.create_v2_card(
                    st.session_state.selected_export_img, 
                    export_data
                )
                
                if png_bytes:
                    file_name = f"{new_name.replace(' ', '_')}_card.png"
                    st.download_button(
                        label="⬇️ Download PNG Card",
                        data=png_bytes,
                        file_name=file_name,
                        mime="image/png"
                    )
                    st.success("Card compiled! Click download.")
                else:
                    st.error("Failed to generate card.")
