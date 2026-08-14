import streamlit as st

from modules import db


class MemoryAgent:

    def __init__(self):
        pass

    def _get_auth_user_id(self):
        try:
            return st.session_state.get("auth_user_id")
        except Exception:
            return None

    def _resolve_db_user_id(self, user_id, name=None, gender=None):
        auth_user_id = self._get_auth_user_id()
        return db.get_or_create_user(auth_user_id, user_id, name=name, gender=gender)

    def load_memory(self, user_id, name=None, gender=None):

        db_user_id = self._resolve_db_user_id(user_id, name=name, gender=gender)
        memory = db.load_latest_memory(db_user_id)

        if memory is None:

            return {


    "recurring_symptoms": [],

    "recurring_findings": [],

    "current_medications": [],

    "previous_medications": [],

    "conditions": [],

    "resolved_symptoms": [],

    "latest_user_updates": []

            }

        # Add missing keys for older memory records

        memory.setdefault(
            "recurring_symptoms",
            []
        )

        memory.setdefault(
            "recurring_findings",
            []
        )
        memory.setdefault(
    "current_medications",
    []
)

        memory.setdefault(
            "previous_medications",
            []
        )

        memory.setdefault(
            "conditions",
            []
        )

        memory.setdefault(
            "resolved_symptoms",
            []
        )

        memory.setdefault(
            "latest_user_updates",
            []
        )

        return memory

    def update_memory(

        self,

        user_id,

        patient_context,

        medical_result

    ):

        patient_info = patient_context.get("patient_info", {}) or {}
        identity_name = patient_info.get("name")
        identity_gender = patient_info.get("gender")

        memory = self.load_memory(
            user_id,
            name=identity_name,
            gender=identity_gender,
        )

        memory["recurring_symptoms"] = list(
    dict.fromkeys(
        memory["recurring_symptoms"] +
        patient_context.get(
            "current_symptoms",
            []
        )
    )
)
        

        memory["recurring_findings"] = list(
    dict.fromkeys(
        memory["recurring_findings"] +
        medical_result.get(
            "findings",
            []
        )
    )
)
        
        memory["current_medications"] = list(
    dict.fromkeys(
        memory["current_medications"] +
        patient_context.get(
            "current_medications",
            []
        )
    )
)
        
        memory["previous_medications"] = list(
    dict.fromkeys(
        memory["previous_medications"] +
        patient_context.get(
            "previous_medications",
            []
        )
    )
)
        condition = patient_context.get(
    "condition",
    ""
)
        if condition:
            memory["conditions"] = list(
    dict.fromkeys(
        memory["conditions"] + [condition]
    )
)
        

        db_user_id = self._resolve_db_user_id(
            user_id,
            name=identity_name,
            gender=identity_gender,
        )

        db.save_memory(
            db_user_id,
            None,
            memory
        )

        return memory

    def get_summary(

        self,

        memory

    ):

        return {

            "recurring_symptoms":

                list(
                    set(
                        memory.get(
                            "recurring_symptoms",
                            []
                        )
                    )
                ),

            "recurring_findings":

                list(
                    set(
                        memory.get(
                            "recurring_findings",
                            []
                        )
                    )
                ),
                
            "current_medications":

list(
    dict.fromkeys(
        memory.get(
            "current_medications",
            []
        )
    )
),

"previous_medications":

list(
    dict.fromkeys(
        memory.get(
            "previous_medications",
            []
        )
    )
),

"conditions":

list(
    dict.fromkeys(
        memory.get(
            "conditions",
            []
        )
    )
),

            "resolved_symptoms":

                memory.get(
                    "resolved_symptoms",
                    []
                ),

            "latest_user_updates":

                memory.get(
                    "latest_user_updates",
                    []
                )
        }