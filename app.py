import streamlit as st
import ollama
import os
import time
import json # Added for Lorebook loading
from PIL import Image
import re
import base64

import persona_manager
import image_gen
import card_importer
import card_exporter
import lore_engine

# --- Configuration ---
st.set_page_config(layout="wide", page_title="PersonaVerse Studio")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_persona_name" not in st.session_state:
    st.session_state.current_persona_name = None
if "gen_prompts" not in st.session_state:
    st.session_state.gen_prompts = {"positive": "", "negative": ""}
if "last_img_path" not in st.session_state:
    st.session_state.last_img_path = None
if "active_lorebook" not in st.session_state:
    st.session_state.active_lorebook = "None"
if "active_scenario" not in st.session_state:
    st.session_state.active_scenario = "None"

# --- Helpers ---
def get_ollama_models():
    try:
        models_info = ollama.list()
        if hasattr(models_info, 'models'): return [m.model for m in models_info.models]
        return [m.get('model', 'unknown') for m in models_info]
    except: return []

def load_gallery_images():
    if not os.path.exists(image_gen.GALLERY_DIR): return []
    exts = (".png", ".jpg", ".jpeg")
    files = sorted(
        [os.path.join(image_gen.GALLERY_DIR, f) for f in os.listdir(image_gen.GALLERY_DIR) if f.lower().endswith(exts)],
        key=os.path.getmtime,
        reverse=True
    )
    return files

def format_chat_output(text):
    formatted = re.sub(r'\*(.*?)\*', r'<span style="color: #8fa3b8; font-style: italic;">\1</span>', text)
    formatted = re.sub(r'<think>(.*?)</think>', r'<div style="border-left: 2px solid #4a4a4a; padding-left: 10px; color: #8fa3b8; margin: 5px 0;">\1</div>', formatted, flags=re.DOTALL)
    return formatted

# --- LOREBOOK LOADER (FIXED) ---
def get_lorebook_data(name, all_lorebooks):
    """Safely loads lorebook data, handling both Dicts and Filepaths."""
    if name == "None" or name not in all_lorebooks:
        return None
    
    entry = all_lorebooks[name]
    
    # If it's already a dictionary (Data), return it
    if isinstance(entry, dict):
        return entry
    
    # If it's a string (Filepath), load it
    if isinstance(entry, str) and os.path.exists(entry):
        try:
            with open(entry, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            st.error(f"Error loading lorebook: {e}")
            return None
            
    return None

# --- POPUP DIALOGS ---
if hasattr(st, "dialog"):
    dialog_decorator = st.dialog
else:
    dialog_decorator = st.experimental_dialog

@dialog_decorator("🔍 Fullscreen View")
def view_fullscreen(img_path):
    st.image(img_path, use_container_width=True)
    st.caption(f"Path: {img_path}")

@dialog_decorator("🎴 Card Factory")
def open_card_creator(img_path, card_type, current_persona_data):
    col_img, col_form = st.columns([0.4, 0.6])
    with col_img:
        st.image(img_path, caption="Card Art")
    with col_form:
        st.subheader(f"Create {card_type} Card")
        default_name = current_persona_data.get("name", "New Character")
        default_desc = current_persona_data.get("description", "")
        default_first = current_persona_data.get("greeting", "")
        
        c_name = st.text_input("Name", value=default_name)
        c_desc = st.text_area("Description / Scenario", value=default_desc, height=100)
        c_first = st.text_area("First Message", value=default_first, height=100)
        c_tags = st.text_input("Tags", value="personaverse, pony")
        
        if st.button(f"💾 Compile {card_type} Card", type="primary"):
            card_data = {
                "name": c_name, "description": c_desc, "first_mes": c_first,
                "tags": [t.strip() for t in c_tags.split(",")]
            }
            if card_type == "Scenario": card_data["scenario"] = c_desc
            
            bio = card_exporter.create_v2_card(img_path, card_data)
            if bio:
                st.download_button(label="⬇️ Download PNG", data=bio, file_name=f"{c_name}.png", mime="image/png")
                st.success("Ready!")

# --- MAIN UI ---
col_sidebar = st.sidebar
col_chat, col_image = st.columns([0.55, 0.45])

with col_sidebar:
    st.title("⚙️ System Core")
    ngrok_url = st.text_input("SD WebUI URL", placeholder="https://xxxx.trycloudflare.com")
    
    available_models = get_ollama_models()
    selected_model = st.selectbox("Ollama Model", available_models, index=0 if available_models else None)
    
    st.markdown("---")
    st.header("🗣️ Chat & Context")
    
    chat_personas = persona_manager.load_personas(persona_type="chat")
    chat_names = list(chat_personas.keys())
    if not chat_names: chat_names = ["No Personas Found"]
    
    if st.session_state.current_persona_name not in chat_names and chat_names:
        st.session_state.current_persona_name = chat_names[0]

    selected_persona_name = st.selectbox("Character", chat_names, index=chat_names.index(st.session_state.current_persona_name) if st.session_state.current_persona_name in chat_names else 0)
    current_chat_data = chat_personas.get(selected_persona_name, {})

    scenarios = persona_manager.load_personas(persona_type="scenario")
    selected_scenario = st.selectbox("Scenario Overlay", ["None"] + list(scenarios.keys()))
    
    lorebooks = persona_manager.load_personas(persona_type="lorebook")
    selected_lore = st.selectbox("Active Lorebook", ["None"] + list(lorebooks.keys()))

    if (selected_persona_name != st.session_state.current_persona_name) or (selected_scenario != st.session_state.active_scenario):
        st.session_state.current_persona_name = selected_persona_name
        st.session_state.active_scenario = selected_scenario
        st.session_state.messages = [] 
        greeting = current_chat_data.get("greeting", "Hello.")
        if selected_scenario != "None":
            greeting = scenarios[selected_scenario].get("first_mes", greeting)
        st.session_state.messages.append({"role": "assistant", "content": greeting})
        st.rerun()
    
    st.session_state.active_lorebook = selected_lore

    with st.expander("🛠️ Character Tools"):
        c_edit_sys = st.text_area("System Prompt", value=current_chat_data.get("system_prompt", ""))
        c_edit_vis = st.text_area("Visual Description", value=current_chat_data.get("visual_description", ""))
        if st.button("Save Changes"):
            current_chat_data["system_prompt"] = c_edit_sys
            current_chat_data["visual_description"] = c_edit_vis
            persona_manager.save_persona(selected_persona_name, current_chat_data, persona_type="chat")
            st.toast("Saved!")
        
        uploaded_card = st.file_uploader("Import PNG Card", type=["png"])
        if uploaded_card is not None and st.button("Process Card"):
             with st.spinner("Extracting..."):
                new_data, img_obj, error = card_importer.extract_character_data(uploaded_card)
                if new_data:
                    persona_manager.save_persona(new_data['name'], new_data, persona_type="chat", reference_image_obj=img_obj)
                    st.success(f"Imported '{new_data['name']}'")
                    time.sleep(1)
                    st.rerun()

    if st.button("🔄 Reset Chat"):
        st.session_state.messages = []
        greeting = current_chat_data.get("greeting", "Hello.")
        if st.session_state.active_scenario != "None":
             greeting = scenarios[st.session_state.active_scenario].get("first_mes", greeting)
        st.session_state.messages.append({"role": "assistant", "content": greeting})
        st.rerun()

# --- CHAT COLUMN ---
with col_chat:
    st.subheader(f"{selected_persona_name}")
    chat_box = st.container(height=600)
    
    for msg in st.session_state.messages:
        with chat_box.chat_message(msg["role"]):
            st.markdown(format_chat_output(msg["content"]), unsafe_allow_html=True)
                
    if prompt := st.chat_input("Type your message..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with chat_box.chat_message("user"): st.write(prompt)
            
        with chat_box.chat_message("assistant"):
            msg_placeholder = st.empty()
            full_resp = ""
            
            base_sys = current_chat_data.get("system_prompt", "")
            if st.session_state.active_scenario != "None":
                scen_data = scenarios[st.session_state.active_scenario]
                base_sys += f"\n\n## CURRENT SCENARIO\n{scen_data.get('scenario_prompt', '')}"

            # FIXED LOREBOOK LOADING
            if st.session_state.active_lorebook != "None":
                lore_data = get_lorebook_data(st.session_state.active_lorebook, lorebooks)
                if lore_data:
                    lore_context = lore_engine.scan_for_triggers(st.session_state.messages, lore_data)
                    if lore_context: base_sys += lore_context

            ollama_msgs = [{"role": "system", "content": base_sys}] + st.session_state.messages
            
            try:
                stream = ollama.chat(model=selected_model, messages=ollama_msgs, stream=True)
                for chunk in stream:
                    if chunk['message']['content']:
                        full_resp += chunk['message']['content']
                        msg_placeholder.markdown(full_resp + "▌")
                msg_placeholder.markdown(format_chat_output(full_resp), unsafe_allow_html=True)
                st.session_state.messages.append({"role": "assistant", "content": full_resp})
            except Exception as e:
                st.error(f"Ollama Error: {e}")

# --- IMAGE STUDIO COLUMN ---
with col_image:
    st.subheader("🎨 Image Studio")
    
    ref_img_path = persona_manager.get_reference_image_path(current_chat_data)
    use_ref_image = False
    denoise = 0.75

    col_ref_A, col_ref_B = st.columns([0.3, 0.7])
    with col_ref_A:
        if ref_img_path: st.image(ref_img_path, width=100)
        else: st.caption("No Ref")
    with col_ref_B:
        if ref_img_path:
            use_ref_image = st.checkbox("🔒 Lock Likeness", value=True)
            if use_ref_image: denoise = st.slider("Consistency", 0.3, 0.9, 0.65, 0.05)

    with st.expander("🧠 Director Persona", expanded=True):
        prompter_personas = persona_manager.load_personas(persona_type="prompter")
        if not prompter_personas: prompter_personas = {"Default": {}}
        sel_prompter = st.selectbox("Select Director", list(prompter_personas.keys()))
        curr_prompter_data = prompter_personas[sel_prompter]

        token_level = st.select_slider("Detail Level", options=["Minimal", "Standard", "Detailed"], value="Standard")
        max_tags = 20 if token_level == "Minimal" else 40 if token_level == "Standard" else 70

        if st.button("📸 SNAP SCENE", type="primary", use_container_width=True):
            with st.spinner("Director is thinking..."):
                history_slice = st.session_state.messages[-10:]
                extracted = image_gen.extract_visual_prompts_dual_pass(
                    chat_history=history_slice,
                    visual_desc_base=current_chat_data.get("visual_description", ""),
                    prompter_persona_data=curr_prompter_data,
                    model_name=selected_model,
                    max_tags=max_tags
                )
                st.session_state.gen_prompts = extracted
                st.rerun()

    # --- RENDER SETTINGS (FIXED VISIBILITY) ---
    final_pos = st.text_area("Positive", value=st.session_state.gen_prompts["positive"], height=70)
    final_neg = st.text_area("Negative", value=st.session_state.gen_prompts["negative"], height=70)

    c1, c2 = st.columns(2)
    with c1: steps = st.slider("Steps", 15, 60, 25, 1)
    with c2: cfg = st.slider("CFG", 4.0, 12.0, 7.0, 0.5)

    # VISIBILITY LOGIC FIXED:
    if not use_ref_image:
        c3, c4 = st.columns(2)
        with c3: w = st.slider("Width", 512, 1024, 832, 64)
        with c4: h = st.slider("Height", 512, 1024, 1216, 64)
    else:
        # Default placeholders if hidden
        w, h = 1024, 1024 

    if st.button("✨ GENERATE", type="primary", use_container_width=True):
        if not ngrok_url: st.error("⚠️ Connect URL first!")
        else:
            with st.spinner("Rendering..."):
                payload = {
                    "prompt": final_pos, "negative_prompt": final_neg,
                    "steps": steps, "cfg_scale": cfg
                }
                if not use_ref_image:
                    payload["width"] = w
                    payload["height"] = h
                
                ref_to_use = ref_img_path if use_ref_image else None
                success, result = image_gen.generate_image_blocking(ngrok_url, payload, ref_to_use, denoise)
                
                if success:
                    st.session_state.last_img_path = result
                    st.toast("Done!", icon="🖼️")
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.error(f"Failed: {result}")

    st.divider()
    st.subheader("🖼️ Gallery & Cards")

    gallery_imgs = load_gallery_images()
    
    if st.session_state.last_img_path and st.session_state.last_img_path not in gallery_imgs:
        if os.path.exists(st.session_state.last_img_path):
            gallery_imgs.insert(0, st.session_state.last_img_path)
    
    if not gallery_imgs:
        st.info("No images generated yet.")
    else:
        cols = st.columns(2)
        for idx, img_path in enumerate(gallery_imgs):
            with cols[idx % 2]:
                with st.container(border=True):
                    st.image(img_path, use_container_width=True)
                    b1, b2, b3 = st.columns([0.33, 0.33, 0.33])
                    with b1:
                        if st.button("🔍", key=f"view_{idx}", help="Fullscreen"): view_fullscreen(img_path)
                    with b2:
                        if st.button("👤 Card", key=f"char_{idx}", help="Character Card"): open_card_creator(img_path, "Character", current_chat_data)
                    with b3:
                        if st.button("🌍 Scene", key=f"scen_{idx}", help="Scenario Card"): open_card_creator(img_path, "Scenario", current_chat_data)