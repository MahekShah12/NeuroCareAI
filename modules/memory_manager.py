import json
import fitz
from pathlib import Path


class MemoryManager:

    def __init__(self):

        self.base_folder = Path("sessions")

        self.base_folder.mkdir(exist_ok=True)

    def create_user(self, user_id, user_name=""):

        user_folder = self.base_folder / user_id

        user_folder.mkdir(exist_ok=True)

        capsule_path = user_folder / "capsule.json"

        if not capsule_path.exists():

            default_capsule = {
                "user_name": user_name,

                "important_conditions": [],

                "current_medications": [],

                "last_mood": "",

                "last_session_summary": "",

                "last_medical_findings": [],

                "last_recommendations": []
            }

            with open(capsule_path, "w") as f:
                json.dump(default_capsule, f, indent=4)

        return capsule_path

    def load_capsule(self, user_id):

        capsule_path = self.base_folder / user_id / "capsule.json"

        if not capsule_path.exists():

            self.create_user(user_id)

        with open(capsule_path, "r") as f:

            capsule = json.load(f)

        return capsule

    def save_capsule(self, user_id, capsule):

        capsule_path = self.base_folder / user_id / "capsule.json"

        with open(capsule_path, "w") as f:

            json.dump(capsule, f, indent=4)

    def update_capsule(
        self,
        user_id,
        mood,
        summary,
        medications=None,
        conditions=None,
        findings=None,
        recommendations=None
    ):

        capsule = self.load_capsule(user_id)

        capsule["last_mood"] = mood

        capsule["last_session_summary"] = summary

        if medications:
            capsule["current_medications"] = medications

        if conditions:
            capsule["important_conditions"] = conditions

        if findings:
            capsule["last_medical_findings"] = findings

        if recommendations:
            capsule["last_recommendations"] = recommendations

        self.save_capsule(user_id, capsule)

    def get_user_folder(self, user_id):

        return self.base_folder / user_id

    def get_latest_user_report(self, user_id):

        user_folder = self.get_user_folder(user_id)

        reports = sorted(
            user_folder.glob("*_user.pdf")
        )

        if len(reports) == 0:
            return None

        return reports[-1]

    def extract_previous_report_text(self, user_id):

        latest_report = self.get_latest_user_report(user_id)

        if latest_report is None:
            return ""

        text = ""

        try:

            pdf = fitz.open(latest_report)

            for page in pdf:
                text += page.get_text()

            pdf.close()

        except Exception as e:

            print(f"Previous Report Read Error: {e}")

        return text

    def get_memory_context(self, user_id):
        """
        Main function used by agents
        """

        capsule = self.load_capsule(user_id)

        previous_report_text = self.extract_previous_report_text(
            user_id
        )

        return {

            "capsule": capsule,

            "previous_report_text":
                previous_report_text,

            "previous_findings":
                capsule.get(
                    "last_medical_findings",
                    []
                ),

            "previous_recommendations":
                capsule.get(
                    "last_recommendations",
                    []
                )
        }