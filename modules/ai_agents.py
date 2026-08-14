from typing import List, Dict

from pydantic import BaseModel, Field

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

from config.settings import GROQ_API_KEY


# =====================
# Structured Output Schema
# =====================

class ContextOutput(BaseModel):

    user_info: Dict[str, str] = Field(
        description="Basic patient information"
    )

    mood: str = Field(
        description="Current emotional state"
    )

    symptoms: List[str] = Field(
        description="Symptoms mentioned"
    )

    current_medications: List[str] = Field(
        description="Current medications mentioned by the patient"
    )

    previous_medications: List[str] = Field(
        description="Previous medications mentioned by the patient"
    )

    condition: str = Field(
        description="Overall condition described by the patient"
    )

    concerns: List[str] = Field(
        description="Main concerns"
    )


class MedicalOutput(BaseModel):

    findings: List[str] = Field(
        description="Medical conditions, deficiencies, diagnoses or significant findings"
    )

    symptoms: List[str] = Field(
        description="Symptoms reported by the patient"
    )

    abnormalities: List[str] = Field(
        description="Abnormal test values"
    )
    
    lab_values: Dict[str, str] = Field(
        description="""
        Important laboratory values extracted from the report.

        Example:
        {
            "Vitamin D": "12",
            "Hemoglobin": "10.8",
            "Vitamin B12": "220"
        }
        """
    )

    summary: str = Field(
        description="Medical summary"
    )
    
class ComparisonOutput(BaseModel):

    improved: List[str]

    worsened: List[str]

    stable: List[str]

    new_findings: List[str]
    lab_improvements: List[str]

    lab_deteriorations: List[str]

    summary: str
    
class InterviewOutput(BaseModel):

    opening_question: str

    follow_up_questions: List[str]
    
class WellnessOutput(BaseModel):

    recommendations: List[str]

    lifestyle_changes: List[str]

    follow_up_actions: List[str]

    summary: str

# =====================
# Base Agent
# =====================

class BaseAgent:

    def __init__(self):

        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            api_key=GROQ_API_KEY,
            temperature=0
        )


# =====================
# Context Agent
# =====================

class ContextAgent(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
            """
You are a healthcare conversation analysis assistant.

Analyze the information below.

User Information

Name:
{name}

Age:
{age}

Gender:
{gender}

Current Symptoms:
{symptoms}

Current Medications:
{current_medications}

Previous Medications:
{previous_medications}

Condition Description:
{condition}

User Text:
{user_text}


Tasks:

Tasks

1. Identify current mood.
2. Extract symptoms.
3. Extract current medications.
4. Extract previous medications.
5. Summarize the patient's condition.
6. Identify concerns.

Current Symptoms should include:
- Symptoms explicitly entered by the user.
- Symptoms mentioned in the user's free-text description.

Do not infer symptoms that are not explicitly mentioned.

Concerns should be distinct concerns only.

Do not repeat symptoms inside concerns.

Return structured output.
"""
        )

    def run(self, input_data):

        user_info = input_data["user_info"]

        structured_llm = self.llm.with_structured_output(
            ContextOutput
        )

        chain = self.prompt | structured_llm

        result = chain.invoke({

            "name":
                user_info["name"],

            "age":
                user_info["age"],

            "gender":
                user_info["gender"],

            "symptoms":
                ", ".join(
                    user_info["current_symptoms"]
                ),
            "current_medications":
", ".join(
    user_info["current_medications"]
),

"previous_medications":
", ".join(
    user_info["previous_medications"]
),

            "condition":
                user_info.get("condition", ""),

            "user_text":
                input_data["user_text"]
        })

        output = result.model_dump()

        output["user_info"] = user_info

        return output
    

class MedicalAgent(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
"""
You are an expert medical report analysis assistant.

Analyze the report carefully.

Medical Report:
{pdf_text}

Current Medications:
{current_medications}

Previous Medications:
{previous_medications}

IMPORTANT:

Separate findings from symptoms.

Symptoms are things the patient experiences:
Examples:
- Fatigue
- Poor sleep
- Low energy
- Headache

Findings are medical conditions or deficiencies:
Examples:
- Vitamin D deficiency
- Low hemoglobin
- Anemia
- Diabetes

Abnormalities are abnormal test values:
Examples:

- Vitamin D: 12 ng/mL
- Hemoglobin: 10.8 g/dL

Lab Values should be extracted as key-value pairs.

Example:

Vitamin D -> 12

Hemoglobin -> 10.8
Tasks:

1. Extract symptoms.
2. Extract findings.
3. Extract abnormalities.
4. Extract laboratory values.
5. Generate a concise summary.

Do not use words such as:
Possible
Maybe
Likely

Extract only the finding itself.

Return structured output.
"""

        )

    def run(self, input_data):

        structured_llm = self.llm.with_structured_output(
            MedicalOutput
        )

        user_info = input_data["user_info"]

        chain = self.prompt | structured_llm

        result = chain.invoke({

            "current_medications":
                ", ".join(
                    user_info[
                        "current_medications"
                    ]
                ),

            "previous_medications":
                ", ".join(
                    user_info[
                        "previous_medications"
                    ]
                ),

            "pdf_text":
                input_data["pdf_text"]
        })

        return result.model_dump()
    
class ComparisonAgent(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
        """
You are a medical report comparison assistant.

Compare the CURRENT findings against PREVIOUS findings.

Current Findings:
{current_findings}

Previous Findings:
{previous_findings}

Tasks:

1. Identify findings that improved.
2. Identify findings that worsened.
3. Identify findings that remained stable.
4. Identify completely new findings.
5. Generate a short comparison summary.

Return structured output.
"""
        )

    def compare_lab_values(

        self,

        current_lab_values,

        previous_lab_values

    ):

        improvements = []

        deteriorations = []

        for test_name in current_lab_values:

            if test_name not in previous_lab_values:
                continue

            try:

                current = float(
                    str(
                        current_lab_values[test_name]
                    ).replace(",", "")
                )

                previous = float(
                    str(
                        previous_lab_values[test_name]
                    ).replace(",", "")
                )

                if current > previous:

                    improvements.append(
                        f"{test_name} improved from {previous} to {current}"
                    )

                elif current < previous:

                    deteriorations.append(
                        f"{test_name} decreased from {previous} to {current}"
                    )

            except:

                continue

        return improvements, deteriorations

    def run(

        self,

        current_findings,

        previous_findings,

        current_lab_values,

        previous_lab_values

    ):

        structured_llm = self.llm.with_structured_output(
            ComparisonOutput
        )

        chain = self.prompt | structured_llm

        result = chain.invoke({

            "current_findings":
                ", ".join(
                    current_findings
                ),

            "previous_findings":
                ", ".join(
                    previous_findings
                )
        })

        output = result.model_dump()

        lab_improvements, lab_deteriorations = (

            self.compare_lab_values(

                current_lab_values,

                previous_lab_values
            )
        )

        output["lab_improvements"] = (
            lab_improvements
        )

        output["lab_deteriorations"] = (
            lab_deteriorations
        )

        return output
    
class InterviewAgent(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
        """
You are an adaptive healthcare interview assistant.

Generate interview questions based on:

Mood:
{mood}

Symptoms:
{symptoms}

Concerns:
{concerns}

Medical Findings:
{findings}

New Findings:
{new_findings}

Rules:

1. Do not repeat information already known.
2. Ask relevant follow-up questions.
3. Focus on understanding the user's condition.
4. Keep questions conversational.

Return structured output.
"""
        )

    def run(

        self,

        patient_context,

        medical_result,

        comparison_result

    ):

        structured_llm = self.llm.with_structured_output(
            InterviewOutput
        )

        chain = self.prompt | structured_llm

        result = chain.invoke({

            "mood":
    patient_context.get("mood", "Not specified"),

            "symptoms":
                ", ".join(
                    patient_context["current_symptoms"]
                ),

            "concerns":
                patient_context.get("condition", ""),

            "findings":
                ", ".join(
                    medical_result["findings"]
                ),

            "new_findings":
                ", ".join(
                    comparison_result["new_findings"]
                )
        })

        return result.model_dump()
    
class WellnessAgent(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
        """
You are a wellness recommendation assistant.

Based on the information below:

Session Number:
{session_number}

Mood:
{mood}

Symptoms:
{symptoms}

Medical Findings:
{findings}

New Findings:
{new_findings}

Generate:

1. Personalized recommendations
2. Lifestyle improvements
3. Follow-up actions

Rules:

- Do NOT diagnose
- Do NOT prescribe medication
- Give safe wellness guidance

Return structured output.

IMPORTANT:
If findings is empty:

Do NOT mention:

- vitamin deficiency
- hemoglobin
- laboratory values
- previous health issues
- previous symptoms
- medical history

Base recommendations ONLY on current symptoms.

FIRST SESSION RULE:

If Session Number is 1:

- Do NOT mention previous symptoms.
- Do NOT mention improvements.
- Do NOT mention recovery.
- Do NOT mention historical trends.
- Do NOT mention progress.
- Use ONLY current session information.

If session_number > 1:

- You may use comparison results and historical information.
"""
        )

    def run(

        self,
        patient_context,
        medical_result,
        comparison_result,
        session_number

    ):

        structured_llm = self.llm.with_structured_output(
            WellnessOutput
        )
        if session_number == 1:
            comparison_result = {}
            new_findings = ""
        else:
            new_findings = ", ".join(
                comparison_result.get(
                    "new_findings",
                    []
                )
            )

        chain = self.prompt | structured_llm
        

        result = chain.invoke({

    "session_number":
        session_number,

    "mood":
        patient_context.get("mood", "Not specified"),

    "symptoms":
        ", ".join(
            patient_context["current_symptoms"]
        ),

    "findings":
        ", ".join(
            medical_result["findings"]
        ),

    "new_findings":new_findings
})

        return result.model_dump()