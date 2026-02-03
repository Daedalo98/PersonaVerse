# app.py
import streamlit as st
import ollama
import os
import time
from PIL import Image

import persona_manager
import image_gen

# --- Configuration ---
st.set_page_config(layout="wide", page_title="PersonaVerse Studio")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_persona_name" not in st.session_state:
    st.session_state.current_persona_name = None
if "gen_prompts" not in st.session_state:
    st.session_state.gen_prompts = {"positive": "", "negative": ""}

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
    chat_temp = st.slider("Chat Temperature", 0.0, 1.0, 0.7)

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
                options={"temperature": chat_temp}
            )
            
            for chunk in stream:
                if chunk['message']['content']:
                    full_resp += chunk['message']['content']
                    msg_placeholder.markdown(full_resp + "▌")
            msg_placeholder.markdown(full_resp)
        st.session_state.messages.append({"role": "assistant", "content": full_resp})

# --- IMAGE STUDIO ---
with col_image:
    st.subheader("🎨 Image Studio")
    
    # 1. Prompter Selection
    with st.expander("🧠 Director Persona (Style & Logic)", expanded=True):
        prompter_personas = persona_manager.load_personas(persona_type="prompter")
        prompter_names = list(prompter_personas.keys())
        sel_prompter = st.selectbox("Select Director", prompter_names)
        curr_prompter_data = prompter_personas[sel_prompter]
        
        st.caption(curr_prompter_data.get("description", ""))
        
        # Fixed Prefix Inputs
        st.caption("Pony V6 Fixed Tags (Prepended automatically)")
        fixed_pos_val = st.text_input("Fixed Pos", value=curr_prompter_data.get("fixed_positive", ""))
        fixed_neg_val = st.text_input("Fixed Neg", value=curr_prompter_data.get("fixed_negative", ""))

        # Creative Logic Inputs
        st.caption("Creative Logic (The AI's Task)")
        p_sys_pos = st.text_area("Pos Logic", value=curr_prompter_data.get("system_prompt_positive", ""), height=70)
        p_sys_neg = st.text_area("Neg Logic", value=curr_prompter_data.get("system_prompt_negative", ""), height=70)
        
        p_temp = st.slider("Director Creativity", 0.0, 1.0, 0.4)
        p_ctx_len = st.number_input("Context Depth", min_value=1, max_value=50, value=10)

        # Update Live Data object for extraction call
        active_prompter = {
            "fixed_positive": fixed_pos_val,
            "fixed_negative": fixed_neg_val,
            "system_prompt_positive": p_sys_pos,
            "system_prompt_negative": p_sys_neg
        }

    # 2. Snap Action
    if st.button("📸 SNAP SCENE (Extract Prompts)", type="primary", use_container_width=True):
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

    # 4. Render Settings (Continuous Control)
    st.caption("Generation Parameters")
    
    # Row 1: Steps & CFG
    c1, c2 = st.columns(2)
    with c1:
        steps = st.slider("Steps", min_value=10, max_value=60, value=25, step=1, help="Higher = more detail, slower.")
    with c2:
        cfg = st.slider("CFG Scale", min_value=1.0, max_value=15.0, value=7.0, step=0.5, help="How strictly to follow the prompt.")

    # Row 2: Dimensions
    c3, c4 = st.columns(2)
    with c3:
        w = st.slider("Width", min_value=256, max_value=1024, value=832, step=64)
    with c4:
        h = st.slider("Height", min_value=256, max_value=1024, value=1216, step=64)

    # BLOCKING RENDER - Ensures image shows immediately
    if st.button(f"✨ Render ({w}x{h})", use_container_width=True):
        if not ngrok_url:
            st.error("⚠️ Connect URL in Sidebar first!")
        else:
            with st.spinner(f"Generating {w}x{h} Image..."):
                payload = {
                    "prompt": final_pos[:1000], 
                    "negative_prompt": final_neg[:1000],
                    "steps": steps, 
                    "width": w, 
                    "height": h, 
                    "cfg_scale": cfg  # Now uses the slider value
                }
                
                # ... (The rest of the generation logic remains exactly the same)
                success, result = image_gen.generate_image_blocking(ngrok_url, payload)
                
                if success:
                    st.toast("Generation Complete!", icon="🖼️")
                    st.rerun() 
                else:
                    st.error(f"Generation Failed: {result}")

    # 5. Gallery
    st.divider()
    gallery_imgs = load_gallery_images()
    
    if gallery_imgs:
        st.image(gallery_imgs[0], caption="Latest Result", width='stretch')
        if len(gallery_imgs) > 1:
                    g_cols = st.columns(3)
                    for idx, img_path in enumerate(gallery_imgs[1:7]):
                        with g_cols[idx % 3]:
                            st.image(img_path, width='stretch')
