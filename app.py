import os
import pandas as pd
import streamlit as st

from modules.input_manager import InputManager
import modules.input_manager as _input_manager_mod
try:
    print("INPUT MANAGER MODULE:", _input_manager_mod.__file__)
except Exception:
    print("INPUT MANAGER MODULE: (unknown)")
from modules.orchestrator import Orchestrator
from audiorecorder import audiorecorder
import tempfile
from modules.speech_to_text import SpeechToText
from modules.chat_agent import ChatAgent
from modules.voice_information_extractor import VoiceInformationExtractor

from modules import db
from modules.auth import register_user, login_user

# Create the SQLite tables (auth_users, users, sessions, conversations,
# medical_results, memories) if they do not exist yet. Safe to call on
# every app start/rerun.
db.init_db()

# ==========================================================================
# NOTE ON BACKEND ASSUMPTIONS (read before deploying)
# --------------------------------------------------------------------------
# I (Claude) only had access to this app.py file, not your modules/*.py
# backend. Your original file confirms these keys exist for sure:
#   result["medical_result"]["findings"]
#   result["medical_result"]["symptoms"]
#   result["mood"]
#   result["context_result"], result["memory_result"],
#   result["comparison_result"], result["session_path"]
#
# The new dashboard / expander sections below ALSO try to read a few keys
# that were never referenced in your original app.py, because the UI brief
# asks for them (abnormalities, lab values, comparison
# improvements/new/stable findings, session history). I do not know your
# exact backend schema for these, so every read uses `safe_get(...)` with
# graceful fallbacks -- if a key doesn't exist, the UI just shows
# "Not available" instead of crashing. Search this file for "ASSUMPTION:"
# to find every spot you may want to double check / rename to match your
# real backend field names.
# ==========================================================================

st.set_page_config(
    page_title="NeuroCare AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------
# AUTHENTICATION (basic username / password, hashed via PBKDF2-SHA256)
# --------------------------------------------------------------------------
if "auth_user_id" not in st.session_state:
    st.session_state.auth_user_id = None
if "auth_username" not in st.session_state:
    st.session_state.auth_username = None


def render_auth_gate():
    st.markdown("## 🧠 NeuroCare AI")
    st.caption("Please log in or create an account to continue.")

    login_tab, register_tab = st.tabs(["Log In", "Create Account"])

    with login_tab:
        with st.form("login_form"):
            login_username = st.text_input("Username", key="login_username")
            login_password = st.text_input(
                "Password", type="password", key="login_password"
            )
            login_submitted = st.form_submit_button(
                "Log In", use_container_width=True
            )

        if login_submitted:
            auth_user_id, message = login_user(login_username, login_password)
            if auth_user_id is not None:
                st.session_state.auth_user_id = auth_user_id
                st.session_state.auth_username = login_username.strip()
                st.success(message)
                st.rerun()
            else:
                st.error(message)

    with register_tab:
        with st.form("register_form"):
            reg_username = st.text_input("Choose a username", key="reg_username")
            reg_password = st.text_input(
                "Choose a password", type="password", key="reg_password"
            )
            reg_password_confirm = st.text_input(
                "Confirm password", type="password", key="reg_password_confirm"
            )
            reg_submitted = st.form_submit_button(
                "Create Account", use_container_width=True
            )

        if reg_submitted:
            if reg_password != reg_password_confirm:
                st.error("Passwords do not match.")
            else:
                success, message = register_user(reg_username, reg_password)
                if success:
                    st.success(message + " Switch to the Log In tab to continue.")
                else:
                    st.error(message)


if not st.session_state.auth_user_id:
    render_auth_gate()
    st.stop()


# --------------------------------------------------------------------------
# SESSION STATE INITIALISATION (unchanged keys / behaviour from original)
# --------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_user_id" not in st.session_state:
    st.session_state.last_user_id = ""
##########debug voice
if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None

current_user = st.session_state.get(
    "user_id_input",
    None
)

if current_user and current_user != st.session_state.last_user_id:

    st.session_state.messages = []

    st.session_state.last_user_id = current_user

if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None

if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = Orchestrator()
if "chat_agent" not in st.session_state:
    st.session_state.chat_agent = ChatAgent()
###################################
# if "active_nav" not in st.session_state:
#     st.session_state.active_nav = "🏠 Patient Information"

# for field in [
#     "symptoms_voice",
#     "current_meds_voice",
#     "previous_meds_voice",
#     "description_voice",
# ]:
#     if "recognized_voice" not in st.session_state:
#         st.session_state.recognized_voice = ""
#     if field not in st.session_state:
#         st.session_state[field] = ""
if "recognized_voice" not in st.session_state:
    st.session_state.recognized_voice = ""

for field in [
    "symptoms_widget",
    "current_meds_widget",
    "previous_meds_widget",
    "description_widget",
]:
    if field not in st.session_state:
        st.session_state[field] = ""


@st.cache_resource
def load_speech():
    return SpeechToText()


speech = load_speech()
@st.cache_resource
def load_voice_extractor():
    return VoiceInformationExtractor()


voice_extractor = load_voice_extractor()


# ==========================================================================
# STYLE / DESIGN SYSTEM
# ==========================================================================
def inject_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600&display=swap');

        :root {
            --nc-primary: #0F6B66;
            --nc-primary-dark: #0B4F4B;
            --nc-primary-light: #E6F4F3;
            --nc-accent: #C97B4A;
            --nc-bg: #FAFBFC;
            --nc-card: #FFFFFF;
            --nc-border: #E1E8E7;
            --nc-text: #1A2B2E;
            --nc-text-muted: #5B6B6E;
            --nc-success: #2F855A;
            --nc-warning: #B7791F;
            --nc-danger: #C53030;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', sans-serif;
            color: var(--nc-text);
        }

        .stApp {
            background: var(--nc-bg);
        }

        h1, h2, h3, h4 {
            font-family: 'Plus Jakarta Sans', sans-serif !important;
            color: var(--nc-text) !important;
            letter-spacing: -0.01em;
        }

        /* ---------- Hero ---------- */
        .nc-hero {
            background: linear-gradient(135deg, var(--nc-primary-light) 0%, #FFFFFF 70%);
            border: 1px solid var(--nc-border);
            border-radius: 18px;
            padding: 2.2rem 2.4rem 1.6rem 2.4rem;
            margin-bottom: 0.4rem;
        }
        .nc-hero-eyebrow {
            text-transform: uppercase;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.12em;
            color: var(--nc-primary);
            margin-bottom: 0.4rem;
        }
        .nc-hero h1 {
            font-size: 2.1rem;
            margin: 0 0 0.3rem 0;
            font-weight: 800;
        }
        .nc-hero p {
            font-size: 1.02rem;
            color: var(--nc-text-muted);
            max-width: 640px;
            margin: 0;
        }
        .nc-pulse {
            display: block;
            width: 100%;
            height: 22px;
            margin-top: 1.1rem;
            opacity: 0.55;
        }

        /* ---------- Cards / containers ---------- */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 14px !important;
        }

        /* ---------- Sidebar ---------- */
        section[data-testid="stSidebar"] {
            background: #FFFFFF;
            border-right: 1px solid var(--nc-border);
        }
        .nc-sidebar-brand {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-weight: 800;
            font-size: 1.15rem;
            color: var(--nc-primary-dark);
            display: flex;
            align-items: center;
            gap: 0.4rem;
            margin-bottom: 0.1rem;
        }
        .nc-patient-card {
            background: var(--nc-primary-light);
            border: 1px solid var(--nc-border);
            border-radius: 12px;
            padding: 0.85rem 1rem;
            margin-top: 0.4rem;
        }
        .nc-patient-card .nc-name {
            font-weight: 700;
            font-size: 0.98rem;
            color: var(--nc-text);
        }
        .nc-patient-card .nc-meta {
            font-size: 0.82rem;
            color: var(--nc-text-muted);
        }

        /* ---------- Buttons ---------- */
        .stButton > button[kind="primary"] {
            background: var(--nc-primary);
            border: none;
            border-radius: 10px;
            font-weight: 600;
        }
        .stButton > button[kind="primary"]:hover {
            background: var(--nc-primary-dark);
        }

        /* ---------- Section caption tag ---------- */
        .nc-section-tag {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--nc-primary);
            background: var(--nc-primary-light);
            padding: 0.2rem 0.6rem;
            border-radius: 6px;
            margin-bottom: 0.4rem;
        }

        /* ---------- Misc ---------- */
        hr {
            border-color: var(--nc-border) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero():
    st.markdown(
        """
        <div class="nc-hero">
            <div class="nc-hero-eyebrow">Healthcare Companion</div>
            <h1>🧠 NeuroCare AI</h1>
            <p>Your Intelligent Healthcare Companion — upload reports, describe symptoms,
            track health progress, and chat with your AI healthcare assistant.</p>
            <svg class="nc-pulse" viewBox="0 0 600 22" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                <polyline points="0,11 90,11 110,2 130,20 150,5 165,11 600,11"
                          fill="none" stroke="#0F6B66" stroke-width="2"
                          stroke-linecap="round" stroke-linejoin="round" />
            </svg>
        </div>
        """,
        unsafe_allow_html=True,
    )


inject_css()
render_hero()
st.write("")


# ==========================================================================
# SMALL HELPERS (no backend logic here — purely for display)
# ==========================================================================
def safe_get(d, key, default=None):
    """Read a key from a dict-like result without ever raising."""
    if isinstance(d, dict):
        return d.get(key, default)
    return default


def render_bullets(items, empty_text="Not available."):
    if not items:
        st.caption(empty_text)
        return
    for item in items:
        st.markdown(f"- {item}")


def lab_values_to_df(lab_values):
    """ASSUMPTION: medical_result may expose a 'lab_values' field as either
    a dict of {test_name: value} or a list of row dicts. Adjust this if your
    backend uses a different shape/key."""
    if not lab_values:
        return None
    try:
        if isinstance(lab_values, dict):
            return pd.DataFrame(
                [{"Test": k, "Value": v} for k, v in lab_values.items()]
            )
        if isinstance(lab_values, list):
            return pd.DataFrame(lab_values)
    except Exception:
        return None
    return None


def get_sessions(memory_result):
    """ASSUMPTION: tries a few common key names for prior-session history.
    Rename to match your memory agent's actual output."""
    if not isinstance(memory_result, dict):
        return []
    for key in ("sessions", "previous_sessions", "session_history", "history"):
        val = memory_result.get(key)
        if val:
            return val
    return []


def get_session_count(memory_result, sessions):
    if isinstance(memory_result, dict):
        for key in ("session_count", "total_sessions", "num_sessions"):
            if memory_result.get(key) is not None:
                return memory_result.get(key)
    return len(sessions) if sessions else 1


def format_confidence(confidence):
    if confidence is None:
        return "Not available"
    try:
        value = float(confidence)
        if 0 <= value <= 1:
            return f"{value * 100:.0f}%"
        return f"{value:.2f}"
    except (TypeError, ValueError):
        return str(confidence)


# ==========================================================================
# SIDEBAR — BRANDING + NAVIGATION (logic untouched, presentation only)
# ==========================================================================
with st.sidebar:
    st.markdown(
        '<div class="nc-sidebar-brand">🧠 <span>NeuroCare AI</span></div>',
        unsafe_allow_html=True,
    )
    st.caption("Multi-Agent Healthcare Companion")
    st.caption(f"👤 Logged in as **{st.session_state.auth_username}**")
    if st.button("🚪 Log Out", use_container_width=True):
        st.session_state.auth_user_id = None
        st.session_state.auth_username = None
        st.session_state.messages = []
        st.session_state.analysis_result = None
        st.rerun()
    st.divider()

    page = st.radio(
        "Navigate",
        [
            "🏠 Patient Information",
            "🔬 Analysis",
            "💬 Chat",
            "📄 Reports",
        ],
        key="active_nav",
        label_visibility="collapsed",
    )

    st.divider()
    with st.expander("✨ AI Agents Powering This App"):
        st.markdown(
            """
- 🧭 **Context Agent**
- 🩺 **Medical Agent**
- 🔁 **Comparison Agent**
- 🗣️ **Interview Agent**
- 🌿 **Wellness Agent**
- 🧠 **Memory Agent**
- 💬 **Conversation Manager**
- 🤝 **Chat Agent**
            """
        )

# ==========================================================================
# MAIN — PATIENT INFORMATION PAGE
# ==========================================================================
if page == "🏠 Patient Information":

    st.markdown('<span class="nc-section-tag">Step 1 of 1</span>', unsafe_allow_html=True)
    st.header("Patient Information")

    with st.container(border=True):
        col_a, col_b, col_c, col_d = st.columns(4)
        with col_a:
            user_id = st.text_input("User ID", value="user_001", key="user_id_input")
        with col_b:
            name = st.text_input("Name", key="name_input")
        with col_c:
            age = st.number_input("Age", min_value=1, max_value=120, value=22, key="age_input")
        with col_d:
            gender = st.selectbox("Gender", ["Male", "Female", "Other"], key="gender_select")

    st.subheader("Medical Inputs", anchor=False)
    # st.caption("Type directly, or tap 🎤 to dictate — your words will fill the box below.")
    
    #######working####
    st.markdown("### 🎤 Voice Input")
    audio = audiorecorder(
    "🎤 Click to Record",
    "⏹ Stop Recording"
)
    
    if len(audio) > 0:
        st.audio(audio.export().read())

    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".wav"
    ) as f:

        audio.export(f.name, format="wav")

        temp_audio_path = f.name

    if st.button(
        "Process Voice",
        use_container_width=True,
        type="secondary"
    ):

        with st.spinner("Recognizing speech..."):

            recognized_text = speech.transcribe(
                temp_audio_path
            )
            #debug
            print("=" * 50)
            print("RECOGNIZED TEXT")
            print(recognized_text)
            print("=" * 50)

            st.write("Recognized Text:")
            st.code(recognized_text)
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)

        st.session_state.recognized_voice = recognized_text

        st.success("Speech Recognized")

        st.write(recognized_text)

        with st.spinner("Extracting patient information..."):
            extracted = voice_extractor.run(
                recognized_text
            )
            print("=" * 50)
            print("VOICE EXTRACTOR OUTPUT")
            print(extracted)
            print("=" * 50)

            st.write(extracted)
            
            

     
        st.session_state.symptoms_widget = ", ".join(
    extracted["symptoms"]
)
        st.session_state.current_meds_widget = ", ".join(
    extracted["current_medications"]
)
        st.session_state.previous_meds_widget = ", ".join(
    extracted["previous_medications"]
)
        st.session_state.description_widget = extracted["description"]

        st.success(
            "Patient information extracted successfully."
        )

        st.rerun()
        
        
        
        
        ######################################

    def voice_card_header(label, mic_key, voice_state_key, temp_filename):
        title_col, mic_col = st.columns([6, 1])
        with title_col:
            st.markdown(f"**{label}**")
        with mic_col:
            audio = audiorecorder("🎤","⏹️")
        if len(audio) > 0:
            st.audio(audio.export().read())
            with tempfile.NamedTemporaryFile(delete=False,suffix=".wav") as f:
                audio.export(f.name,format="wav")
                temp_path = f.name
            if st.button(
            f"Convert {label}",key=f"convert{mic_key}"):
                with st.spinner("Recognizing speech..."):
                    transcript = speech.transcribe(temp_path)
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                    st.session_state[voice_state_key] = transcript
                    st.rerun()

    grid_row1_col1, grid_row1_col2 = st.columns(2)
    grid_row2_col1, grid_row2_col2 = st.columns(2)

    # ---------------- Current Symptoms ----------------
    with grid_row1_col1:
        with st.container(border=True, height=230):
            # voice_card_header("Current Symptoms", "symptom_mic", "symptoms_voice", "temp_symptoms.wav")
            # symptoms_text = st.text_area(
            #     "Current Symptoms",
            #     value=st.session_state.get("symptoms_voice", ""),
            #     key="symptoms_widget",
            #     label_visibility="collapsed",
            #     placeholder="e.g. headaches in the morning, mild dizziness...",
            #     height=120,
            # )
            if "symptoms_widget" not in st.session_state:
                st.session_state.symptoms_widget = ""
            st.markdown("#### Current Symptoms")
            symptoms_text = st.text_area(
    "Current Symptoms",
    key="symptoms_widget",
    label_visibility="collapsed",
    placeholder="e.g. headaches in the morning, mild dizziness...",
    height=120,
)
            if st.session_state.get("symptoms_voice"):
                st.caption("✅ Voice transcription loaded.")

    # ---------------- Current Medications ----------------
    with grid_row1_col2:
        with st.container(border=True, height=230):
            # voice_card_header("Current Medications", "med_mic", "current_meds_voice", "temp_meds.wav")
            # current_medications = st.text_area(
            #     "Current Medications",
            #     value=st.session_state.get("current_meds_voice", ""),
            #     key="current_meds_widget",
            #     label_visibility="collapsed",
            #     placeholder="Comma-separated, e.g. metformin, atorvastatin",
            #     height=120,
            # )
            if "current_meds_widget" not in st.session_state:
                st.session_state.current_meds_widget = ""
            st.markdown("#### Current Medications")
            current_medications = st.text_area(
    "Current Medications",
    key="current_meds_widget",
    label_visibility="collapsed",
    placeholder="Comma-separated, e.g. metformin, atorvastatin",
    height=120,
)
            if st.session_state.get("current_meds_voice"):
                st.caption("✅ Voice transcription loaded.")

    # ---------------- Previous Medications ----------------
    with grid_row2_col1:
        with st.container(border=True, height=230):
            # voice_card_header("Previous Medications", "prev_mic", "previous_meds_voice", "temp_prev.wav")
            # previous_medications = st.text_area(
            #     "Previous Medications",
            #     value=st.session_state.get("previous_meds_voice", ""),
            #     key="previous_meds_widget",
            #     label_visibility="collapsed",
            #     placeholder="Comma-separated, e.g. amoxicillin, ibuprofen",
            #     height=120,
            # )
            if "previous_meds_widget" not in st.session_state:
                st.session_state.previous_meds_widget = ""
            st.markdown("#### Previous Medications")        
            previous_medications = st.text_area(
    "Previous Medications",
    key="previous_meds_widget",
    label_visibility="collapsed",
    placeholder="Comma-separated, e.g. amoxicillin, ibuprofen",
    height=120,
)
            if st.session_state.get("previous_meds_voice"):
                st.caption("✅ Voice transcription loaded.")

    # ---------------- Describe Your Situation ----------------
    with grid_row2_col2:
        with st.container(border=True, height=230):
            # voice_card_header("Describe Your Situation", "desc_mic", "description_voice", "temp_desc.wav")
            # if "description_widget" not in st.session_state:
            #     st.session_state.description_widget = ""
            # user_text = st.text_area(
            #     "Describe Your Condition",
            #     value=st.session_state.get("description_voice", ""),
            #     key="description_widget",
            #     label_visibility="collapsed",
            #     placeholder="Tell us more about how you've been feeling...",
            #     height=120,
            # )
            st.markdown("#### Describe Your Condition")
            if "description_widget" not in st.session_state:
                st.session_state.description_widget = ""
            user_text = st.text_area(
    "Describe Your Condition",
    key="description_widget",
    label_visibility="collapsed",
    placeholder="Tell us more about how you've been feeling...",
    height=120,
)
            if st.session_state.get("description_voice"):
                st.caption("✅ Voice transcription loaded.")

    # ---------------- PDF Upload ----------------
    with st.container(border=True):
        upload_col, status_col = st.columns([3, 2])
        with upload_col:
            st.markdown("**Medical Report**")
            pdf_file = st.file_uploader(
                "Upload Medical Report",
                type=["pdf"],
                label_visibility="collapsed",
            )
        with status_col:
            st.markdown("&nbsp;", unsafe_allow_html=True)
            if pdf_file:
                st.success(f"📄 Report uploaded: {pdf_file.name}")
            else:
                st.caption("Optional — upload a PDF medical report for deeper analysis.")

    if not name:
        st.warning("Add the patient's name above before running the analysis.")

    run_clicked = st.button("🔍 Run Analysis", type="primary", use_container_width=True)

    if run_clicked:
        # A User ID must belong to exactly one patient. If this ID was
        # already used with a different name/gender, block and ask for a
        # different (unique) User ID instead of silently starting a second,
        # hidden patient record under the same ID.
        identity_check = db.check_user_id_identity(
            st.session_state.auth_user_id, user_id, name, gender
        )

        if not identity_check["ok"]:
            st.error(
                f"User ID **{user_id}** is already registered to "
                f"**{identity_check['existing_name']}** "
                f"({identity_check['existing_gender']}). "
                "A User ID must be unique to one patient. "
                "Please either enter that patient's exact name/gender again "
                "to continue their history, or use a different, unused User ID "
                "for a new patient."
            )
            st.stop()

        pdf_path = None
        os.makedirs("uploads/pdfs", exist_ok=True)

        if pdf_file:
            pdf_path = f"uploads/pdfs/{pdf_file.name}"
            with open(pdf_path, "wb") as f:
                f.write(pdf_file.getbuffer())

        # symptoms = [symptoms_text]
        symptoms = [
    x.strip()
    for x in symptoms_text.split(",")
    if x.strip()
]

        current_meds = [x.strip() for x in current_medications.split(",") if x.strip()]
        previous_meds = [x.strip() for x in previous_medications.split(",") if x.strip()]

        try:
            with st.spinner("Analyzing... this may take a moment"):
                input_manager = InputManager()
                import inspect

                print("PROCESS_INPUT SIG:", inspect.signature(InputManager.process_input))
                try:
                    print("PROCESS_INPUT VARS:", InputManager.process_input.__code__.co_varnames)
                except Exception:
                    pass

                input_data = input_manager.process_input(
                    name=name,
                    age=age,
                    gender=gender,
                    current_symptoms=symptoms,
                    current_medications=current_meds,
                    previous_medications=previous_meds,
                    condition=user_text,
                    user_text=user_text,
                    pdf_path=pdf_path,
                )

                orchestrator = st.session_state.orchestrator
                ##debuf add
                #st.session_state.current_user_id = user_id

                result = orchestrator.run(
                    user_id=user_id,
                    input_data=input_data,
                )

                st.session_state.analysis_result = result
                #debug
                st.session_state.current_user_id = user_id
                # session_id used for conversation persistence is the
                # session_number computed by the orchestrator (1, 2, 3, ...)
                st.session_state.current_session_id = result["session_number"]

                patient = result["patient_context"]

                initial_message = f"""
                    Hi {name},

Your health assessment has been completed.

Current Symptoms:
{", ".join(patient["current_symptoms"])}

Current Medications:
{", ".join(patient["current_medications"]) or "None"}

Medical Findings:
{", ".join(result["medical_result"]["findings"]) or "None"}

Mood:
{result["mood"]}

You can now ask me any questions regarding your symptoms, medications, medical report, or overall health.
                    """

                st.session_state.messages = [
                    {"role": "assistant", "content": initial_message}
                ]
                orchestrator.conversation_manager.save_message(
    user_id,
    st.session_state.current_session_id,
    "assistant",
    initial_message
)

            st.success("✅ Analysis completed — head to the Analysis tab to see your results.")
            st.rerun()

        except Exception as e:
            st.error(f"Something went wrong while running the analysis: {e}")


# ==========================================================================
# MAIN — ANALYSIS PAGE
# ==========================================================================
elif page == "🔬 Analysis":

    st.header("Analysis")

    if not st.session_state.analysis_result:
        st.info(
            "No analysis yet. Go to **Patient Information**, fill in the form, "
            "and click **Run Analysis**."
        )
    else:
        analysis = st.session_state.analysis_result
        medical_result = safe_get(analysis, "medical_result", {}) or {}
        mood = safe_get(analysis, "mood", "Not specified")
        comparison_result = safe_get(analysis, "comparison_result", {}) or {}
        memory_result = safe_get(analysis, "memory_result", {}) or {}

        patient_context = analysis["patient_context"]

        symptoms_list = patient_context["current_symptoms"]
        findings_list = safe_get(medical_result, "findings", []) or []
        abnormalities_list = safe_get(medical_result, "abnormalities", []) or []
        sessions = get_sessions(memory_result)
        session_count = get_session_count(memory_result, sessions)

        # ---------------- Dashboard cards ----------------
        st.markdown('<span class="nc-section-tag">Health Summary</span>', unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Mood", mood)
        with c2:
            st.metric("Symptoms Logged", len(symptoms_list))
        with c3:
            st.metric("Findings", len(findings_list))
        with c4:
            st.metric("Sessions", session_count)

        st.divider()

        # ---------------- Medical Findings ----------------
        with st.expander("🩺 Medical Findings", expanded=True):
            st.markdown("**Symptoms**")
            render_bullets(symptoms_list, "No symptoms recorded.")
            st.markdown("**Findings**")
            render_bullets(findings_list, "No findings recorded.")
            st.markdown("**Abnormalities**")
            render_bullets(abnormalities_list, "No abnormalities flagged.")
            st.markdown("**Current Medications**")

            render_bullets(
                analysis["patient_context"]["current_medications"],
                "No medications provided."
)
            st.markdown("**Previous Medications**")

            render_bullets(
                analysis["patient_context"]["previous_medications"],
                "No previous medications."
            )
            st.markdown("**Condition Description**")

            st.write(
                safe_get(analysis.get("patient_context", {}), "condition", "Not available")
            )


        # ---------------- Comparison Analysis ----------------
        with st.expander("🔁 Comparison Analysis"):
            st.markdown("**Improvements**")
            render_bullets(safe_get(comparison_result, "improved", []), "No improvements recorded yet.")
            st.markdown("**New Findings**")
            render_bullets(safe_get(comparison_result, "new_findings", []), "No new findings since last session.")
            st.markdown("**Stable Findings**")
            render_bullets(safe_get(comparison_result, "stable", []), "No stable findings recorded.")

        # ---------------- Lab Values ----------------
        st.markdown('<span class="nc-section-tag">Lab Report</span>', unsafe_allow_html=True)
        st.subheader("Lab Values")
        lab_df = lab_values_to_df(safe_get(medical_result, "lab_values"))
        if lab_df is not None and not lab_df.empty:
            st.dataframe(lab_df, use_container_width=True, hide_index=True)
        else:
            st.caption("No lab values were extracted from the uploaded report.")

        # ---------------- Session History ----------------
        st.markdown('<span class="nc-section-tag">History</span>', unsafe_allow_html=True)
        st.subheader("Session History")
        if sessions:
            cols = st.columns(min(len(sessions), 4))
            for i, session in enumerate(sessions):
                with cols[i % len(cols)]:
                    with st.container(border=True):
                        label = safe_get(session, "label") if isinstance(session, dict) else None
                        st.markdown(f"🗂️ **Session {i + 1}**")
                        if label:
                            st.caption(label)
                        elif isinstance(session, str):
                            st.caption(session)
        else:
            st.caption("No previous session history available yet.")


# ==========================================================================
# MAIN — CHAT PAGE
# ==========================================================================
elif page == "💬 Chat":

    st.header("Chat with NeuroCare AI")

    if not st.session_state.analysis_result:
        st.info(
            "Run an analysis first from the **Patient Information** tab to start chatting "
            "about your results."
        )
    else:
        st.caption("Ask follow-up questions about your symptoms, findings, or recommendations.")

        with st.container(border=True):
            for msg in st.session_state.messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

            user_question = st.chat_input("Ask NeuroCare AI...")

            if user_question:
                st.session_state.messages.append({"role": "user", "content": user_question})

                orchestrator = st.session_state.orchestrator
                analysis = st.session_state.analysis_result

                user_id = st.session_state.get("current_user_id")#####
                print("\nCURRENT USER ID:")
                print(user_id)
                # SAVE USER MESSAGE FIRST
                print("SAVING USER MESSAGE")
                print(user_id)
                print(user_question)
                session_id = st.session_state.current_session_id
                orchestrator.conversation_manager.save_message(
                    user_id,session_id,"user",user_question)
                
                ######
                #debug prints
                print("\nAFTER USER SAVE (persisted to SQLite conversations table)")
                print("\n" + "="*50)
                print("USER MESSAGE SAVED")
                print("USER ID:", user_id)
                print("QUESTION:", user_question)

                # NOW FETCH UPDATED HISTORY
                
                conversation_history = (
                    orchestrator.conversation_manager.get_history_text(
                        user_id,session_id
                    )
                )
                
                
            
                print("\nCONVERSATION HISTORY:")
                print(conversation_history)
                print("="*50)

                chat_agent = st.session_state.chat_agent

                memory_for_chat = (
                    {}
                    if analysis["session_number"] == 1
                    else analysis["memory_result"]
                )

                # Pull every earlier session's stored medical results straight
                # from SQLite so the chat agent can answer "what were my
                # previous findings" / "compare to last time" accurately,
                # even though the raw chat transcript stays scoped to the
                # current session.
                if analysis["session_number"] == 1:
                    previous_sessions_for_chat = []
                else:
                    db_user_id_for_chat = db.get_or_create_user(
                        st.session_state.auth_user_id, user_id
                    )
                    previous_sessions_for_chat = db.get_medical_results_for_user(
                        db_user_id_for_chat,
                        exclude_session_number=session_id,
                    )

                patient = analysis["patient_context"]

                chat_result = chat_agent.run(

                    user_message=user_question,

                    conversation_history=conversation_history,

                    patient_info=patient["patient_info"],

                    current_symptoms=patient["current_symptoms"],

                    current_medications=patient["current_medications"],

                    previous_medications=patient["previous_medications"],

                    condition_description=patient.get("condition", ""),

                    memory_result=memory_for_chat,

                    medical_result=analysis["medical_result"],

                    comparison_result=analysis["comparison_result"],

                    previous_sessions_result=previous_sessions_for_chat,

                    session_number=analysis["session_number"]
                )
                
                orchestrator.conversation_manager.save_message(
                                    # st.session_state.get("user_id"),
                                    user_id,
                                    session_id,
                                    ###"user_id_input", "user_001")
                                    "assistant",
                                    chat_result["response"],
                                )
                #debug prints
                print("\nAFTER ASSISTANT SAVE (persisted to SQLite conversations table)")
                st.session_state.messages.append(
                                    {"role": "assistant", "content": chat_result["response"]}
                                )
                st.rerun()


# ==========================================================================
# MAIN — REPORTS PAGE
# ==========================================================================
elif page == "📄 Reports":

    st.header("Download Reports")

    if not st.session_state.analysis_result:
        st.info("Run an analysis first to generate downloadable reports.")
    else:
        analysis = st.session_state.analysis_result
        session_path = analysis["session_path"]
        user_report = os.path.join(session_path, "user_report.pdf")
        doctor_report = os.path.join(session_path, "doctor_report.pdf")

        col1, col2 = st.columns(2)

        with col1:
            with st.container(border=True):
                st.markdown("### 🧑‍⚕️ User Report")
                st.caption("A patient-friendly summary of your results.")
                if os.path.exists(user_report):
                    with open(user_report, "rb") as f:
                        st.download_button(
                            "⬇️ Download User Report",
                            data=f,
                            file_name="user_report.pdf",
                            use_container_width=True,
                        )
                else:
                    st.warning("User report not found for this session.")

        with col2:
            with st.container(border=True):
                st.markdown("### 🩺 Doctor Report")
                st.caption("A clinical summary suitable for your physician.")
                if os.path.exists(doctor_report):
                    with open(doctor_report, "rb") as f:
                        st.download_button(
                            "⬇️ Download Doctor Report",
                            data=f,
                            file_name="doctor_report.pdf",
                            use_container_width=True,
                        )
                else:
                    st.warning("Doctor report not found for this session.")


# ==========================================================================
# SIDEBAR — PATIENT SUMMARY (rendered after main content so it reflects
# the latest values currently in session_state)
# ==========================================================================
with st.sidebar:
    st.divider()
    st.markdown('<span class="nc-section-tag">Patient</span>', unsafe_allow_html=True)
    sidebar_name = st.session_state.get("name_input") or "Not entered yet"
    sidebar_age = st.session_state.get("age_input", "—")
    sidebar_gender = st.session_state.get("gender_select", "—")
    sidebar_uid = st.session_state.get("user_id_input", "—")
    st.markdown(
        f"""
        <div class="nc-patient-card">
            <div class="nc-name">{sidebar_name}</div>
            <div class="nc-meta">ID: {sidebar_uid}</div>
            <div class="nc-meta">{sidebar_age} yrs · {sidebar_gender}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    # if st.session_state.analysis_result:
    if st.session_state.get("analysis_result"):
        st.caption("✅ Analysis on file for this patient")
    else:
        st.caption("⏳ No analysis yet")