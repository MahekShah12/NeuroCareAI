import json
import os

from fpdf import FPDF


class ReportManager:

    def __init__(self):
        pass

    def create_pdf(self):

        pdf = FPDF()

        pdf.add_page()

        pdf.set_auto_page_break(
            auto=True,
            margin=15
        )

        pdf.set_font(
            "Arial",
            size=12
        )

        return pdf

    def create_session_folder(

        self,

        user_id,

        session_number

    ):

        session_path = os.path.join(

            "sessions",

            user_id,

            f"session_{session_number}"
        )

        os.makedirs(
            session_path,
            exist_ok=True
        )

        return session_path

    def save_session_summary(
        self,
        session_path,
        context_result,
        memory_result,
        medical_result,
        comparison_result,
        interview_result,
        wellness_result
    ):

        data = {
            "context_result": context_result,
            "memory_result": memory_result,
            "medical_result": medical_result,
            "comparison_result": comparison_result,
            "interview_result": interview_result,
            "wellness_result": wellness_result
        }

        summary_file = os.path.join(

            session_path,

            "session_summary.json"
        )

        with open(

            summary_file,

            "w",

            encoding="utf-8"

        ) as file:

            json.dump(

                data,

                file,

                indent=4
            )

    def generate_user_report(
        self,
        output_path,
        context_result,
        memory_result,
        medical_result,
        comparison_result,
        wellness_result,
        session_number
    ):

        pdf = self.create_pdf()

        pdf.cell(
            200,
            10,
            text="NeuroCare AI - User Report",
            new_x="LMARGIN",
            new_y="NEXT"
        )

        pdf.ln(5)

        pdf.multi_cell(
            0,
            10,
            f"Mood: {context_result['mood']}"
        )
        
        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Symptoms:\n" +
            "\n".join(
                medical_result["symptoms"]
            )
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Medical Findings:\n" +
            "\n".join(
                medical_result["findings"]
            )
        )

        pdf.ln(3)

        if session_number == 1:
            progress_text = (
        "No previous session available."
    )
        else:
            progress = []
            progress.extend(
            comparison_result.get(
                "lab_improvements",
                []
            )
        )
            progress.extend(
            comparison_result.get(
                "new_findings",
                []
            )
        )
            if not progress:
                progress_text = "No significant changes detected."
            else:
                progress_text = "\n".join( progress
            )

        pdf.multi_cell(
            0,
            10,
            "Progress Since Previous Session:\n" +
            progress_text
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Recommendations:\n" +
            "\n".join(
                wellness_result[
                    "recommendations"
                ]
            )
        )

        pdf.ln(10)

        pdf.multi_cell(
            0,
            10,
            "Disclaimer:\n"
            "This report is AI-generated and is not a medical diagnosis."
        )

        pdf.output(output_path)

    def generate_doctor_report(
        self,
        output_path,
        context_result,
        memory_result,
        medical_result,
        comparison_result,
        interview_result,
        session_number
    ):

        pdf = self.create_pdf()

        pdf.cell(
            200,
            10,
            text="NeuroCare AI - Doctor Report",
            new_x="LMARGIN",
            new_y="NEXT"
        )

        pdf.ln(5)

        pdf.multi_cell(
            0,
            10,
            "Clinical Summary:\n" +
            medical_result["summary"]
        )
        
        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            f"Mood: {context_result['mood']}"
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Symptoms:\n" +
            "\n".join(
                medical_result["symptoms"]
            )
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Medical Findings:\n" +
            "\n".join(
                medical_result["findings"]
            )
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Abnormalities:\n" +
            "\n".join(
                medical_result["abnormalities"]
            )
        )

        pdf.ln(3)

        if not medical_result["lab_values"]:
            lab_text = (
        "No laboratory values available."
    )
        else:
            lab_text = ""
            for key, value in medical_result[
        "lab_values"
    ].items():
                lab_text += f"{key}: {value}\n"

        pdf.multi_cell(
            0,
            10,
            "Laboratory Values:\n" +
            lab_text
        )

        pdf.ln(3)

        recurring_symptoms = memory_result.get(
            "recurring_symptoms",
            []
        )

        recurring_findings = memory_result.get(
            "recurring_findings",
            []
        )

        if not recurring_symptoms:
            recurring_symptoms_text = "None"
        else:
            recurring_symptoms_text = "\n".join(
                str(x) for x in recurring_symptoms
            )

        if not recurring_findings:
            recurring_findings_text = "None"
        else:
            recurring_findings_text = "\n".join(
                str(x) for x in recurring_findings
            )

        if session_number == 1:
            history_text = ("First Session\n"
        "No longitudinal history available."
    )
        else:
            history_text = (
            "Longitudinal History:\n\n"
            "Recurring Symptoms:\n"
            + recurring_symptoms_text
            + "\n\nRecurring Findings:\n"
            + recurring_findings_text
        )

        pdf.multi_cell(
            0,
            10,
            history_text
        )

        pdf.ln(3)

        comparison_text = ""

        comparison_text += (
            "Stable:\n" +
            "\n".join(
                comparison_result["stable"]
            ) +
            "\n\n"
        )

        comparison_text += (
            "New Findings:\n" +
            "\n".join(
                comparison_result["new_findings"]
            ) +
            "\n\n"
        )

        comparison_text += (
            "Lab Improvements:\n" +
            "\n".join(
                comparison_result.get(
                    "lab_improvements",
                    []
                )
            )
        )

        pdf.multi_cell(
            0,
            10,
            "Comparison Analysis:\n" +
            comparison_text
        )

        pdf.ln(3)

        pdf.multi_cell(
            0,
            10,
            "Suggested Follow-Up Questions:\n" +
            "\n".join(
                interview_result[
                    "follow_up_questions"
                ]
            )
        )

        pdf.ln(10)

        pdf.multi_cell(
            0,
            10,
            "Disclaimer:\n"
            "AI-generated clinical reference only. Not a diagnosis."
        )

        pdf.output(output_path)