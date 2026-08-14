from modules.ai_agents import (
    ContextAgent,
    MedicalAgent,
    ComparisonAgent,
    InterviewAgent,
    WellnessAgent
)

from modules.memory_manager import MemoryManager
from modules.report_manager import ReportManager
from modules.memory_agent import MemoryAgent
from modules.conversation_manager import ConversationManager

import streamlit as st
from modules import db

class Orchestrator:

    def __init__(self):

        self.memory_manager = MemoryManager()

        self.report_manager = ReportManager()

        self.context_agent = ContextAgent()

        self.medical_agent = MedicalAgent()

        self.comparison_agent = ComparisonAgent()

        self.interview_agent = InterviewAgent()

        self.wellness_agent = WellnessAgent()
        self.memory_agent = MemoryAgent()
        self.conversation_manager = (
    ConversationManager()
)

    def run(

        self,

        user_id,

        input_data

    ):
        #debug
        print("\nINPUT DATA:")
        print(input_data)

        capsule = self.memory_manager.load_capsule(
            user_id
        )

        previous_findings = capsule.get(
            "previous_findings",
            []
        )

        previous_lab_values = capsule.get(
            "previous_lab_values",
            {}
        )

        session_number = (
            capsule.get(
                "session_count",
                0
            ) + 1
        )

        # ------------------

        print("\nINPUT DATA:")
        print(input_data)

        print("\nUSER INFO:")
        print(input_data["user_info"])
        context_result = self.context_agent.run(
            input_data
        )
        
        # Mood is derived directly from the Context Agent's own reading of the
        # user's text (no separate emotion-analysis agent/model is used).
        mood = context_result.get("mood", "Not specified")

        if not input_data["pdf_text"].strip():
            medical_result = {

        "findings": [],

        "symptoms":
            context_result["symptoms"],

        "abnormalities": [],

        "lab_values": {},

        "summary":
            "No medical report uploaded."
    }
        else:

         medical_result = self.medical_agent.run(
        input_data
    )

        # ------------------
        # Persist MedicalAgent results into SQLite (medical_results table)
        try:
            auth_user_id = st.session_state.get("auth_user_id")
        except Exception:
            auth_user_id = None

        if auth_user_id is not None:
            db_user_id = db.get_or_create_user(
                auth_user_id,
                user_id,
                name=input_data["user_info"].get("name"),
                age=input_data["user_info"].get("age"),
                gender=input_data["user_info"].get("gender"),
            )
            db_session_id = db.get_or_create_session(db_user_id, session_number)
            db.save_medical_result(
                db_session_id,
                medical_result.get("symptoms", []),
                medical_result.get("findings", []),
                medical_result.get("abnormalities", []),
                medical_result.get("lab_values", {}),
                medical_result.get("summary", ""),
            )
        # ------------------

        merged_symptoms = list(
            dict.fromkeys(
                context_result["symptoms"] + medical_result["symptoms"]
                )
            )
        merged_current_medications = list(
    dict.fromkeys(
        context_result["current_medications"]
    )
)
        merged_previous_medications = list(
    dict.fromkeys(
        context_result["previous_medications"]
    )
)
        patient_context = {

    "patient_info":
        context_result["user_info"],

    "current_symptoms":
        merged_symptoms,

    "current_medications":
        merged_current_medications,

    "previous_medications":
        merged_previous_medications,

        "condition":
            context_result.get("condition", ""),

    "mood":
        mood,

    "medical_result":
        medical_result
}
        memory_result = self.memory_agent.update_memory(
            user_id,
            patient_context,
            medical_result
        )
        patient_context["memory"] = memory_result
        # -----------------------------------------
# Merge User Symptoms + Report Symptoms
# -----------------------------------------

        
        if session_number == 1:
            comparison_result = {
                "improved": [],

    "worsened": [],

            "stable": [],

            "new_findings":
            medical_result["findings"],

            "lab_improvements": [],
            "lab_deteriorations": [],
            "summary":
        "First session. No comparison available.",

            "message":
            "First session. No comparison available.",
            "first_session": True
            }
        else:
                comparison_result = self.comparison_agent.run(
        medical_result["findings"],
        previous_findings,
        medical_result["lab_values"],
        previous_lab_values
    )
                comparison_result["first_session"] = False            

        interview_result = self.interview_agent.run(
            patient_context,
            medical_result,
            comparison_result
        )

        wellness_result = self.wellness_agent.run(
            patient_context,
    medical_result,
    comparison_result,
    session_number
        )
        
        

        # ------------------

        session_path = self.report_manager.create_session_folder(
            user_id,
            session_number
        )
        
        user_report_path = f"{session_path}/user_report.pdf"
        doctor_report_path = f"{session_path}/doctor_report.pdf"

        self.report_manager.save_session_summary(
            session_path,
            context_result,
            memory_result,
            medical_result,
            comparison_result,
            interview_result,
            wellness_result
        )

        print("\n" + "="*50)
        print("DEBUG OUTPUT")
        print("="*50)

        print("\nMEMORY RESULT:")
        print(memory_result)

        print("\nMEMORY RESULT TYPE:")
        print(type(memory_result))

        print("\nMOOD:")
        print(mood)

        print("\nMEDICAL RESULT:")
        print(medical_result)
        
        print("\nMERGED SYMPTOMS:")
        print(merged_symptoms)

        print("\nCURRENT MEDICATIONS:")
        print(merged_current_medications)

        print("\nPREVIOUS MEDICATIONS:")
        print(merged_previous_medications)

        print("\nPATIENT CONTEXT:")
        print(patient_context)

        print("\nCOMPARISON RESULT:")
        print(comparison_result)

        print("\nWELLNESS RESULT:")
        print(wellness_result)

        print("\n" + "="*50)

        self.report_manager.generate_user_report(
            user_report_path,
            context_result,
            memory_result,
            medical_result,
            comparison_result,
            wellness_result,
            session_number
        )

        self.report_manager.generate_doctor_report(
            doctor_report_path,
            context_result,
            memory_result,
            medical_result,
            comparison_result,
            interview_result,
            session_number
        )

        # ------------------
        
        #debug print
        # print("\nSETTING USER NAME")
        # print("USER ID:", user_id)
        # print("NAME:", input_data["name"])
        print("\nSETTING USER NAME")
        print(
            input_data["user_info"]["name"]
        )

        capsule["user_name"] = input_data["user_info"]["name"]

        capsule["session_count"] = session_number

        capsule["previous_findings"] = medical_result["findings"]

        capsule["previous_lab_values"] = medical_result["lab_values"]

        # NEW
        capsule["previous_symptoms"] = merged_symptoms

        capsule["current_medications"] = merged_current_medications

        capsule["previous_medications"] = merged_previous_medications

        capsule["condition"] = context_result.get("condition", "")

        capsule["last_session_summary"] = medical_result["summary"]

        self.memory_manager.save_capsule(
            user_id,
            capsule
        )
        #debug print
        print("\nCAPSULE AFTER SAVE:")
        print(capsule)

        return {
            "patient_context":
    patient_context,
            "context_result": context_result,
            
            "mood": mood,
            "memory_result": memory_result,
            "medical_result": medical_result,
            "comparison_result": comparison_result,
            "interview_result": interview_result,
            "wellness_result": wellness_result,
            "session_path": session_path,
            "session_number": session_number
        }